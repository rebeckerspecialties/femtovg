//! The pool of transient offscreen images: layer backing stores, filtered
//! results, filter-chain scratches and shadow coverage.
//!
//! A transient is live from its acquire until the pool deletes it. Between
//! a release and the next acquire it is free for any acquire of the same
//! size and flags, so a frame's peak transient memory is what is live at
//! once - nesting depth times layer size - not the sum over every layer,
//! chain and shadow it draws. The flush keeps the released transients for
//! the frames to come instead of deleting them: a frame that draws the same
//! layers and shadows as the last one - every frame of an animation at one
//! zoom - creates no image at all, and a store's render-target companions
//! (the wgpu backend's stencil buffer per texture) survive with it. What no
//! frame has taken for [`RETAIN_FRAMES`] consecutive frames is deleted at
//! the flush, and what this frame has not taken is evicted, least recently
//! used first, when an acquire would otherwise pass the budget: the budget
//! bounds the live transients with the retained ones counted, and retention
//! never costs a layer its admission. Deleting only what no recorded
//! command reads is what keeps this safe: a transient taken or released this
//! frame may be read by a command the flush has yet to execute, so it lives
//! at least until then; one untouched since the last flush is referenced by
//! nothing. A layer open across the flush holds its images: they stay live,
//! in use and out of the free list until the layer ends or is discarded.
//! Reuse needs no synchronization: commands execute in order, so a later
//! layer drawing into an image an earlier layer's composite reads is
//! well-defined, and each consumer clears or fully overwrites the image it
//! takes.

use crate::image::ImageStore;
use crate::renderer::Renderer;
use crate::{ErrorKind, ImageFlags, ImageId, ImageInfo, PixelFormat};
use std::collections::{HashMap, HashSet};

#[derive(Debug, Default)]
pub(crate) struct FreeImages {
    by_info: HashMap<ImageInfo, Vec<ImageId>>,
    ids: HashSet<ImageId>,
}

impl FreeImages {
    #[cfg(test)]
    pub(crate) fn len(&self) -> usize {
        self.ids.len()
    }

    #[cfg(test)]
    pub(crate) fn is_empty(&self) -> bool {
        self.ids.is_empty()
    }

    fn contains(&self, id: &ImageId) -> bool {
        self.ids.contains(id)
    }

    fn insert(&mut self, info: ImageInfo, id: ImageId) {
        let inserted = self.ids.insert(id);
        debug_assert!(inserted, "transient released twice");
        self.by_info.entry(info).or_default().push(id);
    }

    fn take_exact(&mut self, info: ImageInfo) -> Option<ImageId> {
        let bucket = self.by_info.get_mut(&info)?;
        let id = bucket.pop()?;
        let empty = bucket.is_empty();
        self.ids.remove(&id);
        if empty {
            self.by_info.remove(&info);
        }
        Some(id)
    }

    fn remove(&mut self, info: ImageInfo, id: ImageId) -> bool {
        if !self.ids.remove(&id) {
            return false;
        }
        if let Some(bucket) = self.by_info.get_mut(&info) {
            if let Some(at) = bucket.iter().position(|&free| free == id) {
                bucket.swap_remove(at);
            }
            if bucket.is_empty() {
                self.by_info.remove(&info);
            }
        }
        true
    }
}

/// Default cap on live transient memory. A Raspberry Pi Zero's GPU share is
/// 64-128 MB in total, so integrations targeting it set a smaller budget; see
/// [`crate::Canvas::set_transient_image_budget`].
pub(crate) const DEFAULT_BUDGET: usize = 128 * 1024 * 1024;

/// Consecutive frames a released transient may go untaken before the flush
/// deletes it: a store no frame took for this many frames is gone at the
/// last of them. Two keeps a layer drawn every other frame, and a size class
/// a zoom step leaves and returns to, from re-creating their stores; under a
/// continuous zoom, where every frame is a new size class, it holds the two
/// previous frames' stores alongside the current frame's until the budget
/// evicts them.
pub(crate) const RETAIN_FRAMES: u64 = 2;

/// Layer stores round up to this many pixels per axis. Sibling layers whose
/// scissors or blur reaches differ by a few pixels then request the same
/// size and share one pooled store instead of each holding its own; the cost
/// is at most 63 px per axis (a tenth of a 1080 px layer) and the extra area
/// is clipped away at the composite.
pub(crate) const LAYER_GRANULARITY: usize = 64;

