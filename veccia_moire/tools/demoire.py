"""VECCIA - Moire removal protocol.
Deterministic signal processing only (no generative AI).
Chroma (LAB a/b) band-stop inside a selective fabric mask; luminance untouched.
Usage: python demoire.py input.jpg outdir [sigma_big=140] [sigma_fine=1.2] [prot_dil=14] [hyst_t=3.0]
"""
import sys, os, io, json
import numpy as np, cv2
from PIL import Image, ImageOps
from scipy import ndimage as ndi

src, out = sys.argv[1], sys.argv[2]
SIG_BIG = float(sys.argv[3]) if len(sys.argv) > 3 else 140.0   # chroma low-pass (moire periods 25-250 px)
SIG_FINE = float(sys.argv[4]) if len(sys.argv) > 4 else 1.2   # keep chroma grain finer than ~7 px (weave = 3.5 px)
PROT_DIL = int(sys.argv[5]) if len(sys.argv) > 5 else 14     # safety margin around jewels (px)
HYST_T = float(sys.argv[6]) if len(sys.argv) > 6 else 3.0    # jewel-body structure threshold
os.makedirs(out, exist_ok=True)

pil = Image.open(src)
icc = pil.info.get('icc_profile')
exif = pil.getexif()
up = ImageOps.exif_transpose(pil).convert('RGB')           # upright pixels, no resampling
orig8 = np.asarray(up).copy()
H, W = orig8.shape[:2]
rgb = orig8.astype(np.float32) / 255.0
lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
L, A, B = cv2.split(lab)

# ---------------- 1. fabric (grey display surfaces) mask ----------------
Ls, As, Bs = (cv2.GaussianBlur(c, (0, 0), 12) for c in (L, A, B))
roi = np.zeros((H, W), bool)
roi[1146:2270, :] = True                                         # tray, cubes, pillows, bows (below table line, above tray front edge)
roi[:1146, :1135] = True                                         # bust
roi[690:1146, 1380:1570] = True                                  # tall earring stand
hp = L - cv2.GaussianBlur(L, (0, 0), 2)
tex = np.sqrt(cv2.GaussianBlur(hp * hp, (0, 0), 8))             # woven-fabric texture energy (table/glass are smooth)
Lb = cv2.GaussianBlur(L, (0, 0), 2.5)                            # suppress 3.5 px weave
mu = cv2.GaussianBlur(Lb, (0, 0), 4)
lstd = np.sqrt(np.maximum(cv2.GaussianBlur(Lb * Lb, (0, 0), 4) - mu * mu, 0))   # mid-scale structure: jewels, edges, silhouettes
fab_raw = roi & (tex > 2.5) & (As > -6) & (As < 3.5) & (Bs > -2) & (Bs < 10.5) & (Ls > 22) & (Ls < 86)
core = ndi.binary_opening(fab_raw & (lstd < 3.5), iterations=2)  # silhouettes/edges cut fabric from background
lbl, n = ndi.label(core)
sizes = ndi.sum(core, lbl, range(1, n + 1))
keep = np.zeros(n + 1, bool); keep[1:] = sizes > 20000          # only large display surfaces
keep[np.unique(lbl[:100, :])] = False                            # touching top of frame = background (tree / reflections)
keep[0] = False
fab = ndi.binary_closing(keep[lbl], iterations=8)
fab = ndi.binary_fill_holes(fab)                                 # enclosed moire/jewel holes (jewels -> protect mask)
fab = fab | (ndi.binary_dilation(fab, iterations=4) & fab_raw)  # reach fabric right up to edges                                 # jewels inside fabric -> handled by protect mask

