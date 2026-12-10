# VECCIA: Omega Seamaster Diver 300 "First Light", Instagram Story

- `VECCIA_OMEGA_FIRST_LIGHT.jpeg`: 1080×1920, quality 100, 4:4:4
- `VECCIA_OMEGA_FIRST_LIGHT.png`: 1080×1920, lossless
- `QC_report.json`: numeric check; `VECCIA_OMEGA_CHECK_QUADRANTE.jpg`: dial, original vs Story

The photo has no filters, colour correction or regeneration. The 1500×2000 source (3:4) was cropped at the sides only (x 215–1340, background and arm), then scaled proportionally ×0.96. No extension was needed: the watch and the whole strap fall inside the frame.

Text in EB Garamond (OFL), ivory #F5EFE6, with a soft shadow for readability, placed on the vegetation only.

## Check (at native resolution, before scaling to 9:16)
| Check | Result |
|---|---|
| Crop identical to the source photo | yes |
| Changed pixels in the watch's protected area (case, bezel, crown, pushers, whole strap: 541,571 px) | **0** |
| SHA-256 of the protected area, source = final | identical |
| Changed pixels outside the text and its shadow | 0 |
| Minimum distance between text and watch | 59 px |
| After scaling: watch area identical to the plainly scaled photo | yes |

## v2: black text, maximum quality
- Black text (#000) rendered with 4× supersampling, then reduced: sharp edges, no blurriness. It is drawn directly onto the final size, with no second resize of the text.
- Soft ivory halo (#F5EFE6) behind the letters, part of the text layer, for readability on the darker areas (sleeve, shadows between the branches). The previous dark shadow was removed.
- Extra file `VECCIA_OMEGA_FIRST_LIGHT_HQ_1125x2000` (PNG + JPEG): the photo's pixels are only cropped, never resampled.
- Check: 0 changed pixels in the watch's protected area (SHA-256 identical to the source); 0 changed pixels outside the text and its halo; minimum text–watch distance 46 px.

## v3: bold text, colours chosen by measured contrast
WCAG contrast of each colour against the real background behind the text:
- Top (bright vegetation): black 7.2 · white 2.9 · ivory 2.5
- Bottom (dark green, shadows, sleeve): white 4.4–4.8 · ivory 3.8–4.2 · black 4.4–4.8 on average, but 1.5 in the shadows

Files:
- `VECCIA_OMEGA_FIRST_LIGHT` (recommended): bold EB Garamond (700/600). VECCIA in black with an ivory halo; bottom text in ivory #F5EFE6 with a soft dark shadow.
- `VECCIA_OMEGA_FIRST_LIGHT_ALT_AVORIO`: same, all in ivory.
- Both also as `_HQ_1125x2000`.

Check, for both: 0 changed pixels on the watch (SHA-256 identical); 0 outside the text and its halo/shadow.
