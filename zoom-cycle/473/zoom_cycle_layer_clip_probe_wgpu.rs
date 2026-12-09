//! #473 probe: a layer that ends with a stencil clip still set, then a second layer on the pooled store, through a
//! zoom cycle on one canvas, with the default clip-mask budget and with none. PNGs to $PROBE_OUT; no-op without it.
mod common;

use femtovg::{Color, FillRule, LayerEffects, Paint, Path};

const LADDER: [f32; 21] = [
    1.0, 1.25, 1.5, 1.75, 2.0, 3.0, 4.0, 3.0, 2.0, 1.75, 1.5, 1.25, 1.0, 0.75, 0.5, 0.33, 0.25, 0.33, 0.5, 0.75, 1.0,
];

fn scene(canvas: &mut femtovg::Canvas<femtovg::renderer::WGPURenderer>, frame: (u32, u32), zoom: f32, budget: bool) {
    if !budget {
        canvas.set_clip_mask_budget(0);
    }
    // A 400 x 300 scene fitted to the frame's height, zoomed about scene (160, 150).
    let (w, h) = (frame.0 as f32, frame.1 as f32);
    let fit = h / 300.0;
    let bx = (w - 400.0 * fit) / 2.0;
    let (px, py) = (bx + 160.0 * fit, 150.0 * fit);
    canvas.save();
    canvas.translate(px, py);
    canvas.scale(zoom, zoom);
    canvas.translate(-px, -py);
    canvas.translate(bx, 0.0);
    canvas.scale(fit, fit);
    let _ = canvas.begin_layer(&LayerEffects::new());
    // Two contours keep the clip off the analytic shape paths.
    let mut clip = Path::new();
    clip.rect(40.0, 40.0, 120.0, 220.0);
    clip.rect(40.0, 40.0, 120.0, 220.0);
    canvas.clip_path(&clip, FillRule::NonZero);
    let mut all = Path::new();
    all.rect(0.0, 0.0, 400.0, 300.0);
    canvas.fill_path(&all, &Paint::color(Color::rgb(255, 165, 0)));
    canvas.end_layer();
    let _ = canvas.begin_layer(&LayerEffects::new());
    let mut bars = Path::new();
    bars.rect(20.0, 130.0, 360.0, 40.0);
    bars.rect(200.0, 20.0, 30.0, 260.0);
    bars.rect(300.0, 20.0, 30.0, 260.0);
    canvas.fill_path(&bars, &Paint::color(Color::rgb(20, 30, 140)));
    canvas.end_layer();
    canvas.restore();
}

fn save(dir: &str, name: &str, frame: (u32, u32), rgba: &[u8]) {
    image::save_buffer(format!("{dir}/{name}.png"), rgba, frame.0, frame.1, image::ExtendedColorType::Rgba8).unwrap();
}

#[test]
fn layer_clip_zoom_cycle() {
    let Ok(dir) = std::env::var("PROBE_OUT") else { return };
    let Some((device, queue)) = common::headless_device() else { return };
    for budget in [false, true] {
        let tag = if budget { "masks" } else { "stencil" };
        for (name, frame) in [("p480", (854u32, 480u32)), ("hd", (1920, 1080))] {
            let frames = common::render_frames(&device, &queue, frame.0, frame.1, Color::white(), LADDER.len(), |c, i| {
                scene(c, frame, LADDER[i], budget)
            });
            for (i, rgba) in frames.iter().enumerate() {
                save(&dir, &format!("{tag}-{name}-step{i:02}"), frame, rgba);
            }
            for z in [0.25f32, 0.33, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 3.0, 4.0] {
                let rgba = common::render_rgba(&device, &queue, frame.0, frame.1, Color::white(), |c| {
                    scene(c, frame, z, budget)
                });
                save(&dir, &format!("{tag}-{name}-fresh{z}"), frame, &rgba);
            }
        }
    }
}
