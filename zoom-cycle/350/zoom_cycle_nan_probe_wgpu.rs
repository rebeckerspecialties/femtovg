//! #350 probe: a [0, 0.5, 1] gradient, then the same with a NaN middle offset, on one canvas through a zoom
//! cycle (and each zoom on a fresh canvas). Writes PNGs to $PROBE_OUT; does nothing without it.
mod common;

use femtovg::{Color, Paint, Path};

const LADDER: [f32; 21] = [
    1.0, 1.25, 1.5, 1.75, 2.0, 3.0, 4.0, 3.0, 2.0, 1.75, 1.5, 1.25, 1.0, 0.75, 0.5, 0.33, 0.25, 0.33, 0.5, 0.75, 1.0,
];

fn scene(canvas: &mut femtovg::Canvas<femtovg::renderer::WGPURenderer>, frame: (u32, u32), zoom: f32) {
    // A 400 x 300 scene fitted into the frame's height at x = (w - h) / 2 + ..., zoomed about the B bar's centre.
    let (w, h) = (frame.0 as f32, frame.1 as f32);
    let fit = h / 400.0;
    let (bx, by) = ((w - h) / 2.0, 0.0);
    let (px, py) = (bx + 200.0 * fit, by + 200.0 * fit);
    canvas.save();
    canvas.translate(px, py);
    canvas.scale(zoom, zoom);
    canvas.translate(-px, -py);
    canvas.translate(bx, by);
    canvas.scale(fit, fit);
    let c0 = Color::rgb(30, 30, 220);
    let c1 = Color::rgb(30, 220, 30);
    let c2 = Color::rgb(220, 30, 30);
    let a = Paint::linear_gradient_stops(0.0, 0.0, 400.0, 0.0, [(0.0, c0), (0.5, c1), (1.0, c2)]);
    let b = Paint::linear_gradient_stops(0.0, 0.0, 400.0, 0.0, [(0.0, c0), (f32::NAN, c1), (1.0, c2)]);
    let mut pa = Path::new();
    pa.rect(0.0, 60.0, 400.0, 80.0);
    canvas.fill_path(&pa, &a);
    let mut pb = Path::new();
    pb.rect(0.0, 160.0, 400.0, 80.0);
    canvas.fill_path(&pb, &b);
    canvas.restore();
}

fn save(dir: &str, name: &str, frame: (u32, u32), rgba: &[u8]) {
    image::save_buffer(format!("{dir}/{name}.png"), rgba, frame.0, frame.1, image::ExtendedColorType::Rgba8).unwrap();
}

#[test]
fn nan_stop_zoom_cycle() {
    let Ok(dir) = std::env::var("PROBE_OUT") else { return };
    let Some((device, queue)) = common::headless_device() else { return };
    for (name, frame) in [("p480", (854u32, 480u32)), ("hd", (1920, 1080))] {
        let frames = common::render_frames(&device, &queue, frame.0, frame.1, Color::white(), LADDER.len(), |c, i| {
            scene(c, frame, LADDER[i])
        });
        for (i, rgba) in frames.iter().enumerate() {
            save(&dir, &format!("{name}-step{i:02}"), frame, rgba);
        }
        for z in [0.25f32, 0.33, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 3.0, 4.0] {
            let rgba = common::render_rgba(&device, &queue, frame.0, frame.1, Color::white(), |c| scene(c, frame, z));
            save(&dir, &format!("{name}-fresh{z}"), frame, &rgba);
        }
    }
}
