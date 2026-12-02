# Fill and stencil measurements

Apple M4 Max with a 40-core GPU, Metal, macOS 27.3 (26C5047e), Rust 1.100.0, and wgpu 30.0.2. These release builds compare upstream `a245c9f6` with `675882d0`. The harness and Cargo.lock match across the two builds. The SVG harness enabled wgpu, image-loading and textlayout, with clips, blends, filters, shadows, turbulence and text outlines active.

## Frame cost

Each workload ran for 14 alternating A/B pairs of 201 frames per process. Each process discarded its first frame from wall and encode medians. The table gives the median of the per-run medians, the median paired percentage change, and the minimum and maximum paired changes. Wall time includes GPU completion. Encode time includes the scene walk and CPU command encoding. The host ran these pairs after the test and build jobs finished. Load average immediately before the uninstrumented run was 8.39 12.62 13.73.

| Workload | Cost | Before (ms) | After (ms) | Paired median | Paired spread |
| --- | --- | --- | --- | --- | --- |
| Firefox empty state | wall | 0.538 | 0.518 | -3.4% | -7.7% to +34.4% |
| Firefox empty state | encode | 0.110 | 0.106 | -3.2% | -6.3% to +7.4% |
| UI cards | wall | 1.660 | 1.631 | -1.4% | -7.4% to +1.8% |
| UI cards | encode | 0.330 | 0.323 | -2.2% | -19.2% to +1.5% |
| Makeup icon | wall | 0.298 | 0.297 | -0.5% | -12.9% to +6.2% |
| Makeup icon | encode | 0.055 | 0.054 | +0.0% | -8.3% to +3.6% |
| 16 nested groups | wall | 3.795 | 3.260 | -14.3% | -16.8% to -3.0% |
| 16 nested groups | encode | 0.525 | 0.470 | -11.1% | -16.1% to +24.0% |

## Render-thread instructions

An independent diagnostic build of the same source reads macOS `thread_selfcounts` around the SVG scene walk and around the complete walk plus wgpu command encoding. Each of the 14 A/B pairs discards frame 1 of 201. The diagnostic builds are separate from the frame-time builds. The numbers below are instructions retired on the calling thread. Changes below about 2% can reflect code layout. The scene-walk changes on cards and the makeup icon exceeded that range.

| Workload | Scope | Before | After | Paired median | Paired spread |
| --- | --- | --- | --- | --- | --- |
| Firefox empty state | Scene walk | 690,367 | 683,741 | -0.9% | -1.6% to -0.5% |
| Firefox empty state | Walk + wgpu encode | 1,854,034 | 1,822,670 | -1.7% | -2.0% to -1.5% |
| UI cards | Scene walk | 1,220,665 | 1,189,044 | -2.7% | -3.3% to -1.8% |
| UI cards | Walk + wgpu encode | 4,705,648 | 4,647,768 | -1.3% | -1.4% to -1.0% |
| Makeup icon | Scene walk | 530,092 | 512,152 | -3.4% | -3.9% to -3.2% |
| Makeup icon | Walk + wgpu encode | 1,015,990 | 998,333 | -1.8% | -2.1% to -1.6% |
| 16 nested groups | Scene walk | 1,073,709 | 1,063,987 | -0.9% | -1.1% to -0.7% |
| 16 nested groups | Walk + wgpu encode | 5,756,862 | 5,344,296 | -7.2% | -7.2% to -7.1% |

## Layer memory

The renderer charged 20% fewer transient bytes for each RGBA layer store exercised on this adapter. The table shows actual layer-stencil backing requested per frame as reported by Metal’s `MTLTexture.allocatedSize` in a separately instrumented build. On the Firefox illustration the 1920 × 1080 screen stencil kept its 2,342,912-byte allocation. The card scene uses 12 sibling opacity groups that share one layer stencil. The nested scenes hold one stencil per layer.

| Workload | Before charged bytes | After charged bytes | Before stencil backing bytes/frame | After stencil backing bytes/frame |
| --- | --- | --- | --- | --- |
| Firefox empty state | 5,918,720 | 4,734,976 | 1,458,176 | 0 |
| UI cards | 3,829,760 | 3,063,808 | 950,272 | 0 |
| 1 group | 5,918,720 | 4,734,976 | 1,458,176 | 0 |
| 4 nested groups | 23,674,880 | 18,939,904 | 5,832,704 | 0 |
| 8 nested groups | 47,349,760 | 37,879,808 | 11,665,408 | 0 |
| 16 nested groups | 94,699,520 | 75,759,616 | 23,330,816 | 0 |

The process sampler recorded peak graphics memory in four separate alternating pairs of 24 frames. Driver caches and other resources contribute to these peaks. Amounts are MiB.

| Workload | Before | After | Paired median | Paired spread |
| --- | --- | --- | --- | --- |
| Firefox empty state | 476.9 | 471.6 | -0.5% | -3.1% to +3.3% |
| UI cards | 513.9 | 513.6 | -0.1% | -0.5% to +0.2% |
| Makeup icon | 440.6 | 440.6 | +0.0% | -0.0% to +0.0% |
| 16 nested groups | 703.0 | 640.3 | -9.2% | -17.4% to -2.3% |

