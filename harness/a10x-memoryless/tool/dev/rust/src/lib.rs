//! femtovg A/B and corpus driver for iOS/tvOS devices and the Mac.
//!
//! The in-tree SVG harness modules (`src/h` -> a femtovg checkout's tools/svg-harness/src) draw the scenes.
//! Everything is configured by environment variables (`DEVICECTL_CHILD_*` on a device):
//!
//! FVG_MODE=probe   adapter info, features, Metal GPU families -> probe-TAG.txt
//! FVG_MODE=ab      paired A/B: FVG_FILES (comma, under RES/workloads), FVG_ARMS ("pr;backed": FVG_STENCIL value
//!                  per arm, "pr" = empty), FVG_PAIRS (14), FVG_FRAMES (201), FVG_FRAME (1920x1080),
//!                  FVG_BOX (1080@420,0). Every (pair, arm, file) gets a fresh device, renderer and canvas; the
//!                  arm order alternates per pair (AB, BA, ...). One CSV row per frame -> ab-TAG.csv.
//! FVG_MODE=corpus  FVG_LIST (lines "KEY<TAB>path under RES"), FVG_FRAMINGS ("name:WxH:SIZE@X,Y:ZOOM;..."),
//!                  writes OUT/frames/KEY@name.png and corpus-TAG.csv (per frame wall time and status).
//! FVG_TAG names the outputs; done-TAG.txt is written last.
#![allow(dead_code, unused_imports, unexpected_cfgs, clippy::all)]

#[path = "h/clip.rs"]
mod clip;
#[path = "h/filters.rs"]
mod filters;
#[path = "h/scene.rs"]
mod scene;
#[path = "h/stats.rs"]
mod stats;
#[path = "h/svg.rs"]
mod svg;
#[path = "h/text.rs"]
mod text;

use std::{
    ffi::{c_char, c_void, CStr, CString},
    fmt::Write as _,
    io::Write as _,
    sync::OnceLock,
    time::Instant,
};

use femtovg::{renderer::WGPURenderer, Color};

use crate::scene::{Canvas, Painter, SceneOptions};

// ---------------------------------------------------------------- counters

type ThscFn = unsafe extern "C" fn(i32, *mut c_void, usize) -> i32;
type RusageFn = unsafe extern "C" fn(i32, i32, *mut c_void) -> i32;
extern "C" {
    fn dlsym(handle: *mut c_void, symbol: *const c_char) -> *mut c_void;
    fn getpid() -> i32;
}
const RTLD_DEFAULT: *mut c_void = -2isize as *mut c_void;
fn sym<T: Copy>(name: &str) -> Option<T> {
    let c = CString::new(name).unwrap();
    let p = unsafe { dlsym(RTLD_DEFAULT, c.as_ptr()) };
    (!p.is_null()).then(|| unsafe { std::mem::transmute_copy::<*mut c_void, T>(&p) })
}

/// The calling thread's instructions and cycles, P + E levels summed.
fn thread_counts() -> (u64, u64) {
    let c = thread_levels();
    (c[0] + c[2], c[1] + c[3])
}

/// The calling thread's [P instructions, P cycles, E instructions, E cycles] (perf level 0 = P, 1 = E).
fn thread_levels() -> [u64; 4] {
    static F: OnceLock<Option<ThscFn>> = OnceLock::new();
    let Some(f) = *F.get_or_init(|| sym::<ThscFn>("thread_selfcounts")) else {
        return [0; 4];
    };
    let mut buf = [[0u64; 4]; 4];
    if unsafe { f(4, buf.as_mut_ptr() as *mut c_void, std::mem::size_of_val(&buf)) } != 0 {
        return [0; 4];
    }
    [buf[0][0], buf[0][1], buf[1][0], buf[1][1]]
}

/// `proc_pid_rusage(RUSAGE_INFO_V6)`: phys_footprint (word 9) and the GPU time? no: lifetime max (30), energy (42).
fn task_words() -> [u64; 96] {
    static F: OnceLock<Option<RusageFn>> = OnceLock::new();
    let mut t = [0u64; 96];
    if let Some(f) = *F.get_or_init(|| sym::<RusageFn>("proc_pid_rusage")) {
        unsafe { f(getpid(), 6, t.as_mut_ptr() as *mut c_void) };
    }
    t
}

