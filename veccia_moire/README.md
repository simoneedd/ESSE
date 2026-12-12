# VECCIA — Moiré Removal Protocol (IMG_1351)

- `output/IMG_1351_demoire_master_16bit.tif`: master lossless 16 bit/canale (TIFF zlib, ICC originale) — qualità massima
- `output/IMG_1351_demoire_master.png`: master lossless 8 bit (PNG con profilo ICC originale)
- `output/IMG_1351_demoire.jpg`: JPEG qualità 100, 4:4:4 (senza sottocampionamento cromatico), ICC originale
- `output/IMG_1351_demoire_web_1080x1440.jpg`: versione per telefono/web/social, ridimensionata con filtro anti-aliasing (non genera moiré nei visualizzatori)
- `output/confronto_prima_dopo.jpg`: anteprima prima/dopo
- `originale/IMG_1351.jpeg`: file originale, non modificato
- `qc/`: report numerico, maschere, mappe di crominanza, ingrandimenti al 100/200/400%
- `tools/demoire.py`: pipeline deterministica (OpenCV/NumPy/SciPy, nessuna IA generativa)

Riproduzione: `python tools/demoire.py originale/IMG_1351.jpeg <cartella_output>`
