//! Temporary probe: what clear_rect stores for a semi-transparent color, on GL
//! (invisible window) and WGPU, next to a Copy fill of the same color.
use std::num::NonZeroU32;

use femtovg::{
    renderer::{OpenGl, Renderer},
    Canvas, Color, CompositeOperation, ImageFlags, Paint, Path, PixelFormat, RenderTarget,
};
use glutin::{
    config::ConfigTemplateBuilder,
    context::{ContextApi, ContextAttributesBuilder},
    display::GetGlDisplay,
    prelude::*,
    surface::SurfaceAttributesBuilder,
};
use glutin_winit::DisplayBuilder;
use raw_window_handle::HasWindowHandle;
use winit::{
    application::ApplicationHandler,
    event::WindowEvent,
    event_loop::{ActiveEventLoop, EventLoop},
    window::Window,
};

const W: u32 = 8;
const H: u32 = 8;

fn color() -> Color {
    Color::rgba(128, 128, 128, 128)
}

fn full() -> Path {
    let mut p = Path::new();
    p.rect(0.0, 0.0, W as f32, H as f32);
    p
}

/// Draws image `id` onto the screen as its texels are (Copy, premultiplied image).
fn show<R: Renderer>(canvas: &mut Canvas<R>, id: femtovg::ImageId) {
    canvas.set_render_target(RenderTarget::Screen);
    canvas.global_composite_operation(CompositeOperation::Copy);
    canvas.fill_path(&full(), &Paint::image(id, 0.0, 0.0, W as f32, H as f32, 0.0, 1.0));
    canvas.global_composite_operation(CompositeOperation::SourceOver);
}

/// `read` flushes and returns the screen's centre pixel.
fn cases<R: Renderer>(canvas: &mut Canvas<R>, read: &mut dyn FnMut(&mut Canvas<R>) -> [u8; 4]) {
    let image = |canvas: &mut Canvas<R>| {
        canvas
            .create_image_empty(W as usize, H as usize, PixelFormat::Rgba8, ImageFlags::PREMULTIPLIED)
            .unwrap()
    };

    canvas.set_render_target(RenderTarget::Screen);
    canvas.clear_rect(0, 0, W, H, color());
    println!("  screen, clear_rect        {:?}", read(canvas));

    canvas.clear_rect(0, 0, W, H, Color::rgba(0, 0, 0, 0));
    canvas.global_composite_operation(CompositeOperation::Copy);
    canvas.fill_path(&full(), &Paint::color(color()));
    canvas.global_composite_operation(CompositeOperation::SourceOver);
    println!("  screen, Copy fill         {:?}", read(canvas));

    let src = image(canvas);
    canvas.set_render_target(RenderTarget::Image(src));
    canvas.clear_rect(0, 0, W, H, color());
    show(canvas, src);
    println!("  image, clear_rect         {:?}", read(canvas));

    for (name, under) in [("white", Color::white()), ("black", Color::black())] {
        let dst = image(canvas);
        canvas.set_render_target(RenderTarget::Image(dst));
        canvas.clear_rect(0, 0, W, H, under);
        canvas.fill_path(&full(), &Paint::image(src, 0.0, 0.0, W as f32, H as f32, 0.0, 1.0));
        show(canvas, dst);
        println!("  that image over {name}     {:?}", read(canvas));
    }
}