fn thermal() -> String {
    // NSProcessInfo thermalState via objc2 would need Foundation; the Swift side logs it instead.
    String::new()
}

// ---------------------------------------------------------------- device

struct Gpu {
    device: wgpu::Device,
    queue: wgpu::Queue,
    adapter: wgpu::Adapter,
}

fn new_gpu() -> Result<Gpu, String> {
    let instance = wgpu::Instance::default();
    let adapter = pollster::block_on(instance.request_adapter(&wgpu::RequestAdapterOptions::default()))
        .map_err(|e| format!("no GPU adapter: {e}"))?;
    let limits = wgpu::Limits::downlevel_defaults().using_resolution(adapter.limits());
    let wanted = wgpu::Features::DEPTH32FLOAT_STENCIL8;
    let (device, queue) = pollster::block_on(adapter.request_device(&wgpu::DeviceDescriptor {
        required_limits: limits,
        required_features: adapter.features() & wanted,
        memory_hints: wgpu::MemoryHints::MemoryUsage,
        ..Default::default()
    }))
    .map_err(|e| format!("no GPU device: {e}"))?;
    Ok(Gpu { device, queue, adapter })
}

/// MTLDevice.currentAllocatedSize, or 0 off Metal.
fn metal_allocated(device: &wgpu::Device) -> u64 {
    use objc2_metal::MTLDevice;
    unsafe {
        device
            .as_hal::<wgpu::hal::api::Metal>()
            .map(|d| d.raw_device().currentAllocatedSize() as u64)
            .unwrap_or(0)
    }
}

fn metal_families(device: &wgpu::Device) -> String {
    use objc2_metal::{MTLDevice, MTLGPUFamily};
    let fams = [
        ("Apple1", MTLGPUFamily::Apple1),
        ("Apple2", MTLGPUFamily::Apple2),
        ("Apple3", MTLGPUFamily::Apple3),
        ("Apple4", MTLGPUFamily::Apple4),
        ("Apple5", MTLGPUFamily::Apple5),
        ("Apple6", MTLGPUFamily::Apple6),
        ("Apple7", MTLGPUFamily::Apple7),
        ("Apple8", MTLGPUFamily::Apple8),
        ("Apple9", MTLGPUFamily::Apple9),
        ("Mac2", MTLGPUFamily::Mac2),
        ("Common3", MTLGPUFamily::Common3),
        ("Metal3", MTLGPUFamily::Metal3),
    ];
    unsafe {
        device
            .as_hal::<wgpu::hal::api::Metal>()
            .map(|d| {
                let raw = d.raw_device();
                let mut s = format!("name={} ", raw.name());
                for (n, f) in fams {
                    if raw.supportsFamily(f) {
                        s.push_str(n);
                        s.push(' ');
                    }
                }
                s
            })
            .unwrap_or_default()
    }
}

thread_local! {
    // The last draw's encode counts per perf level: P instr, P cycles, E instr, E cycles.
    static LAST_LEVELS: std::cell::Cell<[u64; 4]> = const { std::cell::Cell::new([0; 4]) };
}

struct Session {
    gpu: Gpu,
    canvas: Canvas,
    painter: Painter,
    target: wgpu::Texture,
    size: (u32, u32),
    in_flight: Option<wgpu::SubmissionIndex>,
    last_end: Option<Instant>,
}

impl Session {
    fn new(scene: SceneOptions) -> Result<Self, String> {
        let gpu = new_gpu()?;
        let size = scene.frame;
        let painter = Painter::new(scene);
        let renderer = WGPURenderer::new(gpu.device.clone(), gpu.queue.clone());
        let mut canvas =
            Canvas::new_with_text_context(renderer, painter.text_context()).map_err(|e| format!("canvas: {e:?}"))?;
        canvas.set_size(size.0, size.1, 1.0);
        canvas.set_transient_image_budget(1024 << 20);
        let target = gpu.device.create_texture(&wgpu::TextureDescriptor {
            label: Some("fvg-dev target"),
            size: wgpu::Extent3d {
                width: size.0,
                height: size.1,
                depth_or_array_layers: 1,
            },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: wgpu::TextureFormat::Rgba8Unorm,
            usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
            view_formats: &[],
        });
        Ok(Self {
            gpu,
            canvas,
            painter,
            target,
            size,
            in_flight: None,
            last_end: None,
        })
    }

