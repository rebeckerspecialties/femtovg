#!/usr/bin/env python3
"""Applies the A10X memoryless diagnostic knobs (FVG_STENCIL env) to src/renderer/wgpu.rs of a femtovg checkout
at pr/464 (675882d0). Run from the checkout's root."""
import re
p='src/renderer/wgpu.rs'
s=open(p).read()
def rep(old,new,count=1):
    global s
    assert s.count(old)==count, (old, s.count(old))
    s=s.replace(old,new)

rep("/// A render target's stencil: the texture its passes attach,",
'''// ---- A10X memoryless diagnostics (not for upstream) ----
// FVG_STENCIL: comma list. backed = image stencils get storage (accounting unchanged);
// backed_all = renderer behaves as on an adapter without memoryless; d32s8 = Depth32FloatStencil8;
// shared = one memoryless stencil per size; attach_all = image passes always attach their stencil;
// screen_ml = the screen stencil is memoryless too when no clip is armed across passes.
pub(crate) mod diag {
    use std::sync::atomic::{AtomicU32, AtomicU64, Ordering::Relaxed};
    pub const BACKED: u32 = 1;
    pub const BACKED_ALL: u32 = 2;
    pub const D32S8: u32 = 4;
    pub const SHARED: u32 = 8;
    pub const ATTACH_ALL: u32 = 16;
    pub const SCREEN_ML: u32 = 32;
    pub static KNOBS: AtomicU32 = AtomicU32::new(0);
    // passes attaching: memoryless image stencil, backed image stencil, screen stencil, none; stencils created
    pub static STATS: [AtomicU64; 6] = [const { AtomicU64::new(0) }; 6];
    pub fn load_env() {
        let mut k = 0;
        for f in std::env::var("FVG_STENCIL").unwrap_or_default().split(',') {
            k |= match f.trim() {
                "backed" => BACKED,
                "backed_all" => BACKED_ALL,
                "d32s8" => D32S8,
                "shared" => SHARED,
                "attach_all" => ATTACH_ALL,
                "screen_ml" => SCREEN_ML,
                _ => 0,
            };
        }
        KNOBS.store(k, Relaxed);
    }
    pub fn on(flag: u32) -> bool {
        KNOBS.load(Relaxed) & flag != 0
    }
    pub fn bump(i: usize) {
        STATS[i].fetch_add(1, Relaxed);
    }
    pub fn take() -> [u64; 6] {
        std::array::from_fn(|i| STATS[i].swap(0, Relaxed))
    }
    pub fn format() -> wgpu::TextureFormat {
        if on(D32S8) {
            wgpu::TextureFormat::Depth32FloatStencil8
        } else {
            wgpu::TextureFormat::Stencil8
        }
    }
}

/// A render target's stencil: the texture its passes attach,''')

s, n = re.subn(r'format: wgpu::TextureFormat::Stencil8,(\s+depth_write_enabled)', r'format: diag::format(),\1', s)
assert n == 1
rep('''        format: wgpu::TextureFormat::Stencil8,
        view_formats: &[],
        usage,''','''        format: diag::format(),
        view_formats: &[],
        usage,''')
rep('''    let mut usage = wgpu::TextureUsages::RENDER_ATTACHMENT;
    if memoryless {''','''    let mut usage = wgpu::TextureUsages::RENDER_ATTACHMENT;
    diag::bump(4);
    if memoryless {''')
rep('''            memoryless_stencil: device.adapter_info().transient_saves_memory == Some(true),''',
'''            memoryless_stencil: {
                diag::load_env();
                device.adapter_info().transient_saves_memory == Some(true) && !diag::on(diag::BACKED_ALL)
            },''')
rep('''    pub fn last_frame_slices(&self) -> &[u32] {
        &self.last_frame_slices
    }
}''','''    pub fn last_frame_slices(&self) -> &[u32] {
        &self.last_frame_slices
    }

    /// Diagnostics: passes with a memoryless image / backed image / screen / no stencil, stencils created.
    pub fn diag_take_stats() -> [u64; 6] {
        diag::take()
    }

    /// Diagnostics: whether image stencils are memoryless by default.
    pub fn diag_memoryless(&self) -> bool {
        self.memoryless_stencil
    }
}''')
rep('''            StencilTarget::None => return None,
            StencilTarget::Screen => (
                &mut *self.screen_stencil,
                self.screen_view[0] as u32,
                self.screen_view[1] as u32,
                false,
            ),''','''            StencilTarget::None => {
                diag::bump(3);
                return None;
            }
            StencilTarget::Screen => (
                &mut *self.screen_stencil,
                self.screen_view[0] as u32,
                self.screen_view[1] as u32,
                diag::on(diag::SCREEN_ML) && self.memoryless_stencil,
            ),''')
rep('''                texture.height(),
                self.memoryless_stencil,
            ),
        };''','''                texture.height(),
                self.memoryless_stencil && !diag::on(diag::BACKED),
            ),
        };
        let is_screen = matches!(self.stencil_target, StencilTarget::Screen);''')
rep('''        let (used, armed_at_end) = StencilUse::ahead(ahead, armed);
        if !used {
            return None;
        }''','''        let (used, armed_at_end) = StencilUse::ahead(ahead, armed);
        let used = used || (diag::on(diag::ATTACH_ALL) && !is_screen);
        if !used {
            diag::bump(3);
            return None;
        }''')