/// Shadow coverage rounds more finely. Shadows are many, small and
/// differently sized (text, icons), and their coverage images are cleared and
/// blurred over their whole area: modelled on a frame of 600 glyph-sized
/// shadows, exact sizes allocate 650 images per frame, 8 px rounding 60 (for
/// 18 % more fill), 64 px rounding 8 (for 235 % more fill).
pub(crate) const SHADOW_GRANULARITY: usize = 8;

pub(crate) fn round_up(n: usize, granularity: usize) -> usize {
    debug_assert_ne!(granularity, 0);
    n.checked_add(granularity - 1)
        .and_then(|n| n.checked_div(granularity))
        .and_then(|n| n.checked_mul(granularity))
        .unwrap_or(usize::MAX)
}

#[cfg(test)]
mod tests {
    use super::round_up;

    #[test]
    fn round_up_saturates_instead_of_wrapping() {
        assert_eq!(round_up(65, 64), 128);
        assert_eq!(round_up(usize::MAX, 64), usize::MAX);
    }
}

#[derive(Debug)]
pub(crate) struct TransientPool {
    /// Every live transient: taken this frame, held by an open layer, or
    /// retained from an earlier frame.
    pub(crate) images: Vec<ImageId>,
    /// Transients whose last consumer command has been recorded; a subset of
    /// `images`, taken by the next acquire of the same size and flags, this
    /// frame or a later one.
    pub(crate) free: FreeImages,
    /// Images a recorded command may reference: released at least once since
    /// they were created. A failed reservation may delete only images absent
    /// from this set; one in it goes back to the free list.
    recorded: HashSet<ImageId>,
    /// The frame of each live transient's last acquire or release: the last
    /// frame whose commands may read it.
    last_used: HashMap<ImageId, u64>,
    /// Backend-estimated allocation charged for `images`.
    bytes: usize,
    budget: usize,
    /// Flushes so far: the current frame, stamped on every acquire and
    /// release.
    frame: u64,
}

impl TransientPool {
    pub(crate) fn new(budget: usize) -> Self {
        Self {
            images: Vec::new(),
            free: FreeImages::default(),
            recorded: HashSet::new(),
            last_used: HashMap::new(),
            bytes: 0,
            budget,
            frame: 0,
        }
    }

    pub(crate) fn bytes(&self) -> usize {
        self.bytes
    }

    /// Whether `id` is a live transient: a layer's store or scratch.
    pub(crate) fn owns(&self, id: ImageId) -> bool {
        self.images.contains(&id)
    }

    /// Takes effect at the next acquire or flush, which evict down to it.
    pub(crate) fn set_budget(&mut self, bytes: usize) {
        self.budget = bytes;
    }

    /// A pooled image of exactly `width` x `height` with `flags` if one is
    /// free, otherwise a fresh RGBA8 image counted against the budget - after
    /// evicting retained images this frame has not touched, if that is what
    /// it takes to fit.
    pub(crate) fn acquire<T: Renderer>(
        &mut self,
        images: &mut ImageStore<T::Image>,
        renderer: &mut T,
        width: usize,
        height: usize,
        flags: ImageFlags,
    ) -> Result<ImageId, ErrorKind> {
        self.acquire_reserving(images, renderer, width, height, flags, 0)
    }

    pub(crate) fn acquire_reserving<T: Renderer>(
        &mut self,
        images: &mut ImageStore<T::Image>,
        renderer: &mut T,
        width: usize,
        height: usize,
        flags: ImageFlags,
        headroom: usize,
    ) -> Result<ImageId, ErrorKind> {
        let info = ImageInfo::new(flags, width, height, PixelFormat::Rgba8);
        // Taken off the free list first so the eviction below cannot pick it.
        let reused = self.free.take_exact(info);
        let bytes = if reused.is_some() {
            0
        } else {
            renderer.transient_image_cost(info)
        };
        let needed = bytes.saturating_add(headroom);
        // Retained images this frame has not touched make room; this also
        // enforces a budget lowered since the last flush.
        if needed <= self.budget {
            self.evict_untouched(images, renderer, self.budget - needed);
        }
        if self.bytes.saturating_add(needed) > self.budget {
            if let Some(id) = reused {
                self.free.insert(info, id);
            }
            return Err(ErrorKind::TransientImageBudgetExceeded);
        }
        if let Some(id) = reused {
            self.last_used.insert(id, self.frame);
            return Ok(id);
        }
        let id = images.alloc(renderer, info)?;
        self.bytes = self.bytes.saturating_add(bytes);
        self.images.push(id);
        self.last_used.insert(id, self.frame);
        Ok(id)
    }