    /// (encode ms, wall ms, encode instructions, encode cycles)
    fn draw(&mut self, tree: &usvg::Tree, zoom: f32) -> (f64, f64, u64, u64) {
        let l0 = thread_levels();
        let (i0, c0) = thread_counts();
        let started = Instant::now();
        self.painter.render(&mut self.canvas, tree, zoom);
        let commands = self.canvas.flush_to_output(&self.target);
        let encode = started.elapsed().as_secs_f64() * 1e3;
        let (i1, c1) = thread_counts();
        let l1 = thread_levels();
        LAST_LEVELS.with(|l| l.set(std::array::from_fn(|i| l1[i] - l0[i])));
        self.gpu.queue.submit(commands);
        self.gpu
            .device
            .poll(wgpu::PollType::wait_indefinitely())
            .expect("device lost");
        (encode, started.elapsed().as_secs_f64() * 1e3, i1 - i0, c1 - c0)
    }

    /// Pipelined, as an app with a frame in flight: encode and submit this frame, then wait for the previous
    /// one. Returns (encode ms, ms since the previous call).
    fn draw_pipelined(&mut self, tree: &usvg::Tree, zoom: f32) -> (f64, f64, u64, u64) {
        let (i0, c0) = thread_counts();
        let l0 = thread_levels();
        let started = Instant::now();
        self.painter.render(&mut self.canvas, tree, zoom);
        let commands = self.canvas.flush_to_output(&self.target);
        let encode = started.elapsed().as_secs_f64() * 1e3;
        let (i1, c1) = thread_counts();
        let l1 = thread_levels();
        LAST_LEVELS.with(|l| l.set(std::array::from_fn(|i| l1[i] - l0[i])));
        let index = self.gpu.queue.submit(commands);
        if let Some(prev) = self.in_flight.replace(index) {
            self.gpu
                .device
                .poll(wgpu::PollType::Wait {
                    submission_index: Some(prev),
                    timeout: None,
                })
                .expect("device lost");
        }
        let now = Instant::now();
        let interval = self.last_end.map_or(0.0, |t| (now - t).as_secs_f64() * 1e3);
        self.last_end = Some(now);
        (encode, interval, i1 - i0, c1 - c0)
    }

    fn read_pixels(&self) -> Vec<u8> {
        let (width, height) = self.size;
        let unpadded = width * 4;
        let align = wgpu::COPY_BYTES_PER_ROW_ALIGNMENT;
        let padded = unpadded.div_ceil(align) * align;
        let device = &self.gpu.device;
        let readback = device.create_buffer(&wgpu::BufferDescriptor {
            label: None,
            size: u64::from(padded * height),
            usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
            mapped_at_creation: false,
        });
        let mut encoder = device.create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
        encoder.copy_texture_to_buffer(
            wgpu::TexelCopyTextureInfo {
                texture: &self.target,
                mip_level: 0,
                origin: wgpu::Origin3d::ZERO,
                aspect: wgpu::TextureAspect::All,
            },
            wgpu::TexelCopyBufferInfo {
                buffer: &readback,
                layout: wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(padded),
                    rows_per_image: Some(height),
                },
            },
            wgpu::Extent3d {
                width,
                height,
                depth_or_array_layers: 1,
            },
        );
        self.gpu.queue.submit(Some(encoder.finish()));
        let slice = readback.slice(..);
        slice.map_async(wgpu::MapMode::Read, |_| {});
        device.poll(wgpu::PollType::wait_indefinitely()).expect("device lost");
        let mapped = slice.get_mapped_range().expect("mapped");
        mapped
            .chunks(padded as usize)
            .flat_map(|row| &row[..unpadded as usize])
            .copied()
            .collect()
    }
}

// ---------------------------------------------------------------- helpers

fn env(name: &str, default: &str) -> String {
    std::env::var(name).unwrap_or_else(|_| default.to_string())
}

fn parse_pair(v: &str, sep: char) -> (f32, f32) {
    let (a, b) = v.split_once(sep).expect("pair");
    (a.trim().parse().unwrap(), b.trim().parse().unwrap())
}

