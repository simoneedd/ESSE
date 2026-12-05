#!/usr/bin/env python3
"""COLD INDUSTRIAL LUXURY: analisi, shot matching e LUT per clip.

Strumento locale (ffmpeg/ffprobe + OpenCV + NumPy). Non modifica mai i file sorgente
e non carica nulla in rete.

Uso:
  grade.py analyze  --clips clips.csv --out WORK      # metadati, fotogrammi, metriche, contact sheet
  grade.py match    --out WORK [--ref N]              # correzione individuale di ogni clip
  grade.py luts     --out WORK                        # LUT .cube per clip (correzione + look)
  grade.py preview  --out WORK                        # prima/dopo, contact sheet finale, QC

clips.csv: una riga per clip della timeline, nell'ordine del montaggio:
  index,file,in_s,out_s
  (in_s/out_s = porzione effettivamente usata nel montaggio, in secondi della sorgente)
Se al posto di un CSV si passa una cartella, usa tutti i video della cartella interi.
"""
import argparse, csv, json, math, os, subprocess, sys
from pathlib import Path
import numpy as np
import cv2

VIDEO_EXT = {'.mp4', '.mov', '.m4v', '.mkv', '.avi', '.mxf', '.mts'}
FRAME_W = 960            # larghezza dei fotogrammi di analisi (sufficiente per le statistiche)

# ---------------------------------------------------------------- colore
def srgb2lin(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)

def lin2srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)

def rgb2lab(rgb):  # rgb sRGB float 0..1, shape (...,3)
    return cv2.cvtColor(rgb.reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_RGB2LAB).reshape(rgb.shape)

def lab2rgb(lab):
    return cv2.cvtColor(lab.reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_LAB2RGB).reshape(lab.shape)

# ---------------------------------------------------------------- I/O
def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout

def probe(path):
    j = json.loads(run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_streams',
                        '-show_format', str(path)]))
    v = next(s for s in j['streams'] if s['codec_type'] == 'video')
    num, den = (v.get('avg_frame_rate') or '0/1').split('/')
    return {
        'width': v.get('width'), 'height': v.get('height'), 'codec': v.get('codec_name'),
        'profile': v.get('profile'), 'pix_fmt': v.get('pix_fmt'),
        'bit_depth': 10 if '10' in (v.get('pix_fmt') or '') else 8,
        'color_space': v.get('color_space'), 'color_transfer': v.get('color_transfer'),
        'color_primaries': v.get('color_primaries'),
        'fps': round(float(num) / float(den), 3) if float(den) else None,
        'bitrate_mbps': round(int(v.get('bit_rate') or j['format'].get('bit_rate') or 0) / 1e6, 2),
        'duration_s': float(j['format'].get('duration') or 0),
        'hdr': (v.get('color_transfer') in ('smpte2084', 'arib-std-b67')),
    }

def grab(path, t, out_png):
    # tonemap non applicato: per sorgenti HDR va segnalato nel report, non mascherato
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', str(path), '-frames:v', '1',
                    '-vf', f'scale={FRAME_W}:-2:flags=lanczos', str(out_png)], check=True)
    img = cv2.imread(str(out_png))
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float32) / 255

def load_clips(src):
    src = Path(src)
    if src.is_dir():
        files = sorted(p for p in src.iterdir() if p.suffix.lower() in VIDEO_EXT)
        return [{'index': i + 1, 'file': str(p), 'in_s': 0.0, 'out_s': None} for i, p in enumerate(files)]
    rows = []
    with open(src, newline='') as f:
        for r in csv.DictReader(f):
            rows.append({'index': int(r['index']), 'file': r['file'], 'in_s': float(r['in_s'] or 0),
                         'out_s': float(r['out_s']) if r.get('out_s') else None})
    return rows