    /// Returns an image to the pool once every command that reads it has
    /// been recorded. Whoever takes it next must clear or overwrite it.
    pub(crate) fn release<I>(&mut self, images: &ImageStore<I>, id: ImageId) {
        debug_assert!(self.images.contains(&id), "released image is not a transient");
        debug_assert!(!self.free.contains(&id), "transient released twice");
        self.recorded.insert(id);
        self.last_used.insert(id, self.frame);
        self.free
            .insert(images.info(id).expect("a transient has image info"), id);
    }

    /// Rolls back an admission that recorded no commands. A fresh image can
    /// be deleted immediately; a reused one may still back an earlier command.
    pub(crate) fn rollback<T: Renderer>(&mut self, images: &mut ImageStore<T::Image>, renderer: &mut T, id: ImageId) {
        debug_assert!(self.images.contains(&id), "rolled back image is not a transient");
        debug_assert!(!self.free.contains(&id), "transient rolled back twice");
        if self.recorded.contains(&id) {
            self.free
                .insert(images.info(id).expect("a transient has image info"), id);
            return;
        }
        self.delete(images, renderer, id);
    }

    /// The flush. Retains every released transient for the frames to come,
    /// deletes those no frame took for [`RETAIN_FRAMES`] frames and any never
    /// released (nothing will release it now), then evicts the least recently
    /// used down to the budget should it have been lowered. The images in
    /// `held` (of layers still open across the flush) stay live and in use.
    pub(crate) fn end_frame<T: Renderer>(
        &mut self,
        images: &mut ImageStore<T::Image>,
        renderer: &mut T,
        held: &[ImageId],
    ) {
        self.frame += 1;
        let held: HashSet<ImageId> = held.iter().copied().collect();
        let stale: Vec<ImageId> = self
            .images
            .iter()
            .copied()
            .filter(|id| !held.contains(id))
            .filter(|id| !self.free.contains(id) || self.frame - self.last_used(*id) > RETAIN_FRAMES)
            .collect();
        for id in stale {
            self.delete(images, renderer, id);
        }
        self.evict_untouched(images, renderer, self.budget);
    }

    fn last_used(&self, id: ImageId) -> u64 {
        self.last_used.get(&id).copied().unwrap_or(0)
    }

    /// Deletes free transients no command of this frame reads - those
    /// untouched since the last flush - least recently used first, until the
    /// pool holds at most `target` bytes or none is left.
    fn evict_untouched<T: Renderer>(&mut self, images: &mut ImageStore<T::Image>, renderer: &mut T, target: usize) {
        if self.bytes <= target {
            return;
        }
        let mut candidates: Vec<(u64, ImageId)> = self
            .images
            .iter()
            .copied()
            .filter(|id| self.free.contains(id))
            .map(|id| (self.last_used(id), id))
            .filter(|&(last_used, _)| last_used < self.frame)
            .collect();
        candidates.sort_unstable();
        for (_, id) in candidates {
            if self.bytes <= target {
                break;
            }
            self.delete(images, renderer, id);
        }
    }

    fn delete<T: Renderer>(&mut self, images: &mut ImageStore<T::Image>, renderer: &mut T, id: ImageId) {
        if let Some(at) = self.images.iter().position(|&image| image == id) {
            self.images.swap_remove(at);
            self.bytes = self.bytes.saturating_sub(image_cost(images, renderer, id));
        }
        if let Some(info) = images.info(id) {
            self.free.remove(info, id);
        }
        self.recorded.remove(&id);
        self.last_used.remove(&id);
        images.remove(renderer, id);
    }
}

/// Backend-estimated allocation charged for an image.
fn image_cost<I, R: Renderer<Image = I>>(images: &ImageStore<I>, renderer: &R, id: ImageId) -> usize {
    images
        .info(id)
        .map(|info| renderer.transient_image_cost(info))
        .unwrap_or(0)
}