fn wgpu_run() {
    use femtovg::renderer::WGPURenderer;
    let instance = wgpu::Instance::default();
    let adapter = pollster::block_on(instance.request_adapter(&wgpu::RequestAdapterOptions::default())).unwrap();
    let (device, queue) = pollster::block_on(adapter.request_device(&wgpu::DeviceDescriptor::default())).unwrap();
    let screen = device.create_texture(&wgpu::TextureDescriptor {
        label: None,
        size: wgpu::Extent3d { width: W, height: H, depth_or_array_layers: 1 },
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: wgpu::TextureFormat::Rgba8Unorm,
        usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
        view_formats: &[],
        texture_binding_view_dimension: None,
    });
    let mut canvas = Canvas::new(WGPURenderer::new(device.clone(), queue.clone())).unwrap();
    canvas.set_size(W, H, 1.0);
    println!("wgpu ({:?}):", adapter.get_info().backend);
    let mut read = |canvas: &mut Canvas<WGPURenderer>| -> [u8; 4] {
        let texture = screen.clone();
        let commands = canvas.flush_to_output(&screen).unwrap();
        queue.submit([commands]);
        let buffer = device.create_buffer(&wgpu::BufferDescriptor {
            label: None,
            size: 256 * H as u64,
            usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
            mapped_at_creation: false,
        });
        let mut enc = device.create_command_encoder(&Default::default());
        enc.copy_texture_to_buffer(
            texture.as_image_copy(),
            wgpu::TexelCopyBufferInfo {
                buffer: &buffer,
                layout: wgpu::TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(256), rows_per_image: Some(H) },
            },
            wgpu::Extent3d { width: W, height: H, depth_or_array_layers: 1 },
        );
        queue.submit([enc.finish()]);
        buffer.slice(..).map_async(wgpu::MapMode::Read, |_| {});
        device.poll(wgpu::PollType::wait_indefinitely()).unwrap();
        let data = buffer.slice(..).get_mapped_range().unwrap();
        let at = (H as usize / 2) * 256 + (W as usize / 2) * 4;
        [data[at], data[at + 1], data[at + 2], data[at + 3]]
    };
    cases(&mut canvas, &mut read);
}

struct App {
    done: bool,
}

impl ApplicationHandler for App {
    fn resumed(&mut self, event_loop: &ActiveEventLoop) {
        if self.done {
            return;
        }
        self.done = true;
        let window_attrs = Window::default_attributes()
            .with_inner_size(winit::dpi::PhysicalSize::new(W, H))
            .with_visible(false);
        let template = ConfigTemplateBuilder::new().with_alpha_size(8).with_stencil_size(8);
        let (window, gl_config) = DisplayBuilder::new()
            .with_window_attributes(Some(window_attrs))
            .build(event_loop, template, |mut configs| configs.next().unwrap())
            .unwrap();
        let window = window.unwrap();
        let raw = window.window_handle().unwrap().as_raw();
        let gl_display = gl_config.display();
        let attributes = ContextAttributesBuilder::new().build(Some(raw));
        let fallback = ContextAttributesBuilder::new()
            .with_context_api(ContextApi::Gles(None))
            .build(Some(raw));
        let context = unsafe {
            gl_display
                .create_context(&gl_config, &attributes)
                .unwrap_or_else(|_| gl_display.create_context(&gl_config, &fallback).unwrap())
        };
        let attrs = SurfaceAttributesBuilder::<glutin::surface::WindowSurface>::new().build(
            raw,
            NonZeroU32::new(W).unwrap(),
            NonZeroU32::new(H).unwrap(),
        );
        let surface = unsafe { gl_display.create_window_surface(&gl_config, &attrs).unwrap() };
        let _context = context.make_current(&surface).unwrap();
        let renderer = unsafe { OpenGl::new_from_function_cstr(|s| gl_display.get_proc_address(s).cast()) }.unwrap();
        let mut canvas = Canvas::new(renderer).unwrap();
        canvas.set_size(W, H, 1.0);
        println!("gl:");
        let mut read = |canvas: &mut Canvas<OpenGl>| -> [u8; 4] {
            canvas.flush_to_output(());
            let shot = canvas.screenshot().unwrap();
            let p = shot.buf()[(H as usize / 2) * shot.stride() + W as usize / 2];
            [p.r, p.g, p.b, p.a]
        };
        cases(&mut canvas, &mut read);
        event_loop.exit();
    }

    fn window_event(&mut self, _: &ActiveEventLoop, _: winit::window::WindowId, _: WindowEvent) {}
}

fn main() {
    let event_loop = EventLoop::new().unwrap();
    event_loop.run_app(&mut App { done: false }).unwrap();
    wgpu_run();
}