# ---------------------------------------------------------------- metriche
def metrics(rgb):
    lab = rgb2lab(rgb)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    chroma = np.hypot(a, b)
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    lin = srgb2lin(rgb)
    # pixel neutri stimati in modo iterativo: si parte dai meno saturi rispetto alla scena
    # (funziona anche con dominanti forti), si corregge e si ripete. Ottone e oro restano fuori
    # perché sono i più saturi della scena.
    cand = (L > 25) & (L < 95) & (lum < 0.97)
    if cand.sum() < 1000:
        cand = (L > 10) & (lum < 0.99)
    g = np.ones(3, np.float32)
    for _ in range(3):
        cl = rgb2lab(lin2srgb(np.clip(lin[cand] * g, 0, 1)).reshape(-1, 1, 3)).reshape(-1, 3)
        cc = np.hypot(cl[:, 1], cl[:, 2])
        sel = cc <= np.percentile(cc, 25)
        m = lin[cand][sel].mean(0)
        g = (m[1] / np.maximum(m, 1e-4)).astype(np.float32)
    neutral = np.zeros_like(cand); idx = np.flatnonzero(cand); neutral.flat[idx[sel]] = True
    nm = lin[neutral].mean(0)
    gray = cv2.cvtColor((rgb * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    lapv = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    # rumore: deviazione robusta del residuo ad alta frequenza nelle zone piatte
    hp = gray.astype(np.float32) - cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 1.2)
    flat = cv2.GaussianBlur(np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 1)), (0, 0), 4) < 6
    noise = float(1.4826 * np.median(np.abs(hp[flat]))) if flat.sum() > 1000 else float('nan')
    # artefatti a blocchi 8x8: rapporto tra salti sui bordi di blocco e salti interni
    d = np.abs(np.diff(gray.astype(np.float32), axis=1))
    blk = float(d[:, 7::8].mean() / (d.mean() + 1e-6))
    # tonalità pelle (mani): range Lab tipico dell'incarnato
    hue = np.degrees(np.arctan2(b, a)) % 360
    skin = (hue > 25) & (hue < 70) & (chroma > 12) & (chroma < 45) & (L > 30) & (L < 85)
    return {
        'L_median': float(np.median(L)), 'L_p02': float(np.percentile(L, 2)),
        'L_p98': float(np.percentile(L, 98)),
        'clip_hi_pct': float((lum > 0.985).mean() * 100), 'clip_lo_pct': float((lum < 0.015).mean() * 100),
        'chroma_mean': float(chroma.mean()),
        'a_neutral': float(a[neutral].mean()) if neutral.sum() else 0.0,
        'b_neutral': float(b[neutral].mean()) if neutral.sum() else 0.0,  # >0 = dominante gialla
        'neutral_pct': float(neutral.mean() * 100),
        'neutral_chroma_after': float(np.median(cc[sel])),
        'neutral_lin_rgb': nm.tolist(),
        'sharpness_lapvar': lapv, 'noise_sigma': noise, 'blockiness': blk,
        'skin_pct': float(skin.mean() * 100),
        'skin_hue': float(hue[skin].mean()) if skin.sum() > 200 else None,
    }

# ---------------------------------------------------------------- comandi
def cmd_analyze(a):
    out = Path(a.out); (out / 'frames').mkdir(parents=True, exist_ok=True)
    clips = load_clips(a.clips)
    state_p = out / 'analysis.json'
    state = json.loads(state_p.read_text()) if state_p.exists() else {}   # ripresa dopo interruzione
    for c in clips:
        key = str(c['index'])
        if key in state:
            continue
        meta = probe(c['file'])
        t0 = c['in_s']; t1 = c['out_s'] if c['out_s'] is not None else meta['duration_s']
        t1 = max(t0 + 0.05, t1 - 0.05)
        ts = list(np.linspace(t0 + 0.04, t1, 3))
        frames = []
        for k, t in enumerate(ts):
            p = out / 'frames' / f'c{c["index"]:03d}_{k}.png'
            frames.append((float(t), str(p), metrics(grab(c['file'], t, p))))
        # se la luce cambia dentro la clip, campiona più fitto
        Ls = [f[2]['L_median'] for f in frames]; bs = [f[2]['b_neutral'] for f in frames]
        dynamic = (max(Ls) - min(Ls) > 6) or (max(bs) - min(bs) > 4)
        if dynamic:
            for k, t in enumerate(np.linspace(t0 + 0.04, t1, 7)[1:-1:2], start=3):
                p = out / 'frames' / f'c{c["index"]:03d}_{k}.png'
                frames.append((float(t), str(p), metrics(grab(c['file'], t, p))))
            frames.sort(key=lambda f: f[0])
        state[key] = {'clip': c, 'meta': meta, 'dynamic_light': dynamic,
                      'frames': [{'t': t, 'png': p, 'm': m} for t, p, m in frames]}
        state_p.write_text(json.dumps(state, indent=1))
        print(f'clip {c["index"]:3d}  {meta["width"]}x{meta["height"]} {meta["codec"]} '
              f'{meta["fps"]}fps  L={np.mean(Ls):.0f}  b={np.mean(bs):+.1f}  {"DINAMICA" if dynamic else ""}')
    contact_sheet(state, out / 'contact_originale.jpg', lut_dir=None)
    print('ok:', state_p)