fn scene_options(frame: &str, boxv: &str) -> SceneOptions {
    let mut scene = SceneOptions::default();
    let (w, h) = parse_pair(frame, 'x');
    scene.frame = (w as u32, h as u32);
    let (size, at) = boxv.split_once('@').expect("SIZE@X,Y");
    scene.box_size = size.parse().unwrap();
    scene.box_at = parse_pair(at, ',');
    scene
}

fn median(v: &mut [f64]) -> f64 {
    if v.is_empty() {
        return f64::NAN;
    }
    v.sort_by(|a, b| a.partial_cmp(b).unwrap());
    v[v.len() / 2]
}

// ---------------------------------------------------------------- modes

fn probe(out: &str, tag: &str) -> Result<(), String> {
    let gpu = new_gpu()?;
    let info = gpu.adapter.get_info();
    let mut s = String::new();
    writeln!(s, "adapter {info:?}").unwrap();
    writeln!(s, "families {}", metal_families(&gpu.device)).unwrap();
    writeln!(s, "features {:?}", gpu.adapter.features()).unwrap();
    writeln!(s, "limits max_texture_2d={}", gpu.adapter.limits().max_texture_dimension_2d).unwrap();
    writeln!(s, "allocated_at_start {}", metal_allocated(&gpu.device)).unwrap();
    for fmt in [
        wgpu::TextureFormat::Stencil8,
        wgpu::TextureFormat::Depth32FloatStencil8,
        wgpu::TextureFormat::Depth24PlusStencil8,
    ] {
        writeln!(s, "format {fmt:?} {:?}", gpu.adapter.get_texture_format_features(fmt)).unwrap();
    }
    // What a 1920x1080 stencil costs in each storage mode.
    for memoryless in [false, true] {
        let before = metal_allocated(&gpu.device);
        let mut usage = wgpu::TextureUsages::RENDER_ATTACHMENT;
        if memoryless {
            usage |= wgpu::TextureUsages::TRANSIENT_ATTACHMENT;
        }
        let t = gpu.device.create_texture(&wgpu::TextureDescriptor {
            label: None,
            size: wgpu::Extent3d {
                width: 1920,
                height: 1080,
                depth_or_array_layers: 1,
            },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: wgpu::TextureFormat::Stencil8,
            usage,
            view_formats: &[],
        });
        let after = metal_allocated(&gpu.device);
        writeln!(s, "stencil8 1920x1080 memoryless={memoryless}: allocated +{}", after - before).unwrap();
        drop(t);
    }
    std::fs::write(format!("{out}/probe-{tag}.txt"), &s).map_err(|e| e.to_string())?;
    eprint!("{s}");
    Ok(())
}

