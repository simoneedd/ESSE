# VECCIA mat colour: IWC Pilot Chronograph

Heritage Taupe, #A68464 (RGB 166, 132, 100). The colour change is done in CIELAB. Only a* and b* are replaced; L* (luminance) stays the original. Each pixel keeps its own relative chroma, so grain, shadows and shading are preserved. No generative models were used.

## Files
- `VECCIA_IWC_MASTER.png`: 1552×2048, original resolution
- `VECCIA_IWC_STORY.png` / `.jpeg`: 1080×1920 (JPEG quality 100, 4:4:4). This is a crop of the mat at the sides only (x 194–1346), then a proportional scale-down (×0.9375). The watch is not cropped or distorted, and no mat extension was needed.
- `VECCIA_DIFFERENCE_MAP.png`: orange = changed pixels, cyan = edge of the watch's protected area
- `VECCIA_CHECK_400.png`: original vs result at 400% (40 under the 8, IWC/SCHAFFHAUSEN, VEN 19, SWISS MADE, AUTOMATIC)
- `QC_report.json`

## Watch protection
Geometric mask: dial ellipse plus a hand-drawn polygon for the crown and stem. It is combined with a segmentation that tells the mat (bluish green) apart from the movement's green reflections (olive). The protected area is 585,679 px.

## Check (run on the master PNG, before any scaling or JPEG)
| Check | Result |
|---|---|
| Changed pixels in the watch's protected area | **0** |
| SHA-256 of the protected area, original = master | identical |
| "40" under the 8, logo, date, SWISS MADE, AUTOMATIC at 400% | identical |
| Max L* deviation on the mat (rounding only) | 0.74 |

Transition band: there is a band ≤4 px around the dial and ≤7 px around the crown where mat and watch pixels are mixed. In that band, 4,871 px were recoloured, and only where the colour is mat green (0 recoloured pixels have a non-green hue). This removes the green halo.

## Notes
- Green reflections on metal stay original, as required: the crown tube and the side of the movement still show reflections of the old green mat.
- The "40" under the 8 is copied pixel for pixel from the source photo. It was not corrected or redrawn.

## v2: green reflections removed (at the user's request)
The green reflections of the old mat on the metal parts are now Heritage Taupe. This covers the crown, the crown tube, the side of the movement and the lower edge of the hour hand.
- Same CIELAB technique as the mat: L* (luminance) stays the original; only the tint changes.
- 24,389 pixels of the watch changed. All of them had a green tint in the original (0 non-green pixels touched). Max L* deviation is 1.18 (rounding).
- **The dial face is locked to the original**: 477,991 px, 0 changed, SHA-256 identical. That covers numbers, minute track, counters, logo, SCHAFFHAUSEN, AUTOMATIC, SWISS MADE, the date and the "40" under the 8.
- The 772 residual pixels with a* < -5 are on the dial face (black with a slight green cast in the original). They were left untouched on purpose.

## v3: Story version with VECCIA text
`VECCIA_IWC_STORY_TEXT.png` / `.jpeg` (1080×1920, JPEG quality 100, 4:4:4). These are a copy of the clean Story with the text added in EB Garamond (free font, OFL licence), colour cream #F4EDE1, with a soft shadow. The text sits only on the mat, above and below the watch: in the watch band (y 575–1400), 0 pixels changed compared with the clean Story. The text-free versions stay available.

## v4: mat colour taken from the user's reference
The colour was measured on the reference photo, in mat areas away from the watch and the text: Lab ≈ (50, 10.2, 25.2), about RGB 150/112/77. It is warmer and darker than #A68464.
- Mat: a*/b* set to the reference colour. L* was shifted to the reference's mean brightness (50.5) and contrast kept at 80% of the original, so grain and shadows are preserved.
- Metal reflections: recoloured with the same tint, with luminance unchanged.
- Dial face locked: 0 pixels changed, SHA-256 identical. Story with text: 0 pixels changed in the watch band.