def agg(frames, k):
    v = [f['m'][k] for f in frames if f['m'][k] is not None and not (isinstance(f['m'][k], float) and math.isnan(f['m'][k]))]
    return float(np.median(v)) if v else None

def quality_score(s):
    f = s['frames']
    L = agg(f, 'L_median'); hi = agg(f, 'clip_hi_pct'); lo = agg(f, 'clip_lo_pct')
    sharp = math.log10(1 + agg(f, 'sharpness_lapvar')); noise = agg(f, 'noise_sigma') or 2
    cast = math.hypot(agg(f, 'a_neutral'), agg(f, 'b_neutral'))
    return sharp * 2 - abs(L - 50) / 15 - hi / 2 - lo / 3 - noise / 2 - cast / 6 - (2 if s['dynamic_light'] else 0)

def cmd_match(a):
    out = Path(a.out); state = json.loads((out / 'analysis.json').read_text())
    keys = sorted(state, key=int)
    ref = str(a.ref) if a.ref else max(keys, key=lambda k: quality_score(state[k]))
    R = state[ref]['frames']
    ref_L = agg(R, 'L_median'); ref_spread = agg(R, 'L_p98') - agg(R, 'L_p02'); ref_chroma = agg(R, 'chroma_mean')
    params = {'reference_clip': int(ref), 'clips': {}}
    for k in keys:
        F = state[k]['frames']
        nl = np.median(np.array([f['m']['neutral_lin_rgb'] for f in F]), 0)
        npct = agg(F, 'neutral_pct')
        # bilanciamento del bianco: porta i neutri a grigio (G invariato). Forza ridotta se dopo la
        # correzione il set "neutro" resta saturo (probabile materiale colorato, non una superficie grigia).
        resid = agg(F, 'neutral_chroma_after')
        strength = float(np.clip(1.2 - resid / 10, 0.35, 1.0))
        gains = (nl[1] / np.maximum(nl, 1e-4)) ** strength
        cap = 1.45 + 0.4 * float(np.clip((6 - resid) / 4, 0, 1))   # fino a 1.85 se il neutro è affidabile
        gains = np.clip(gains / gains[1], 1 / cap, cap)
        # esposizione: avvicina la luminanza mediana al riferimento, ma con un limite (scene con
        # contenuti diversi non devono diventare uguali) e con un tetto sulle alte luci (P98 <= L 94)
        L = agg(F, 'L_median'); target_L = L + float(np.clip(0.6 * (ref_L - L), -8, 8))
        Y = lambda l: ((l + 16) / 116) ** 3
        expo = Y(target_L) / max(Y(L), 1e-4)
        expo = min(expo, Y(94) / max(Y(agg(F, 'L_p98')), 1e-4)) if expo > 1 else expo
        expo = float(np.clip(expo, 0.6, 1.6))
        spread = agg(F, 'L_p98') - agg(F, 'L_p02')
        contrast = float(np.clip(1 + 0.5 * (ref_spread / max(spread, 1) - 1), 0.85, 1.25))
        chroma = agg(F, 'chroma_mean')
        # saturazione: solo un ritocco, perché scene con contenuti diversi hanno croma diversa per natura
        sat = float(np.clip(1 + 0.25 * (ref_chroma / max(chroma, 1) - 1), 0.93, 1.08))
        hi = agg(F, 'clip_hi_pct')
        params['clips'][k] = {
            'file': state[k]['clip']['file'], 'wb_gains_lin': gains.tolist(), 'exposure_gain': expo,
            'contrast': contrast, 'saturation': sat, 'pivot_L': float(target_L),
            'highlight_protect': bool(hi > 0.5), 'dynamic_light': state[k]['dynamic_light'],
            'source_cast_ab': [agg(F, 'a_neutral'), agg(F, 'b_neutral')],
        }
    (out / 'match.json').write_text(json.dumps(params, indent=1))
    print('riferimento: clip', ref, '->', out / 'match.json')

