#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
capcut_relink.py - Ricollega i media mancanti di un progetto CapCut Desktop.

Solo libreria standard Python (3.8+). Nessuna rete, nessuna installazione.
ffprobe e' usato SOLO se gia' presente nel PATH (opzionale); in sua assenza
durata e risoluzione di MP4/MOV/M4A vengono lette con un parser interno.

Sicurezza:
  * Modalita' predefinita = SOLO ANALISI (dry run): non scrive nulla.
  * Con --apply: verifica che CapCut sia chiuso, fa un backup completo e
    verificato (hash SHA-256) della cartella del progetto FUORI dalla cartella
    bozze di CapCut, poi modifica SOLO i percorsi dei media nei JSON.
  * I video sorgente non vengono mai aperti in scrittura, spostati o cancellati.
  * Ricollega solo corrispondenze CERTE (nome + durata + risoluzione coerenti e
    univoche). Le dubbie vengono solo elencate nel report.

Uso tipico (PowerShell):
  python capcut_relink.py --search "D:\\Video riscaricati"            # analisi
  python capcut_relink.py --search "D:\\Video riscaricati" --apply    # applica
  python capcut_relink.py --restore "<cartella di backup>"            # ripristino
"""
import argparse
import csv
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import unicodedata

MEDIA_EXT = {
    ".mp4", ".mov", ".m4v", ".mkv", ".avi", ".wmv", ".webm", ".mts", ".m2ts",
    ".3gp", ".flv", ".mpg", ".mpeg", ".ts",
    ".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg", ".opus", ".wma",
    ".jpg", ".jpeg", ".png", ".heic", ".webp", ".bmp", ".gif", ".tif", ".tiff",
}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
PATH_KEYS = {"path", "file_Path", "file_path", "media_path"}
PROJECT_JSON_NAMES = {"draft_content.json", "draft_info.json", "draft_meta_info.json",
                      "template.tmp", "template-2.tmp"}
# Suffissi aggiunti da browser/Windows/Drive ai download duplicati
DUP_SUFFIX_RE = re.compile(
    r"(\s*\(\d{1,3}\)|\s*-\s*cop(y|ia)(\s*\(\d+\))?|\s+cop(y|ia)|\s*\[\d{1,3}\])+$",
    re.IGNORECASE)

DUR_TOL_NAME_S = 0.25      # tolleranza durata con nome corrispondente
DUR_TOL_NAME_REL = 0.005   # oppure 0,5%
DUR_TOL_META_S = 0.04      # tolleranza per corrispondenza solo-metadati (~1 frame)
PHOTO_DUR_US = 10_800_000_000  # CapCut assegna 3h fittizie alle foto


# ----------------------------------------------------------------- utilita'
def log(msg=""):
    print(msg, flush=True)


def norm_path(p):
    p = unicodedata.normalize("NFC", p.replace("\\", "/"))
    return re.sub(r"/+", "/", p).lower()


def is_windows():
    return os.name == "nt"


def name_keys(filename):
    """Restituisce (stem_esatto, stem_normalizzato, estensione) in minuscolo."""
    filename = unicodedata.normalize("NFC", filename)
    stem, ext = os.path.splitext(filename)
    s = stem.strip().lower()
    return s, DUP_SUFFIX_RE.sub("", s).strip(), ext.lower()


def sha256(path, bufsize=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(bufsize), b""):
            h.update(chunk)
    return h.hexdigest()


def fmt_dur(us):
    if us is None:
        return "?"
    return f"{us / 1e6:.3f}s"


# ------------------------------------------------- lettura metadati media
def _iter_boxes(f, start, end):
    pos = start
    while pos + 8 <= end:
        f.seek(pos)
        hdr = f.read(8)
        if len(hdr) < 8:
            return
        size, typ = struct.unpack(">I4s", hdr)
        hlen = 8
        if size == 1:
            ext = f.read(8)
            if len(ext) < 8:
                return
            size = struct.unpack(">Q", ext)[0]
            hlen = 16
        elif size == 0:
            size = end - pos
        if size < hlen:
            return
        yield typ, pos + hlen, pos + size
        pos += size


def mp4_info(path):
    """Durata (us), larghezza, altezza da MP4/MOV senza dipendenze."""
    try:
        fsize = os.path.getsize(path)
        with open(path, "rb") as f:
            moov = None
            for typ, s, e in _iter_boxes(f, 0, fsize):
                if typ == b"moov":
                    moov = (s, e)
                    break
            if not moov:
                return None
            dur_us = None
            w = h = None
            for typ, s, e in _iter_boxes(f, *moov):
                if typ == b"mvhd":
                    f.seek(s)
                    ver = f.read(1)[0]
                    f.read(3)
                    if ver == 1:
                        f.read(16)
                        ts, d = struct.unpack(">IQ", f.read(12))
                    else:
                        f.read(8)
                        ts, d = struct.unpack(">II", f.read(8))
                    if ts:
                        dur_us = int(round(d * 1e6 / ts))
                elif typ == b"trak" and w is None:
                    tk = None
                    handler = None
                    for t2, s2, e2 in _iter_boxes(f, s, e):
                        if t2 == b"tkhd":
                            tk = (s2, e2)
                        elif t2 == b"mdia":
                            for t3, s3, e3 in _iter_boxes(f, s2, e2):
                                if t3 == b"hdlr":
                                    f.seek(s3 + 8)
                                    handler = f.read(4)
                    if handler == b"vide" and tk:
                        f.seek(tk[1] - 44)
                        m = struct.unpack(">9i", f.read(36))
                        tw, th = struct.unpack(">II", f.read(8))
                        tw, th = tw >> 16, th >> 16
                        a, b = m[0], m[1]
                        if a == 0 and abs(b) == 0x10000:  # rotazione 90/270
                            tw, th = th, tw
                        w, h = tw, th
            return {"duration_us": dur_us, "width": w, "height": h, "src": "mp4"}
    except (OSError, struct.error, IndexError, ValueError):
        return None


def image_size(path):
    try:
        with open(path, "rb") as f:
            head = f.read(32)
            if head.startswith(b"\x89PNG"):
                w, h = struct.unpack(">II", head[16:24])
                return w, h
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    b = f.read(1)
                    while b and b != b"\xff":
                        b = f.read(1)
                    while b == b"\xff":
                        b = f.read(1)
                    if not b:
                        return None
                    if b[0] in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                                0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        f.read(3)
                        h, w = struct.unpack(">HH", f.read(4))
                        return w, h
                    seglen = struct.unpack(">H", f.read(2))[0]
                    f.seek(seglen - 2, 1)
    except (OSError, struct.error):
        pass
    return None


_FFPROBE = shutil.which("ffprobe")


def ffprobe_info(path):
    if not _FFPROBE:
        return None
    try:
        out = subprocess.run(
            [_FFPROBE, "-v", "error", "-print_format", "json", "-show_format",
             "-show_streams", path],
            capture_output=True, timeout=60, check=False)
        data = json.loads(out.stdout.decode("utf-8", "replace") or "{}")
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    dur = None
    try:
        dur = int(round(float(data.get("format", {}).get("duration")) * 1e6))
    except (TypeError, ValueError):
        pass
    w = h = None
    for st in data.get("streams", []):
        if st.get("codec_type") == "video" and st.get("disposition", {}).get("attached_pic") != 1:
            w, h = st.get("width"), st.get("height")
            rot = st.get("tags", {}).get("rotate")
            for sd in st.get("side_data_list", []) or []:
                if "rotation" in sd:
                    rot = sd["rotation"]
            try:
                if rot is not None and abs(int(float(rot))) % 180 == 90:
                    w, h = h, w
            except ValueError:
                pass
            break
    return {"duration_us": dur, "width": w, "height": h, "src": "ffprobe"}


def media_info(path):
    ext = os.path.splitext(path)[1].lower()
    info = None
    if ext in IMAGE_EXT:
        sz = image_size(path)
        info = {"duration_us": None, "width": sz[0] if sz else None,
                "height": sz[1] if sz else None, "src": "image"}
        if not sz:
            info = ffprobe_info(path) or info
            info["duration_us"] = None
    else:
        if ext in {".mp4", ".mov", ".m4v", ".m4a", ".3gp"}:
            info = mp4_info(path)
        if not info or info.get("duration_us") is None:
            info = ffprobe_info(path) or info
    info = info or {"duration_us": None, "width": None, "height": None, "src": "none"}
    info["size"] = os.path.getsize(path)
    return info


# ---------------------------------------------------- progetto CapCut
def default_drafts_roots():
    roots = []
    la = os.environ.get("LOCALAPPDATA")
    if la:
        roots.append(os.path.join(la, "CapCut", "User Data", "Projects", "com.lveditor.draft"))
    home = os.path.expanduser("~")
    roots.append(os.path.join(home, "Movies", "CapCut", "User Data", "Projects", "com.lveditor.draft"))
    return [r for r in roots if os.path.isdir(r)]


def installed_capcut_versions():
    la = os.environ.get("LOCALAPPDATA")
    vers = []
    if la:
        apps = os.path.join(la, "CapCut", "Apps")
        if os.path.isdir(apps):
            for d in os.listdir(apps):
                if re.fullmatch(r"\d+(\.\d+)+", d):
                    vers.append(d)
    return sorted(vers, key=lambda v: [int(x) for x in v.split(".")])


def vtuple(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return ()


def capcut_running():
    if not is_windows():
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe", "/NH"],
                             capture_output=True, timeout=20, check=False)
        return b"capcut.exe" in out.stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return False


def project_json_files(project_dir):
    files = []
    for dp, dn, fn in os.walk(project_dir):
        for n in fn:
            if n in PROJECT_JSON_NAMES:
                files.append(os.path.join(dp, n))
    return sorted(files)


def load_json(path):
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8-sig")
    return json.loads(text), raw


def walk_strings(obj, cb, key=None):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str):
                nv = cb(k, v)
                if nv is not None:
                    obj[k] = nv
            else:
                walk_strings(v, cb, k)
    elif isinstance(obj, list):
        for v in obj:
            walk_strings(v, cb, key)


def looks_absolute(p):
    return bool(re.match(r"^[A-Za-z]:[\\/]", p)) or p.startswith("/") or p.startswith("\\\\")


def collect_materials(project_dir):
    """Estrae tutte le voci media referenziate (con metadati) dai JSON del progetto."""
    mats = {}       # norm_path -> info
    unreadable = []
    app_version = None

    def add(path, name, dur, w, h, kind, src):
        if not path or not looks_absolute(path):
            return
        k = norm_path(path)
        m = mats.setdefault(k, {"path": path, "names": set(), "durations": set(),
                                "dims": set(), "kinds": set(), "sources": set()})
        if name:
            m["names"].add(name)
        m["names"].add(re.split(r"[\\/]", path)[-1])
        if isinstance(dur, (int, float)) and dur > 0 and int(dur) != PHOTO_DUR_US:
            m["durations"].add(int(dur))
        if w and h:
            m["dims"].add((int(w), int(h)))
        if kind:
            m["kinds"].add(str(kind))
        m["sources"].add(src)

    for jf in project_json_files(project_dir):
        rel = os.path.relpath(jf, project_dir)
        try:
            data, _ = load_json(jf)
        except (UnicodeDecodeError, ValueError):
            unreadable.append(rel)
            continue
        if isinstance(data, dict):
            plat = data.get("last_modified_platform") or data.get("platform") or {}
            if isinstance(plat, dict) and plat.get("app_version"):
                app_version = app_version or plat.get("app_version")
            mt = data.get("materials")
            if isinstance(mt, dict):
                for v in mt.get("videos", []) or []:
                    add(v.get("path"), v.get("material_name"), v.get("duration"),
                        v.get("width"), v.get("height"), v.get("type"), rel)
                for a in mt.get("audios", []) or []:
                    add(a.get("path"), a.get("name"), a.get("duration"), None, None,
                        "audio", rel)
            for grp in data.get("draft_materials", []) or []:
                for v in (grp or {}).get("value", []) or []:
                    add(v.get("file_Path"), v.get("extra_info"), v.get("duration"),
                        v.get("width"), v.get("height"), v.get("metetype"), rel)

        # qualsiasi altro riferimento a percorso assoluto sotto chiavi di percorso
        def cb(k, s):
            if k in PATH_KEYS and looks_absolute(s) and \
                    os.path.splitext(s)[1].lower() in MEDIA_EXT:
                add(s, None, None, None, None, None, rel)
            return None
        walk_strings(data, cb)
    return mats, unreadable, app_version


def find_projects(roots):
    out = []
    for r in roots:
        for d in sorted(os.listdir(r)):
            p = os.path.join(r, d)
            if os.path.isdir(p) and any(os.path.isfile(os.path.join(p, n))
                                        for n in ("draft_content.json", "draft_info.json",
                                                  "draft_meta_info.json")):
                out.append(p)
    return out


# --------------------------------------------------------- matching
def dur_ok(a, b, abs_tol, rel_tol=0.0):
    tol = max(abs_tol * 1e6, rel_tol * max(a, b))
    return abs(a - b) <= tol


def compare(miss, cand, abs_tol, rel_tol):
    """Ritorna (esito, dettagli). esito: ok | mismatch | unknown"""
    notes = []
    status = "ok"
    is_image = "photo" in miss["kinds"] or \
        os.path.splitext(miss["path"])[1].lower() in IMAGE_EXT
    if miss["durations"] and not is_image:
        if cand["duration_us"] is None:
            status = "unknown"
            notes.append("durata candidato non leggibile")
        elif any(dur_ok(d, cand["duration_us"], abs_tol, rel_tol) for d in miss["durations"]):
            notes.append("durata OK")
        else:
            return "mismatch", "durata diversa (%s vs %s)" % (
                "/".join(fmt_dur(d) for d in sorted(miss["durations"])),
                fmt_dur(cand["duration_us"]))
    if miss["dims"]:
        if not cand["width"]:
            if status == "ok":
                status = "unknown"
            notes.append("risoluzione candidato non leggibile")
        else:
            cw, ch = cand["width"], cand["height"]
            if any((w, h) in ((cw, ch), (ch, cw)) for w, h in miss["dims"]):
                notes.append("risoluzione OK")
            else:
                return "mismatch", "risoluzione diversa (%s vs %dx%d)" % (
                    "/".join("%dx%d" % d for d in sorted(miss["dims"])), cw, ch)
    if not miss["durations"] and not miss["dims"]:
        status = "unknown"
        notes.append("nessun metadato nel progetto per confronto")
    return status, ", ".join(notes)


def same_content(paths, cands):
    """True se tutti i file hanno stessa dimensione e stesso hash (copie identiche)."""
    sizes = {cands[p]["size"] for p in paths}
    if len(sizes) != 1:
        return False
    return len({sha256(p) for p in paths}) == 1


def match_all(missing, cands, allow_meta_only=False):
    by_exact, by_norm = {}, {}
    for p in cands:
        s, n, e = name_keys(os.path.basename(p))
        by_exact.setdefault(s, []).append(p)
        by_norm.setdefault(n, []).append(p)

    results = {}
    for k, m in missing.items():
        exact_stems, norm_stems, exts = set(), set(), set()
        for nm in m["names"]:
            s, n, e = name_keys(nm)
            exact_stems.add(s)
            norm_stems.add(n)
            exts.add(e)
        tiers = [
            ("nome identico", sorted({p for s in exact_stems for p in by_exact.get(s, [])
                                      if name_keys(os.path.basename(p))[2] in exts})),
            ("nome identico, estensione diversa",
             sorted({p for s in exact_stems for p in by_exact.get(s, [])})),
            ("nome con suffisso di download",
             sorted({p for n in norm_stems for p in by_norm.get(n, [])})),
        ]
        res = {"status": "missing", "reason": "nessun file con nome corrispondente",
               "new": None, "method": "", "candidates": []}
        for label, plist in tiers:
            if not plist:
                continue
            evals = [(p, *compare(m, cands[p], DUR_TOL_NAME_S, DUR_TOL_NAME_REL)) for p in plist]
            good = [e for e in evals if e[1] == "ok"]
            unk = [e for e in evals if e[1] == "unknown"]
            res["candidates"] = ["%s [%s]" % (p, d) for p, _, d in evals]
            if len(good) == 1 and not unk:
                res.update(status="certain", new=good[0][0], method=label, reason=good[0][2])
            elif len(good) > 1:
                gp = [g[0] for g in good]
                if same_content(gp, cands):
                    pick = sorted(gp, key=lambda p: (len(os.path.basename(p)), p))[0]
                    res.update(status="certain", new=pick, method=label + " (copie identiche)",
                               reason=good[0][2])
                else:
                    res.update(status="ambiguous",
                               reason="%d file diversi compatibili" % len(good))
            elif unk:
                res.update(status="doubtful",
                           reason="metadati non verificabili: " + unk[0][2])
            else:
                res.update(status="doubtful",
                           reason="nome trovato ma " + evals[0][2])
            break  # il primo livello con candidati decide
        results[k] = res

    # Corrispondenze solo per metadati (opzionali, molto restrittive)
    if allow_meta_only:
        free = [k for k, r in results.items() if r["status"] == "missing"]
        for k in free:
            m = missing[k]
            if not m["durations"] or not m["dims"]:
                continue
            hits = [p for p in cands
                    if compare(m, cands[p], DUR_TOL_META_S)[0] == "ok"]
            if len(hits) != 1:
                continue
            # il candidato deve essere compatibile con UN SOLO file mancante
            rivals = [k2 for k2 in free
                      if missing[k2]["durations"] and missing[k2]["dims"]
                      and compare(missing[k2], cands[hits[0]], DUR_TOL_META_S)[0] == "ok"]
            if rivals == [k]:
                results[k].update(status="certain", new=hits[0],
                                  method="solo metadati (durata+risoluzione univoche)",
                                  reason="durata e risoluzione univoche")

    # Un file nuovo non puo' sostituire due originali con nomi diversi
    used = {}
    for k, r in results.items():
        if r["status"] == "certain":
            used.setdefault(norm_path(r["new"]), []).append(k)
    for nk, ks in used.items():
        stems = {name_keys(n)[1] for k in ks for n in missing[k]["names"]}
        if len(ks) > 1 and len(stems) > 1:
            for k in ks:
                results[k].update(status="ambiguous", new=None,
                                  reason="stesso file proposto per piu' originali")
    return results


# ----------------------------------------------------- backup / scrittura
def backup_project(project_dir, backup_root):
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = os.path.join(backup_root, "%s_backup_%s" % (os.path.basename(project_dir), stamp))
    shutil.copytree(project_dir, dest)
    n = 0
    for dp, dn, fn in os.walk(project_dir):
        for f in fn:
            src = os.path.join(dp, f)
            dst = os.path.join(dest, os.path.relpath(src, project_dir))
            if not os.path.isfile(dst) or sha256(src) != sha256(dst):
                raise RuntimeError("Verifica backup fallita su " + src)
            n += 1
    with open(os.path.join(dest, "_ORIGINE.txt"), "w", encoding="utf-8") as f:
        f.write(project_dir + "\n")
    return dest, n


def to_style(new_path, old_path):
    """Usa lo stesso separatore del percorso originale."""
    p = os.path.abspath(new_path)
    if "/" in old_path and "\\" not in old_path:
        p = p.replace("\\", "/")
    return p


def apply_changes(project_dir, mapping):
    """mapping: norm(old) -> new_path_string. Ritorna conteggi."""
    stats = {}
    for jf in project_json_files(project_dir):
        try:
            data, raw = load_json(jf)
        except (UnicodeDecodeError, ValueError):
            continue
        count = [0]

        def cb(k, s):
            if looks_absolute(s):
                nk = norm_path(s)
                if nk in mapping:
                    count[0] += 1
                    return to_style(mapping[nk], s)
            return None
        walk_strings(data, cb)
        if count[0]:
            pretty = b"\n" in raw[:4096].strip()
            text = json.dumps(data, ensure_ascii=False,
                              indent=4 if pretty else None,
                              separators=None if pretty else (",", ":"))
            json.loads(text)  # verifica sintattica
            tmp = jf + ".relink_tmp"
            with open(tmp, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            os.replace(tmp, jf)
            stats[os.path.relpath(jf, project_dir)] = count[0]
    return stats


def restore(backup_dir):
    origin_file = os.path.join(backup_dir, "_ORIGINE.txt")
    with open(origin_file, encoding="utf-8") as f:
        origin = f.read().strip()
    if capcut_running():
        sys.exit("Chiudi CapCut prima del ripristino.")
    if os.path.isdir(origin):
        # fuori dalla cartella bozze, per non creare un progetto duplicato in CapCut
        aside = os.path.join(os.path.dirname(os.path.abspath(backup_dir)),
                             os.path.basename(origin) + "_pre_restore_" +
                             _dt.datetime.now().strftime("%Y%m%d_%H%M%S"))
        shutil.move(origin, aside)
        log("Versione corrente spostata in: " + aside)
    shutil.copytree(backup_dir, origin, ignore=shutil.ignore_patterns("_ORIGINE.txt",
                                                                       "recovery_report.*"))
    log("Progetto ripristinato in: " + origin)


# ----------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Ricollega i media mancanti di un progetto CapCut.")
    ap.add_argument("--search", action="append", default=[],
                    help="Cartella dove cercare i video riscaricati (ripetibile). "
                         "Default: Download, Video, Desktop, Documenti.")
    ap.add_argument("--project", help="Cartella del progetto CapCut (auto se omessa).")
    ap.add_argument("--drafts-root", action="append", default=[],
                    help="Cartella bozze CapCut se personalizzata nelle impostazioni.")
    ap.add_argument("--expected-missing", type=int, default=99,
                    help="Numero di file mancanti atteso, per individuare il progetto (99).")
    ap.add_argument("--apply", action="store_true", help="Applica le modifiche (con backup).")
    ap.add_argument("--allow-metadata-only", action="store_true",
                    help="Accetta anche corrispondenze senza nome uguale ma con durata e "
                         "risoluzione univoche (disattivato per default).")
    ap.add_argument("--backup-dir", help="Dove salvare backup e report "
                                         "(default: Documenti\\CapCut_relink_backup).")
    ap.add_argument("--restore", help="Ripristina il progetto da una cartella di backup.")
    args = ap.parse_args()

    if args.restore:
        restore(args.restore)
        return

    home = os.path.expanduser("~")
    roots = args.drafts_root or default_drafts_roots()

    # 1. Individua il progetto
    if args.project:
        project = os.path.abspath(args.project)
    else:
        if not roots:
            sys.exit("Cartella bozze CapCut non trovata: usa --drafts-root o --project.")
        log("Cartelle bozze: " + "; ".join(roots))
        scored = []
        for p in find_projects(roots):
            mats, _, _ = collect_materials(p)
            miss = sum(1 for m in mats.values() if not os.path.exists(m["path"]))
            if miss:
                scored.append((miss, p))
        if not scored:
            sys.exit("Nessun progetto con media mancanti trovato.")
        log("\nProgetti con media mancanti:")
        for miss, p in sorted(scored, reverse=True):
            log("  %4d mancanti  %s" % (miss, os.path.basename(p)))
        exact = [p for miss, p in scored if miss == args.expected_missing]
        if len(exact) == 1:
            project = exact[0]
        elif len(scored) == 1:
            project = scored[0][1]
        else:
            sys.exit("\nPiu' progetti candidati: rilancia con --project \"<cartella>\".")
    log("\nProgetto selezionato: " + project)

    mats, unreadable, app_version = collect_materials(project)
    if unreadable:
        log("\nATTENZIONE: file del progetto non leggibili come JSON (probabilmente cifrati "
            "da questa versione di CapCut): " + ", ".join(unreadable))
        if any(os.path.basename(u) in ("draft_content.json", "draft_info.json")
               for u in unreadable):
            sys.exit("La timeline e' cifrata: non e' possibile modificarla in sicurezza. "
                     "Nessuna modifica effettuata.")

    # 2. Compatibilita' versione
    inst = installed_capcut_versions()
    log("Versione CapCut che ha salvato il progetto: %s" % (app_version or "non indicata"))
    log("Versioni CapCut installate: %s" % (", ".join(inst) or "non rilevate"))
    if app_version and inst and vtuple(app_version) > vtuple(inst[-1]):
        log("ATTENZIONE: progetto salvato con una versione piu' recente di quella installata.")

    missing = {k: m for k, m in mats.items() if not os.path.exists(m["path"])}
    log("Media referenziati: %d  |  mancanti: %d" % (len(mats), len(missing)))
    if not missing:
        log("Nessun file mancante. Fine.")
        return

    # 3. Scansione file riscaricati
    search = args.search or [os.path.join(home, d) for d in
                             ("Downloads", "Videos", "Desktop", "Documents", "Pictures", "Music")]
    search = [s for s in search if os.path.isdir(s)]
    excl = [norm_path(os.path.abspath(r)) for r in roots + [project]]
    cand_paths = []
    for s in search:
        for dp, dn, fn in os.walk(s):
            if any(norm_path(os.path.abspath(dp)).startswith(e) for e in excl):
                dn[:] = []
                continue
            for n in fn:
                if os.path.splitext(n)[1].lower() in MEDIA_EXT:
                    cand_paths.append(os.path.join(dp, n))
    log("Cartelle analizzate: " + "; ".join(search))
    log("File multimediali trovati: %d (lettura metadati%s...)" %
        (len(cand_paths), ", ffprobe disponibile" if _FFPROBE else ""))

    # leggi metadati solo dei candidati con nome plausibile (o tutti se meta-only)
    wanted_stems = set()
    for m in missing.values():
        for nm in m["names"]:
            s, n, _ = name_keys(nm)
            wanted_stems |= {s, n}
    cands = {}
    for p in cand_paths:
        s, n, _ = name_keys(os.path.basename(p))
        if args.allow_metadata_only or s in wanted_stems or n in wanted_stems:
            cands[p] = media_info(p)

    results = match_all(missing, cands, args.allow_metadata_only)
    certain = {k: r for k, r in results.items() if r["status"] == "certain"}
    others = {k: r for k, r in results.items() if r["status"] != "certain"}

    # 4. Report
    backup_root = args.backup_dir or os.path.join(home, "Documents", "CapCut_relink_backup")
    os.makedirs(backup_root, exist_ok=True)
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    rep_csv = os.path.join(backup_root, "recovery_report_%s.csv" % stamp)
    with open(rep_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["esito", "percorso_originale", "nuovo_file", "metodo", "dettagli",
                    "durata_progetto", "risoluzione_progetto", "candidati_valutati"])
        for k in sorted(results, key=lambda k: missing[k]["path"].lower()):
            r, m = results[k], missing[k]
            w.writerow([r["status"], m["path"], r["new"] or "", r["method"], r["reason"],
                        "/".join(fmt_dur(d) for d in sorted(m["durations"])),
                        "/".join("%dx%d" % d for d in sorted(m["dims"])),
                        " | ".join(r["candidates"])])

    log("\n=== RISULTATO ===")
    log("Corrispondenze certe: %d / %d" % (len(certain), len(missing)))
    for k in sorted(certain, key=lambda k: missing[k]["path"].lower()):
        log("  OK  %s\n      -> %s  (%s)" % (missing[k]["path"], certain[k]["new"],
                                            certain[k]["method"]))
    if others:
        log("\nNON ricollegati (%d):" % len(others))
        for k in sorted(others, key=lambda k: missing[k]["path"].lower()):
            log("  --  [%s] %s : %s" % (others[k]["status"], missing[k]["path"],
                                        others[k]["reason"]))
    log("\nReport dettagliato: " + rep_csv)

    if not args.apply:
        log("\nANALISI COMPLETATA (nessuna modifica). Rilancia con --apply per applicare.")
        return
    if not certain:
        log("Nessuna corrispondenza certa: nessuna modifica.")
        return

    # 5. Applica
    if capcut_running():
        sys.exit("\nCapCut e' in esecuzione: chiudilo completamente e rilancia.")
    dest, n = backup_project(project, backup_root)
    log("\nBackup completo e verificato (%d file): %s" % (n, dest))
    shutil.copy2(rep_csv, os.path.join(dest, "recovery_report.csv"))
    mapping = {k: r["new"] for k, r in certain.items()}
    stats = apply_changes(project, mapping)
    for f, c in stats.items():
        log("  aggiornati %d riferimenti in %s" % (c, f))

    # 6. Verifica post-modifica
    mats2, _, _ = collect_materials(project)
    still = sorted(m["path"] for m in mats2.values() if not os.path.exists(m["path"]))
    log("\nVerifica: media ancora mancanti nel progetto = %d" % len(still))
    log("Per annullare: python %s --restore \"%s\"" % (os.path.basename(__file__), dest))


if __name__ == "__main__":
    main()