fn ab(res: &str, out: &str, tag: &str) -> Result<(), String> {
    let files: Vec<String> = env("FVG_FILES", "cards.svg,nested-16.svg")
        .split(',')
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty())
        .collect();
    let arms: Vec<String> = env("FVG_ARMS", "pr;backed").split(';').map(|s| s.trim().to_string()).collect();
    let pairs: usize = env("FVG_PAIRS", "14").parse().unwrap();
    let frames: usize = env("FVG_FRAMES", "201").parse().unwrap();
    let frame = env("FVG_FRAME", "1920x1080");
    let boxv = env("FVG_BOX", "1080@420,0");
    let zoom: f32 = env("FVG_ZOOM", "1").parse().unwrap();
    let pace_ms: f64 = env("FVG_PACE_MS", "0").parse().unwrap();
    // FVG_PIPELINE=1: one frame in flight; wall_ms is then the frame-to-frame interval (throughput).
    let pipeline = env("FVG_PIPELINE", "0") == "1";
    // FVG_SPIN=n: n threads spinning for the whole run, to hold the CPU in its fastest state (A/B of CPU state).
    let spin: usize = env("FVG_SPIN", "0").parse().unwrap();
    let stop = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
    let spinners: Vec<_> = (0..spin)
        .map(|_| {
            let stop = stop.clone();
            std::thread::spawn(move || {
                let mut x = 1u64;
                while !stop.load(std::sync::atomic::Ordering::Relaxed) {
                    for _ in 0..10000 {
                        x = x.wrapping_mul(6364136223846793005).wrapping_add(1);
                    }
                    std::hint::black_box(x);
                }
            })
        })
        .collect();
    let opt = usvg::Options::default();
    let trees: Vec<(String, usvg::Tree)> = files
        .iter()
        .map(|f| {
            let path = if f.starts_with('/') { f.clone() } else { format!("{res}/workloads/{f}") };
            svg::load(&path, &opt).map(|(t, _)| (f.trim_end_matches(".svg").to_string(), t))
        })
        .collect::<Result<_, _>>()?;
    let csv_path = format!("{out}/ab-{tag}.csv");
    let mut csv = std::fs::File::create(&csv_path).map_err(|e| e.to_string())?;
    writeln!(
        csv,
        "tag,pair,slot,arm,file,frame,encode_ms,wall_ms,post_ms,enc_instr,enc_cycles,\
         ml_passes,backed_passes,screen_passes,nostencil_passes,stencils_created,create_us,finish_us,begin_us,render_passes,footprint,metal_alloc,enc_p_instr,enc_p_cyc,enc_e_instr,enc_e_cyc,task_user,task_sys,task_instr,task_cyc,task_pinstr,task_pcyc,task_energy"
    )
    .unwrap();
    let mut summary = String::new();
    for pair in 0..pairs {
        let order: Vec<&String> = if pair % 2 == 0 { arms.iter().collect() } else { arms.iter().rev().collect() };
        for (slot, arm) in order.into_iter().enumerate() {
            for (name, tree) in &trees {
                let knob = if arm == "pr" { String::new() } else { arm.replace('+', ",") };
                std::env::set_var("FVG_STENCIL", knob);
                let mut session = Session::new(scene_options(&frame, &boxv))?;
                let _ = WGPURenderer::diag_take_stats();
                let mut posts = Vec::with_capacity(frames);
                let mut rows = String::new();
                let mut next = Instant::now();
                for f in 0..frames {
                    if pace_ms > 0.0 {
                        // A display-paced loop: each frame starts on the next tick.
                        let now = Instant::now();
                        if next > now {
                            std::thread::sleep(next - now);
                        }
                        next = next.max(now) + std::time::Duration::from_secs_f64(pace_ms / 1e3);
                    }
                    let w0 = task_words();
                    let (enc, wall, ei, ec) = if pipeline {
                        session.draw_pipelined(tree, zoom)
                    } else {
                        session.draw(tree, zoom)
                    };
                    let lv = LAST_LEVELS.with(|l| l.get());
                    let st = WGPURenderer::diag_take_stats();
                    let passes: u32 = session.canvas.renderer().last_frame_slices().iter().sum();
                    let words = task_words();
                    let alloc = if f == 0 || f + 1 == frames { metal_allocated(&session.gpu.device) } else { 0 };
                    writeln!(
                        rows,
                        "{tag},{pair},{slot},{arm},{name},{f},{enc:.4},{wall:.4},{:.4},{ei},{ec},{},{},{},{},{},{:.1},{:.1},{:.1},{passes},{},{alloc},{},{},{},{},{},{},{},{},{},{},{}",
                        wall - enc,
                        st[0],
                        st[1],
                        st[2],
                        st[3],
                        st[4],
                        st[5] as f64 / 1e3,
                        st[6] as f64 / 1e3,
                        st[7] as f64 / 1e3,
                        words[9],
                        lv[0],
                        lv[1],
                        lv[2],
                        lv[3],
                        words[2] - w0[2],
                        words[3] - w0[3],
                        words[31] - w0[31],
                        words[32] - w0[32],
                        words[40] - w0[40],
                        words[41] - w0[41],
                        words[42] - w0[42]
                    )
                    .unwrap();
                    if f > 0 {
                        posts.push(wall);
                    }
                }
                csv.write_all(rows.as_bytes()).unwrap();
                let line = format!(
                    "pair {pair} slot {slot} arm {arm:>12} {name:>10}: wall median {:.3} ms (memoryless={})\n",
                    median(&mut posts),
                    session.canvas.renderer().diag_memoryless()
                );
                eprint!("{line}");
                summary.push_str(&line);
                drop(session);
            }
        }
    }
    stop.store(true, std::sync::atomic::Ordering::Relaxed);
    for t in spinners {
        let _ = t.join();
    }
    std::fs::write(format!("{out}/ab-{tag}.txt"), summary).map_err(|e| e.to_string())?;
    Ok(())
}

