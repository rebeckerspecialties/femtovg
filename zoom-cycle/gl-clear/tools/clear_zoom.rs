//! An image cleared to four translucent rows with clear_rect, drawn (nearest) over a white | black
//! backdrop at each step of the zoom ladder; one canvas per framing. Writes OUT/<framing>-<step>.png.
use std::num::NonZeroU32;

use femtovg::{renderer::OpenGl, Canvas, Color, ImageFlags, Paint, Path, PixelFormat, RenderTarget};
use glutin::{
    config::ConfigTemplateBuilder, context::ContextAttributesBuilder, display::GetGlDisplay, prelude::*,
    surface::SurfaceAttributesBuilder,
};
use glutin_winit::DisplayBuilder;
use raw_window_handle::HasWindowHandle;
use winit::{application::ApplicationHandler, event::WindowEvent, event_loop::ActiveEventLoop, window::Window};

const LADDER: [f32; 21] = [
    1., 1.25, 1.5, 1.75, 2., 3., 4., 3., 2., 1.75, 1.5, 1.25, 1., 0.75, 0.5, 0.33, 0.25, 0.33, 0.5, 0.75, 1.,
];
const ROWS: [(u8, u8, u8, u8); 4] = [(128, 128, 128, 128), (255, 0, 0, 64), (0, 128, 255, 191), (200, 100, 50, 128)];

fn rect(x: f32, y: f32, w: f32, h: f32) -> Path {
    let mut p = Path::new();
    p.rect(x, y, w, h);
    p
}

struct App;

impl ApplicationHandler for App {
    fn resumed(&mut self, event_loop: &ActiveEventLoop) {
        let out = std::env::args().nth(1).expect("OUT dir");
        let attrs = Window::default_attributes()
            .with_inner_size(winit::dpi::PhysicalSize::new(64, 64))
            .with_visible(false);
        let template = ConfigTemplateBuilder::new().with_alpha_size(8).with_stencil_size(8);
        let (window, config) = DisplayBuilder::new()
            .with_window_attributes(Some(attrs))
            .build(event_loop, template, |mut c| c.next().unwrap())
            .unwrap();
        let window = window.unwrap();
        let raw = window.window_handle().unwrap().as_raw();
        let display = config.display();
        let context = unsafe { display.create_context(&config, &ContextAttributesBuilder::new().build(Some(raw))) }.unwrap();
        let sattrs = SurfaceAttributesBuilder::<glutin::surface::WindowSurface>::new().build(
            raw,
            NonZeroU32::new(64).unwrap(),
            NonZeroU32::new(64).unwrap(),
        );
        let surface = unsafe { display.create_window_surface(&config, &sattrs) }.unwrap();
        let _current = context.make_current(&surface).unwrap();
        for (name, w, h) in [("p480", 854u32, 480u32), ("hd", 1920, 1080)] {
            let renderer = unsafe { OpenGl::new_from_function_cstr(|s| display.get_proc_address(s).cast()) }.unwrap();
            let mut canvas = Canvas::new(renderer).unwrap();
            canvas.set_size(w, h, 1.0);
            let flags = ImageFlags::PREMULTIPLIED | ImageFlags::NEAREST | ImageFlags::FLIP_Y;
            let src = canvas.create_image_empty(64, 32, PixelFormat::Rgba8, flags).unwrap();
            let frame = canvas
                .create_image_empty(w as usize, h as usize, PixelFormat::Rgba8, ImageFlags::empty())
                .unwrap();
            let unit = h as f32 / 480.0;
            for (step, zoom) in LADDER.iter().enumerate() {
                // The rows are cleared again every frame, as an app redrawing a layer would.
                canvas.set_render_target(RenderTarget::Image(src));
                canvas.clear_rect(0, 0, 64, 32, Color::rgba(0, 0, 0, 0));
                for (i, (r, g, b, a)) in ROWS.iter().enumerate() {
                    canvas.clear_rect(0, i as u32 * 8, 64, 8, Color::rgba(*r, *g, *b, *a));
                }
                canvas.set_render_target(RenderTarget::Image(frame));
                canvas.clear_rect(0, 0, w, h, Color::white());
                canvas.fill_path(&rect(w as f32 / 2.0, 0.0, w as f32 / 2.0, h as f32), &Paint::color(Color::black()));
                let (iw, ih) = (512.0 * unit * zoom, 256.0 * unit * zoom);
                let (x, y) = (w as f32 / 2.0 - iw / 2.0, h as f32 / 2.0 - ih / 2.0);
                canvas.fill_path(&rect(x, y, iw, ih), &Paint::image(src, x, y, iw, ih, 0.0, 1.0));
                canvas.flush_to_output(());
                let shot = canvas.screenshot().unwrap();
                let (buf, sw, sh) = shot.into_contiguous_buf();
                let bytes: Vec<u8> = buf.iter().flat_map(|p| [p.r, p.g, p.b, p.a]).collect();
                image::save_buffer(
                    format!("{out}/{name}-{step:02}.png"),
                    &bytes,
                    sw as u32,
                    sh as u32,
                    image::ColorType::Rgba8,
                )
                .unwrap();
            }
        }
        event_loop.exit();
    }

    fn window_event(&mut self, _: &ActiveEventLoop, _: winit::window::WindowId, _: WindowEvent) {}
}

fn main() {
    winit::event_loop::EventLoop::new().unwrap().run_app(&mut App).unwrap();
}
