# watch-grade — COLD INDUSTRIAL LUXURY

Strumento locale per il color grading del video di restaurazione dell'orologio in CapCut.
Analizza ogni clip, calcola una correzione individuale (shot matching) e genera una LUT `.cube`
per clip che contiene correzione + look. Le LUT si applicano in CapCut, che resta l'unico
software di montaggio. Nessun file sorgente viene modificato e nulla viene caricato in rete.

## Requisiti

- Python 3.10+ con `numpy` e `opencv-python-headless`
- `ffmpeg` e `ffprobe`

Tutto gratuito e open source. Nessun servizio cloud.

## Uso

1. Creare `clips.csv` con le clip della timeline, nell'ordine del montaggio, e la porzione usata:

   ```
   index,file,in_s,out_s
   1,/percorso/clip01.mp4,3.20,6.85
   2,/percorso/clip02.mov,0.00,2.40
   ```

   In alternativa si può passare una cartella: vengono analizzati tutti i video interi.

2. Eseguire in ordine:

   ```
   python3 grade.py analyze --clips clips.csv --out WORK
   python3 grade.py match   --out WORK            # opzionale: --ref N per scegliere la clip di riferimento
   python3 grade.py luts    --out WORK
   python3 grade.py preview --out WORK
   ```

   `analyze` è riprendibile: se si interrompe, rilanciandolo salta le clip già analizzate.

## Cosa produce (in `WORK/`)

| File | Contenuto |
|---|---|
| `analysis.json` | Per ogni clip: risoluzione, codec, bitrate, fps, profondità colore, spazio colore, HDR, e per 3 fotogrammi (5 se la luce cambia nella clip) esposizione, percentili, clipping, dominante sui neutri, croma, nitidezza, rumore, artefatti a blocchi, incarnato |
| `contact_originale.jpg` | Contact sheet di tutte le clip prima della correzione |
| `match.json` | Correzione individuale di ogni clip: guadagni di bilanciamento del bianco, esposizione, contrasto, saturazione |
| `LUT/clip_NNN_CIL.cube` | LUT finale della clip NNN: correzione individuale + look |
| `LUT/clip_NNN_correction_only.cube` | Solo correzione individuale, senza look |
| `LUT/COLD_INDUSTRIAL_LUXURY_look.cube` | Solo il look, riutilizzabile |
| `contact_finale.jpg` | Contact sheet dopo le LUT |
| `qc.json` | Prima/dopo per clip e segnalazioni: alte luci bruciate, neri chiusi, dominante blu o gialla, incarnato alterato |

## Logica

- **Bilanciamento del bianco:** individua in modo iterativo le superfici neutre della scena (le meno sature),
  le porta a grigio in luce lineare. Ottone, oro e legno, che sono i materiali più saturi, restano caldi.
  Se la stima del neutro non è affidabile, la forza della correzione si riduce automaticamente.
- **Esposizione:** avvicina ogni clip alla clip di riferimento (scelta per nitidezza, esposizione,
  assenza di clipping e di dominanti), ma con un limite: scene con contenuti diversi non vengono rese
  uguali. Tetto sulle alte luci (P98 ≤ L 94).
- **Look COLD INDUSTRIAL LUXURY:** S-curve morbida, neri profondi ma leggibili, gialli indesiderati
  ridotti, alte luci pulite, ombre leggermente fredde, mezzitoni appena freddi per l'acciaio,
  incarnato protetto. **Nessuna vignettatura, grana, sfocatura o glow:** una LUT non può introdurli.

## Applicazione in CapCut

Per ogni clip della timeline: pannello Regolazione → LUT → importare `clip_NNN_CIL.cube` → intensità 100.
Prima di farlo, disattivare il trattamento globale esistente (tenerlo salvato per confronto).

Da verificare sulla versione installata prima di automatizzare:
- se il file del progetto (`draft_content.json`) è leggibile o cifrato. Le versioni recenti di CapCut
  lo cifrano: in quel caso l'applicazione delle LUT passa dall'interfaccia;
- presenza e comportamento della nitidezza nativa per il finishing.

## Limiti noti

- Le clip con luce che cambia durante la ripresa vengono segnalate (`dynamic_light`) ma ricevono una
  correzione unica: i keyframe vanno valutati a mano in CapCut.
- La nitidezza non è nelle LUT: va applicata in CapCut solo sulle clip che ne hanno bisogno
  (vedi `sharpness_lapvar` e `noise_sigma` in `analysis.json`).
- Sorgenti HDR (HLG/PQ) vengono segnalate in `analysis.json` ma non convertite: vanno gestite prima.
- Il confronto delle transizioni in `qc.json` misura la differenza di luminosità tra clip consecutive:
  tra scene con contenuti diversi una differenza alta è normale e va giudicata a vista.