fn corpus(res: &str, out: &str, tag: &str) -> Result<(), String> {
    let list = env("FVG_LIST", "corpus/list.tsv");
    let list = if list.starts_with('/') { list } else { format!("{res}/{list}") };
    let entries: Vec<(String, String)> = std::fs::read_to_string(&list)
        .map_err(|e| format!("{list}: {e}"))?
        .lines()
        .filter_map(|l| l.split_once('\t').map(|(k, p)| (k.to_string(), p.to_string())))
        .collect();
    let framings: Vec<(String, String, String, f32)> = env("FVG_FRAMINGS", "hd:1920x1080:1080@420,0:1")
        .split(';')
        .filter(|s| !s.is_empty())
        .map(|f| {
            let p: Vec<&str> = f.split(':').collect();
            (p[0].to_string(), p[1].to_string(), p[2].to_string(), p[3].parse().unwrap())
        })
        .collect();
    let start: usize = env("FVG_START", "0").parse().unwrap();
    let dir = format!("{out}/frames");
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    let mut csv = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(format!("{out}/corpus-{tag}.csv"))
        .map_err(|e| e.to_string())?;
    let opt = usvg::Options::default();
    for (name, frame, boxv, zoom) in &framings {
        // One canvas per framing, as the desktop harness renders each frame in a fresh process: a new
        // session every 50 files bounds what the pools keep.
        let mut session: Option<Session> = None;
        for (i, (key, path)) in entries.iter().enumerate().skip(start) {
            if i % 50 == 0 {
                session = None;
            }
            let png = format!("{dir}/{key}@{name}.png");
            if std::path::Path::new(&png).exists() {
                continue;
            }
            let path = if path.starts_with('/') { path.clone() } else { format!("{res}/{path}") };
            let status = match svg::load(&path, &opt) {
                Err(e) => format!("parse:{}", e.replace(',', ";").replace('\n', " ")),
                Ok((tree, _)) => {
                    // A fresh canvas per file, as the desktop harness renders each file in its own process.
                    session = None;
                    let s = session.get_or_insert_with(|| Session::new(scene_options(frame, boxv)).expect("session"));
                    let (enc, wall, _, _) = s.draw(&tree, *zoom);
                    let px = s.read_pixels();
                    let (w, h) = s.size;
                    match image::save_buffer(&png, &px, w, h, image::ColorType::Rgba8) {
                        Ok(()) => format!("ok,{enc:.3},{wall:.3}"),
                        Err(e) => format!("save:{e}"),
                    }
                }
            };
            writeln!(csv, "{tag},{name},{key},{i},{status}").unwrap();
            if i % 25 == 0 {
                std::fs::write(format!("{out}/progress-{tag}.txt"), format!("{name} {i}/{}\n", entries.len())).ok();
            }
        }
    }
    Ok(())
}

/// Runs the mode FVG_MODE names; resources from `res`, outputs into `out`. Returns 0 on success.
pub fn run(res: &str, out: &str) -> i32 {
    let tag = env("FVG_TAG", "run");
    let mode = env("FVG_MODE", "probe");
    let _ = std::fs::remove_file(format!("{out}/done-{tag}.txt"));
    let r = match mode.as_str() {
        "probe" => probe(out, &tag),
        "ab" => ab(res, out, &tag),
        "corpus" => corpus(res, out, &tag),
        "none" => Ok(()),
        other => Err(format!("unknown FVG_MODE {other}")),
    };
    let status = match &r {
        Ok(()) => "ok".to_string(),
        Err(e) => format!("error {e}"),
    };
    std::fs::write(format!("{out}/done-{tag}.txt"), format!("{tag} {mode} {status}\n")).ok();
    i32::from(r.is_err())
}

/// C entry for the app.
///
/// # Safety
/// Both arguments must be NUL-terminated strings.
#[no_mangle]
pub unsafe extern "C" fn fvg_run(res: *const c_char, out: *const c_char) -> i32 {
    let s = |p: *const c_char| unsafe { CStr::from_ptr(p) }.to_string_lossy().into_owned();
    run(&s(res), &s(out))
}