## Browser comparisons

Chromium headless 155.0.8059.39 in software, Firefox 162.0b4 and system WebKit 27.3. The coverage reference uses Chromium GPU rasterization at 8× followed by an 8 × 8 box average. Each subject was tested at 460 × 260 with zooms 0.33×, 1×, 2×, 3×, and 4×, and at 1920 × 1080. Area and Firefox references cover a subset of the 114 frames. The 19 subjects include both copies of the WPT sliver reftest pair. Chromium rendered the test and reference identically at every sampled framing.

40 of 114 frames changed. Of 19 frames at 1×, eight changed. Across those 19, 13,560 → 12,289 pixels differed from Chromium by more than 20/255 in any channel. At 1080p, seven changed and 101,706 → 98,918 pixels exceeded the threshold. No sampled frame increased its count against Chromium. The 1080p cusp moved one pixel farther from Firefox by this threshold (650 → 651), one closer to WebKit (10 → 9) and held steady against Chromium (208). The portrait had unchanged passthrough counts in its 3× and 4× renders (4 and 6 respectively). Its 1× and 2× ear comparisons had all layers admitted.

| Case | Framing | Pixels >20/255 from Chromium, before → after |
|---|---|---:|
| Portrait hairpin | 460 × 260, 1× | 297 → 290 |
| Ring and bars | 460 × 260, 1× | 1,152 → 157 |
| Short convex sliver | 1920 × 1080 | 1,084 → 41 |
| Makeup icon | 460 × 260, 0.33× | 45 → 20 |

## Reproducing the comparison

The source revisions are `a245c9f6` and `675882d0`. Both used the same SVG harness from upstream and wgpu 30.0.2. The checked-in probes live under `tests/svg/issues/{422,423,433}`. The external corpus revision is `64203a472c2c2e8522edd5f92cbabb6b899d376c` on the rebeckerspecialties fork. Use the harness scripts to select the 19 cases in [subjects.txt](subjects.txt). [Harness and corpus instructions](https://github.com/femtovg/femtovg/tree/a245c9f6/tools/svg-harness/scripts)

The table uses a 1080-pixel box at (420, 0) on a 1920 × 1080 target for the cards, Firefox illustration and nested scenes. The makeup icon uses a 200-pixel box at (130, 30) on a 460 × 260 target. For example, run the following with each release binary for one card-scene timing sample. The process waits for GPU completion every frame.

```sh
svg-harness time --frames 201 --frame 1920x1080 --box 1080@420,0 workloads/cards.svg
```

The five-column sheets show the before and after builds, software Chromium, then each build against Chromium. Red marks a maximum channel error above 20/255. Orange marks 1–20/255. The per-frame CSV uses B for the base and A for the PR. Empty cells denote a reference that was not captured at that framing. [Curves](fill-hairpin.png) · [Compound fills](compound-fills.png) · [Acute corners](acute-corners.png) · [Per-frame comparisons](frames.csv)

The timing and memory JSON files retain the pair number, workload and build. The diagnostic patches can be applied locally to repeat the instruction and Metal allocation measurements. The stencil dumps list every allocation event over two frames, including the persistent screen stencil when used. The table above counts layer storage per frame. [Timings](frame-timing.jsonl) · [Render-thread instructions](render-thread.jsonl) · [Process memory](memory.jsonl) · [Metal before](stencil-before.json) · [Metal after](stencil-after.json) · [Diagnostic patches](diagnostics)

## Zoom gesture

The animated matrix uses the exact baseline and PR binaries shown above. Both render the same zoom sequence on a persistent canvas, from 0.25× to 4× and back. Chromium software references are captured independently at each scale. The 460 × 260 frames are shown as fixed pixel crops enlarged 2×. The labels count outliers in each crop. [GIF](zoom-matrix.gif) · [Lossless WebP](zoom-matrix.webp) · [Per-step counts](zoom-matrix.csv) · [Generator](diagnostics/zoom-matrix.py)

## Older Apple devices

The original PR path was compared on each device against the same code with a backed stencil. Each workload used 14 paired runs of 200 warm frames per arm. On A12, the card workload was within timing variation and the 16-layer workload saved 20.75 MiB of Metal stencil backing with a 5.9% slowdown. All 209 A12 corpus frames matched between the two storage modes. On A10X, the cards slowed by 24.9% and the 16-layer workload ran 5.0% faster. In the latter, stencil backing fell by 20.25 MiB. Three of 209 A10X frames changed by at most 1/255, on single-pass cases without offscreen stencils. The A10X disconnected during a separate cache trial.

The local viewport-cache experiment is independent of the PR. It preserved the 20.75 MiB saving on the XS and narrowed the nested slowdown to 1.48%. On A13 (SE2) and A14 (iPhone 12), the same cache experiment gave paired median changes of −8.97% and −1.61% on the nested case, and +1.39% and +1.81% on the card case. The A14 GPU counter capture saw zero partial renders with either storage mode. The remaining A12 CPU encoding cost is under investigation.