# ---------------- 2. protection mask (jewels, stones, metal, labels, text) ----------------
Lb = cv2.GaussianBlur(L, (0, 0), 2.5)                            # suppress 3.5 px weave
Lmed = ndi.median_filter(Lb, size=41)
contrast = np.abs(Lb - Lmed)
dog = np.abs(Lb - cv2.GaussianBlur(L, (0, 0), 8))               # sparkle band (diamond facets), not smooth folds
bright = Lb > Lmed
sparkle = ((contrast > 9) & (dog > 7) & bright) | (dog > 12) | (L > 93)
# coloured stones (emerald): strongly saturated after 3px averaging; moire peaks stay above a* = -12
stone = cv2.GaussianBlur(A, (0, 0), 3) < -13.5
stone = ndi.binary_dilation(stone, iterations=18)
prot = sparkle | stone
prot = ndi.binary_opening(prot, iterations=1)
prot = ndi.binary_dilation(prot, iterations=PROT_DIL)
prot = ndi.binary_closing(prot, iterations=6)                  # merge stones+settings into one jewel body
prot = ndi.binary_fill_holes(prot)                              # no unprotected islands inside jewels
# tiny coloured dispersion flecks projected by the stones on the fabric (white flecks are safe: L is never touched)
Ab = cv2.GaussianBlur(A, (0, 0), 1.0); Bb = cv2.GaussianBlur(B, (0, 0), 1.0)
cflash = np.hypot(Ab - cv2.GaussianBlur(A, (0, 0), 6), Bb - cv2.GaussianBlur(B, (0, 0), 6))
fleck = cflash > 11
lf, nf = ndi.label(fleck)
small = np.zeros(nf + 1, bool); small[1:] = ndi.sum(fleck, lf, range(1, nf + 1)) < 200; small[0] = False
fleck_core = ndi.binary_dilation(small[lf], iterations=1)      # handled with a tight soft hole in alpha (below)
# jewel bodies: any mid-scale structure (stones with weak sparkle, settings, clasps) within 40 px of a sparkle
near = ndi.binary_dilation(sparkle, iterations=40)
prot |= ndi.binary_dilation((lstd > HYST_T) & near, iterations=6)
for (x0, y0, x1, y1) in [(540, 1410, 780, 1475),               # CRIVELLI logo on bust
                         (820, 2215, 1240, 2275)]:             # lettering on tray front edge
    prot[y0:y1, x0:x1] = True

# ---------------- 3. chroma band-stop inside mask ----------------
work = fab & ~prot
w = work.astype(np.float32)
def nconv(x, s):
    num = cv2.GaussianBlur(x * w, (0, 0), s); den = cv2.GaussianBlur(w, (0, 0), s)
    return num / np.maximum(den, 1e-4)
A_low, B_low = nconv(A, SIG_BIG), nconv(B, SIG_BIG)
A_fin = A - nconv(A, SIG_FINE); B_fin = B - nconv(B, SIG_FINE)  # residual fine chroma grain of the weave
A_new, B_new = A_low + A_fin, B_low + B_fin

# ---------------- 4. feathered blend ----------------
er = ndi.binary_erosion(work, iterations=3)
alpha = cv2.GaussianBlur(er.astype(np.float32), (0, 0), 2.5)
alpha *= 1.0 - np.clip(cv2.GaussianBlur(fleck_core.astype(np.float32), (0, 0), 1.0) * 2, 0, 1)
alpha[prot | ~fab | fleck_core] = 0.0
alpha[alpha < 1e-3] = 0.0

lab_new = cv2.merge([L, A_new, B_new])
corr = np.clip(cv2.cvtColor(lab_new, cv2.COLOR_LAB2RGB), 0, 1)
res = rgb + alpha[..., None] * (corr - rgb)
res8 = np.clip(np.round(res * 255), 0, 255).astype(np.uint8)
res8[alpha == 0] = orig8[alpha == 0]                             # untouched pixels bit-identical

# ---------------- export ----------------
exif[0x0112] = 1                                                 # pixels are now upright
exb = exif.tobytes()
o = Image.fromarray(res8)
o.save(f'{out}/IMG_1351_demoire_master.png', icc_profile=icc, exif=exb, optimize=True)
o.save(f'{out}/IMG_1351_demoire.jpg', quality=100, subsampling=0, icc_profile=icc, exif=exb)
# 16-bit lossless master: corrected chroma without 8-bit rounding; untouched pixels = original * 257 (exact)
import tifffile
res16 = np.clip(np.round(res * 65535), 0, 65535).astype(np.uint16)
res16[alpha == 0] = orig8[alpha == 0].astype(np.uint16) * 257
tifffile.imwrite(f'{out}/IMG_1351_demoire_master_16bit.tif', res16, photometric='rgb', compression='zlib',
                 iccprofile=icc, resolution=(72, 72))
Image.fromarray(orig8).save(f'{out}/_orig_upright.png', icc_profile=icc)
np.save(f'{out}/_alpha.npy', alpha)
cv2.imwrite(f'{out}/mask_intervento.png', (alpha * 255).astype(np.uint8))
mv = orig8.copy()
mv[fab & ~prot] = (0.5 * mv[fab & ~prot] + [0, 60, 0]).astype(np.uint8)
mv[prot & fab] = (0.5 * mv[prot & fab] + [127, 0, 0]).astype(np.uint8)
Image.fromarray(mv).save(f'{out}/mask_overlay.png')
json.dump(dict(sigma_big=SIG_BIG, sigma_fine=SIG_FINE, size=[W, H],
               fabric_px=int(fab.sum()), protected_in_fabric_px=int((prot & fab).sum()),
               changed_px=int((alpha > 0).sum())), open(f'{out}/params.json', 'w'), indent=1)
print(open(f'{out}/params.json').read())