rep('''        let texture = state
            .texture
            .get_or_insert_with(|| create_stencil(&self.device, width, height, memoryless))
            .clone();''','''        let texture = if memoryless && diag::on(diag::SHARED) {
            // One memoryless stencil per size: nothing in it outlives the pass.
            state.texture = None;
            let device = &self.device;
            SHARED_ML.with(|m| {
                let mut m = m.borrow_mut();
                let t = m.entry((width, height)).or_insert_with(|| create_stencil(device, width, height, true));
                t.clone()
            })
        } else {
            state
                .texture
                .get_or_insert_with(|| create_stencil(&self.device, width, height, memoryless))
                .clone()
        };
        diag::bump(if is_screen {
            2
        } else if memoryless {
            0
        } else {
            1
        });''')
rep('''/// Whose stencil the current target's passes attach.''','''thread_local! {
    static SHARED_ML: std::cell::RefCell<HashMap<(u32, u32), wgpu::Texture>> = std::cell::RefCell::new(HashMap::new());
}

/// Whose stencil the current target's passes attach.''')
open(p,'w').write(s)

s=open(p).read()
rep('''                diag::load_env();
''','''                diag::load_env();
                SHARED_ML.with(|m| m.borrow_mut().clear());
''')
rep('''                    view,
                    depth_ops: None,
                    stencil_ops: Some(*ops),''','''                    view,
                    // A combined format's depth is cleared and dropped with the pass, never loaded.
                    depth_ops: diag::on(diag::D32S8).then_some(wgpu::Operations {
                        load: wgpu::LoadOp::Clear(1.0),
                        store: wgpu::StoreOp::Discard,
                    }),
                    stencil_ops: Some(*ops),''')
open(p,'w').write(s)

# --- timing breakdown (STATS 5..7: ns in create_stencil, frame encoder finish, begin_render_pass)
s=open(p).read()
rep('pub static STATS: [AtomicU64; 6] = [const { AtomicU64::new(0) }; 6];','pub static STATS: [AtomicU64; 8] = [const { AtomicU64::new(0) }; 8];')
rep('pub fn take() -> [u64; 6] {','pub fn take() -> [u64; 8] {')
rep('pub fn diag_take_stats() -> [u64; 6] {','pub fn diag_take_stats() -> [u64; 8] {')
rep('''    pub fn bump(i: usize) {
        STATS[i].fetch_add(1, Relaxed);
    }''','''    pub fn bump(i: usize) {
        STATS[i].fetch_add(1, Relaxed);
    }
    pub fn add_ns(i: usize, t: std::time::Instant) {
        STATS[i].fetch_add(t.elapsed().as_nanos() as u64, Relaxed);
    }''')
rep('''    diag::bump(4);
    if memoryless {
        usage |= wgpu::TextureUsages::TRANSIENT_ATTACHMENT;
    }
    device.create_texture(''','''    diag::bump(4);
    let t0 = std::time::Instant::now();
    if memoryless {
        usage |= wgpu::TextureUsages::TRANSIENT_ATTACHMENT;
    }
    let t = device.create_texture(''')
s=s.replace('''        format: diag::format(),
        view_formats: &[],
        usage,
    })
}''','''        format: diag::format(),
        view_formats: &[],
        usage,
    });
    diag::add_ns(5, t0);
    t
}''')
rep('''        self.slices.push(self.passes);
        (self.encoder.finish(), self.slices)''','''        self.slices.push(self.passes);
        let t0 = std::time::Instant::now();
        let r = (self.encoder.finish(), self.slices);
        diag::add_ns(6, t0);
        r''')
rep('''        let mut rpass = self.frame.encoder.begin_render_pass(&wgpu::RenderPassDescriptor {''','''        let t_begin = std::time::Instant::now();
        let mut rpass = self.frame.encoder.begin_render_pass(&wgpu::RenderPassDescriptor {''')
rep('''        rpass.set_vertex_buffer(0, self.vertex_buffer.slice(..));
        rpass.set_index_buffer(self.fan_indices.slice(..), wgpu::IndexFormat::Uint32);''','''        diag::add_ns(7, t_begin);
        rpass.set_vertex_buffer(0, self.vertex_buffer.slice(..));
        rpass.set_index_buffer(self.fan_indices.slice(..), wgpu::IndexFormat::Uint32);''')
open(p,'w').write(s)

# --- shared: one stencil per (size, storage) kept across frames, for unarmed image passes
s=open(p).read()
rep('''        let texture = if memoryless && diag::on(diag::SHARED) {
            // One memoryless stencil per size: nothing in it outlives the pass.
            state.texture = None;
            let device = &self.device;
            SHARED_ML.with(|m| {
                let mut m = m.borrow_mut();
                let t = m.entry((width, height)).or_insert_with(|| create_stencil(device, width, height, true));
                t.clone()
            })''','''        let texture = if !is_screen && !armed && !armed_at_end && diag::on(diag::SHARED) {
            // One stencil per size and storage mode, kept across frames: nothing in it outlives the pass.
            state.texture = None;
            let device = &self.device;
            SHARED_ML.with(|m| {
                let mut m = m.borrow_mut();
                let t = m
                    .entry((width, height, memoryless))
                    .or_insert_with(|| create_stencil(device, width, height, memoryless));
                t.clone()
            })''')
s=s.replace('HashMap<(u32, u32), wgpu::Texture>','HashMap<(u32, u32, bool), wgpu::Texture>')
open(p,'w').write(s)
