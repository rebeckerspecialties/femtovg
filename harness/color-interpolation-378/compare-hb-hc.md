## hb (03c66d05a064) -> hc (03c66d05a064)

| frames | identical | differing | failed | animated (left out) |
|---:|---:|---:|---:|---:|
| 448 | 440 | 8 | 0 | 0 |

### Differing frames against each reference

| reference | frames | toward | away | level | >= 1 pt toward | >= 1 pt away | median change (pts) | pixels nearer | pixels farther | mean distance before (/255) | mean distance after (/255) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Chromium | 8 | 8 | 0 | 0 | **8** | 0 | -51.833 | 1949362 | 0 | 65.1 | 0.5 |
| Firefox | 8 | 8 | 0 | 0 | **8** | 0 | -51.831 | 1949792 | 0 | 65.1 | 0.5 |
| macOS WebKit | 8 | 8 | 0 | 0 | **8** | 0 | -51.536 | 1946093 | 932 | 63.6 | 1.5 |

### Groups, against Chromium (% of pixels beyond 20/255, mean over frames)

| group | frames | differing | before (%) | after (%) | change (pts) |
|:---|---:|---:|---:|---:|---:|
| filters/feBlend | 16 | 0 | 14.186 | 14.186 | +0.000 |
| filters/feGaussianBlur | 24 | 0 | 0.000 | 0.000 | +0.000 |
| filters/feMorphology | 32 | 0 | 0.000 | 0.000 | +0.000 |
| filters/feOffset | 40 | 0 | 0.004 | 0.004 | +0.000 |
| issues/151 | 12 | 0 | 0.009 | 0.009 | +0.000 |
| issues/418 | 12 | 0 | 0.036 | 0.036 | +0.000 |
| issues/421 | 8 | 0 | 0.445 | 0.445 | +0.000 |
| issues/422 | 8 | 0 | 0.065 | 0.065 | +0.000 |
| issues/423 | 8 | 0 | 0.394 | 0.394 | +0.000 |
| issues/424 | 8 | 0 | 0.021 | 0.021 | +0.000 |
| issues/425 | 12 | 0 | 19.317 | 19.317 | +0.000 |
| issues/426 | 4 | 0 | 0.251 | 0.251 | +0.000 |
| issues/427 | 8 | 0 | 0.557 | 0.557 | +0.000 |
| issues/428 | 20 | 0 | 0.411 | 0.411 | +0.000 |
| issues/429 | 20 | 0 | 0.210 | 0.210 | +0.000 |
| issues/430 | 8 | 0 | 0.101 | 0.101 | +0.000 |
| issues/431 | 16 | 0 | 0.031 | 0.031 | +0.000 |
| issues/432 | 16 | 0 | 0.091 | 0.091 | +0.000 |
| issues/433 | 16 | 0 | 0.132 | 0.132 | +0.000 |
| masking/clip-path | 44 | 0 | 0.091 | 0.091 | +0.000 |
| masking/mask | 20 | 0 | 0.001 | 0.001 | +0.000 |
| painting/color-interpolation | 16 | 8 | 28.100 | 0.000 | **-28.100** |
| painting/fill | 20 | 0 | 1.305 | 1.305 | +0.000 |
| painting/mix-blend-mode | 44 | 0 | 0.033 | 0.033 | +0.000 |
| painting/paint-order | 8 | 0 | 0.000 | 0.000 | +0.000 |
| painting/visibility | 8 | 0 | 0.000 | 0.000 | +0.000 |

### Frames that moved most

| frame | reference | before (%) | after (%) | change (pts) | direction |
|:---|:---|---:|---:|---:|:---|
| painting__color-interpolation__gradient-colorspace-linearrgb-blend@z4 | Chromium | 100.000 | 0.000 | **-100.000** | toward |
| painting__color-interpolation__gradient-colorspace-linearrgb-blend-ref@z4 | Chromium | 100.000 | 0.000 | **-100.000** | toward |
| painting__color-interpolation__gradient-colorspace-linearrgb-blend@z4 | Firefox | 100.000 | 0.000 | **-100.000** | toward |
| painting__color-interpolation__gradient-colorspace-linearrgb-blend-ref@z4 | Firefox | 100.000 | 0.000 | **-100.000** | toward |
| painting__color-interpolation__gradient-colorspace-linearrgb-blend@z4 | macOS WebKit | 100.000 | 0.000 | **-100.000** | toward |
| painting__color-interpolation__gradient-colorspace-linearrgb-blend-ref@z4 | macOS WebKit | 100.000 | 0.000 | **-100.000** | toward |
| painting__color-interpolation__gradient-colorspace-linearrgb-blend@z2 | Chromium | 68.263 | 0.000 | **-68.263** | toward |
| painting__color-interpolation__gradient-colorspace-linearrgb-blend@z2 | Firefox | 68.263 | 0.000 | **-68.263** | toward |
| painting__color-interpolation__gradient-colorspace-linearrgb-blend-ref@z2 | Firefox | 68.263 | 0.000 | **-68.263** | toward |
| painting__color-interpolation__gradient-colorspace-linearrgb-blend-ref@z2 | Chromium | 68.263 | 0.000 | **-68.263** | toward |

### Harness statistics over 448 frames

| statistic | hb (03c66d05a064) | hc (03c66d05a064) | change (%) |
|:---|---:|---:|---:|
| layers (sum) | 196 | 196 | +0.0 |
| layers_passed_through (sum) | 1 | 1 | +0.0 |
| text_outlines (sum) | 32 | 32 | +0.0 |
| fills (sum) | 5052 | 5052 | +0.0 |
| strokes (sum) | 288 | 288 | +0.0 |
| render_passes (sum) | 1368 | 1368 | +0.0 |
| command_buffers (sum) | 448 | 448 | +0.0 |
| baseline_footprint (MiB, median frame) | 124.1 | 170.2 | **+37.1** |
| baseline_graphics (MiB, median frame) | 92.1 | 140.0 | **+52.1** |
| peak_footprint (MiB, median frame) | 469.9 | 476.3 | +1.4 |
| peak_graphics (MiB, median frame) | 441.8 | 451.7 | +2.2 |
| lifetime_peak_footprint (MiB, median frame) | 470.0 | 476.3 | +1.3 |