# ---------------------------------------------------------------- trasformazioni
def correct(rgb, p):
    """Livello 1: correzione individuale (WB in lineare, esposizione, contrasto, saturazione)."""
    lin = srgb2lin(rgb) * np.array(p['wb_gains_lin'], np.float32) * p['exposure_gain']
    if p['highlight_protect'] or p['exposure_gain'] > 1:
        lin = lin / (1 + np.maximum(lin - 0.8, 0) * 1.5)          # spalla morbida, niente bianchi bruciati
    lab = rgb2lab(lin2srgb(lin))
    piv = p['pivot_L']
    lab[..., 0] = piv + (lab[..., 0] - piv) * p['contrast']
    lab[..., 1:] *= p['saturation']
    return np.clip(lab2rgb(np.clip(lab, [0, -127, -127], [100, 127, 127])), 0, 1)

def look(rgb):
    """Livello 2: COLD INDUSTRIAL LUXURY. Nessuna vignettatura (una LUT non può introdurla)."""
    lab = rgb2lab(rgb)
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    t = L / 100
    # contrasto cinematografico: S-curve morbida, neri profondi ma leggibili (toe a L≈4)
    s = t * t * (3 - 2 * t)
    t2 = 0.72 * t + 0.28 * s
    t2 = 0.04 + t2 * 0.955
    L2 = t2 * 100
    hue = np.degrees(np.arctan2(B, A)) % 360
    C = np.hypot(A, B)
    skin = np.clip(1 - np.abs(hue - 52) / 22, 0, 1) * np.clip((C - 8) / 8, 0, 1) * np.clip(1 - (C - 45) / 15, 0, 1)
    # gialli indesiderati (luce tungsteno, riflessi gialli): meno croma, protetta la pelle
    yellow = np.clip(1 - np.abs(hue - 90) / 25, 0, 1)
    orange = np.clip(1 - np.abs(hue - 65) / 15, 0, 1)
    k = 1 - (0.28 * yellow + 0.10 * orange) * (1 - skin)
    k *= 0.93 + 0.07 * skin                                        # saturazione selettiva, pelle intatta
    k *= 1 - 0.35 * np.clip((L2 - 82) / 15, 0, 1) * (1 - skin)    # alte luci bianche e pulite
    A2, B2 = A * k, B * k
    # split toning: ombre leggermente fredde, mezzitoni neutri, luci neutre
    sh = np.clip(1 - t2 / 0.45, 0, 1) ** 1.6
    B2 = B2 - 5.0 * sh * (1 - skin)
    A2 = A2 - 0.8 * sh * (1 - skin)
    mid = np.exp(-((t2 - 0.55) / 0.2) ** 2)
    B2 = B2 - 1.2 * mid * (1 - skin)                               # mezzitoni appena freddi (acciaio)
    out = np.stack([L2, A2, B2], -1)
    return np.clip(lab2rgb(np.clip(out, [0, -127, -127], [100, 127, 127])), 0, 1)

def write_cube(path, fn, size=33, title=''):
    g = np.linspace(0, 1, size, dtype=np.float32)
    b, gg, r = np.meshgrid(g, g, g, indexing='ij')        # R varia più velocemente (standard .cube)
    rgb = np.stack([r, gg, b], -1).reshape(-1, 3)
    res = fn(rgb.reshape(size * size, size, 3)).reshape(-1, 3)
    with open(path, 'w') as f:
        f.write(f'TITLE "{title}"\nLUT_3D_SIZE {size}\nDOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n')
        for v in res:
            f.write(f'{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n')

def cmd_luts(a):
    out = Path(a.out); P = json.loads((out / 'match.json').read_text())
    d = out / 'LUT'; d.mkdir(exist_ok=True)
    write_cube(d / 'COLD_INDUSTRIAL_LUXURY_look.cube', look, title='COLD INDUSTRIAL LUXURY look')
    for k, p in P['clips'].items():
        write_cube(d / f'clip_{int(k):03d}_CIL.cube', lambda x, p=p: look(correct(x, p)),
                   title=f'CIL clip {k}')
        write_cube(d / f'clip_{int(k):03d}_correction_only.cube', lambda x, p=p: correct(x, p),
                   title=f'correction clip {k}')
    print('LUT:', d)

