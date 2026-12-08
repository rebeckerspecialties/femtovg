## u49 (471139a470ee) -> u51 (471139a470ee+dirty)

| frames | identical | differing | failed | animated (left out) |
|---:|---:|---:|---:|---:|
| 592 | 573 | 19 | 0 | 0 |

### Differing frames against each reference

| reference | frames | toward | away | level | >= 1 pt toward | >= 1 pt away | median change (pts) | pixels nearer | pixels farther | mean distance before (/255) | mean distance after (/255) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Chromium | 19 | 12 | 3 | 4 | **1** | **1** | -0.089 | 145838 | 71741 | 10.7 | 6.8 |
| Firefox | 19 | 12 | 3 | 4 | **1** | **1** | -0.089 | 142609 | 72828 | 9.4 | 5.7 |
| macOS WebKit | 19 | 11 | 5 | 3 | **1** | **1** | -0.052 | 151992 | 66385 | 9.3 | 6.1 |

### Groups, against Chromium (% of pixels beyond 20/255, mean over frames)

| group | frames | differing | before (%) | after (%) | change (pts) |
|:---|---:|---:|---:|---:|---:|
| external/buseybench | 32 | 0 | 0.595 | 0.595 | +0.000 |
| external/firefox | 24 | 0 | 0.192 | 0.192 | +0.000 |
| external/google | 16 | 0 | 0.116 | 0.116 | +0.000 |
| external/issues | 24 | 0 | 2.795 | 2.795 | +0.000 |
| external/logos | 24 | 0 | 0.706 | 0.706 | +0.000 |
| external/reddit | 20 | 0 | 0.240 | 0.240 | +0.000 |
| external/solidjs | 4 | 0 | 0.020 | 0.020 | +0.000 |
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
| issues/428 | 20 | 19 | 0.515 | 0.411 | -0.104 |
| issues/429 | 20 | 0 | 0.210 | 0.210 | +0.000 |
| issues/430 | 8 | 0 | 0.101 | 0.101 | +0.000 |
| issues/431 | 16 | 0 | 0.031 | 0.031 | +0.000 |
| issues/432 | 16 | 0 | 0.091 | 0.091 | +0.000 |
| issues/433 | 16 | 0 | 0.132 | 0.132 | +0.000 |
| masking/clip-path | 44 | 0 | 0.091 | 0.091 | +0.000 |
| masking/mask | 20 | 0 | 0.001 | 0.001 | +0.000 |
| painting/color-interpolation | 16 | 0 | 28.100 | 28.100 | +0.000 |
| painting/fill | 20 | 0 | 1.305 | 1.305 | +0.000 |
| painting/mix-blend-mode | 44 | 0 | 0.033 | 0.033 | +0.000 |
| painting/paint-order | 8 | 0 | 0.000 | 0.000 | +0.000 |
| painting/visibility | 8 | 0 | 0.000 | 0.000 | +0.000 |

### Frames that moved most

| frame | reference | before (%) | after (%) | change (pts) | direction |
|:---|:---|---:|---:|---:|:---|
| issues__428__emoji-under-scale-and-rotate@z4 | macOS WebKit | 0.927 | 3.687 | **+2.759** | away |
| issues__428__emoji-under-scale-and-rotate@z4 | Chromium | 1.470 | 3.005 | **+1.535** | away |
| issues__428__emoji-under-scale-and-rotate@z4 | Firefox | 1.470 | 3.005 | **+1.535** | away |
| issues__428__crab50@z4 | Chromium | 1.465 | 0.319 | **-1.146** | toward |
| issues__428__crab50@z4 | Firefox | 1.465 | 0.319 | **-1.146** | toward |
| issues__428__crab50@z4 | macOS WebKit | 1.465 | 0.328 | **-1.137** | toward |
| issues__428__resvg-compound-emojis-rainbow-flag@z4 | Chromium | 0.762 | 0.001 | -0.761 | toward |
| issues__428__resvg-compound-emojis-rainbow-flag@z4 | Firefox | 0.762 | 0.001 | -0.761 | toward |
| issues__428__resvg-compound-emojis-rainbow-flag@z4 | macOS WebKit | 0.762 | 0.001 | -0.761 | toward |
| issues__428__crab50@z2 | macOS WebKit | 0.610 | 1.135 | +0.526 | away |

### Harness statistics over 592 frames

| statistic | u49 (471139a470ee) | u51 (471139a470ee+dirty) | change (%) |
|:---|---:|---:|---:|
| layers (sum) | 3396 | 3396 | +0.0 |
| layers_passed_through (sum) | 60 | 60 | +0.0 |
| text_outlines (sum) | 292 | 292 | +0.0 |
| fills (sum) | 280640 | 280640 | +0.0 |
| strokes (sum) | 8452 | 8452 | +0.0 |
| render_passes (sum) | 12212 | 12212 | +0.0 |
| command_buffers (sum) | 592 | 592 | +0.0 |
| baseline_footprint (MiB, median frame) | 123.8 | 135.2 | +9.2 |
| baseline_graphics (MiB, median frame) | 102.9 | 108.4 | +5.3 |
| peak_footprint (MiB, median frame) | 478.0 | 477.5 | -0.1 |
| peak_graphics (MiB, median frame) | 456.0 | 453.1 | -0.7 |
| lifetime_peak_footprint (MiB, median frame) | 478.0 | 477.9 | -0.0 |