# ---------------------------------------------------------------- verifica
def apply_lut_png(src_png, cube, dst_png):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src_png, '-vf', f"lut3d=file='{cube}':interp=tetrahedral",
                    dst_png], check=True)

def contact_sheet(state, path, lut_dir=None, cols=6, tw=320):
    tiles = []
    for k in sorted(state, key=int):
        f = state[k]['frames'][len(state[k]['frames']) // 2]['png']
        if lut_dir:
            g = Path(path).parent / 'graded'; g.mkdir(exist_ok=True)
            dst = g / Path(f).name
            apply_lut_png(f, Path(lut_dir) / f'clip_{int(k):03d}_CIL.cube', str(dst)); f = str(dst)
        im = cv2.imread(f); h = int(im.shape[0] * tw / im.shape[1])
        im = cv2.resize(im, (tw, h), interpolation=cv2.INTER_AREA)
        cv2.putText(im, k, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        tiles.append(im)
    th = max(t.shape[0] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, th - t.shape[0], 0, 0, cv2.BORDER_CONSTANT) for t in tiles]
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
    cv2.imwrite(str(path), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 92])

def cmd_preview(a):
    out = Path(a.out); state = json.loads((out / 'analysis.json').read_text())
    contact_sheet(state, out / 'contact_finale.jpg', lut_dir=out / 'LUT')
    qc = {'clips': {}, 'transitions': []}
    prev = None
    for k in sorted(state, key=int):
        f = state[k]['frames'][len(state[k]['frames']) // 2]['png']
        g = out / 'graded' / Path(f).name
        mb, ma = state[k]['frames'][len(state[k]['frames']) // 2]['m'], metrics(
            cv2.cvtColor(cv2.imread(str(g)), cv2.COLOR_BGR2RGB).astype(np.float32) / 255)
        issues = []
        if ma['clip_hi_pct'] > max(1.0, mb['clip_hi_pct'] * 1.2) or (ma['L_p98'] > 97 and ma['L_p98'] > mb['L_p98'] + 1):
            issues.append('alte luci bruciate')
        if ma['clip_lo_pct'] > max(3.0, mb['clip_lo_pct'] * 1.5): issues.append('neri chiusi')
        if ma['b_neutral'] < -6: issues.append('dominante blu eccessiva')
        if ma['b_neutral'] > 4: issues.append('dominante gialla residua')
        if mb['skin_hue'] and ma['skin_hue'] and abs(ma['skin_hue'] - mb['skin_hue']) > 8: issues.append('incarnato alterato')
        qc['clips'][k] = {'prima': {x: mb[x] for x in ('L_median', 'L_p98', 'a_neutral', 'b_neutral', 'clip_hi_pct', 'clip_lo_pct')},
                          'dopo': {x: ma[x] for x in ('L_median', 'L_p98', 'a_neutral', 'b_neutral', 'clip_hi_pct', 'clip_lo_pct')},
                          'problemi': issues}
        if prev:
            pa, pb = prev
            qc['transitions'].append({'da': pa, 'a': k,
                                      'dL_prima': round(abs(state[k]['frames'][0]['m']['L_median'] - pb[0]), 1),
                                      'dL_dopo': round(abs(ma['L_median'] - pb[1]), 1)})
        prev = (k, (state[k]['frames'][-1]['m']['L_median'], ma['L_median']))
    (out / 'qc.json').write_text(json.dumps(qc, indent=1))
    n = sum(1 for c in qc['clips'].values() if c['problemi'])
    print(f'QC: {n} clip con segnalazioni ->', out / 'qc.json')

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('analyze'); p.add_argument('--clips', required=True); p.add_argument('--out', required=True)
    p = sp.add_parser('match'); p.add_argument('--out', required=True); p.add_argument('--ref', type=int)
    p = sp.add_parser('luts'); p.add_argument('--out', required=True)
    p = sp.add_parser('preview'); p.add_argument('--out', required=True)
    a = ap.parse_args()
    {'analyze': cmd_analyze, 'match': cmd_match, 'luts': cmd_luts, 'preview': cmd_preview}[a.cmd](a)

if __name__ == '__main__':
    main()
