# IWC Pilot Chronograph: ritocco dell'acciaio

## File
- `IWC_STEEL_RETOUCH_FINAL.png`: master senza perdita, 1512×2016, profilo ICC originale
- `IWC_STEEL_RETOUCH_FINAL.jpeg`: qualità 100, sottocampionamento 4:4:4
- `IWC_before_after_closeup.jpg` / `_left.jpg`: confronto prima/dopo al 200%
- `IWC_diff_map.png`: mappa delle differenze pixel per pixel (arancione = modificato ×12, blu = contorno dell'area protetta, verde = maschera dell'acciaio)
- `QC_report.json`: verifica numerica
- `scripts/`: pipeline usata (OpenCV/NumPy, nessun modello generativo)

## Tecnica
1. **Area protetta** (quadrante + vetro): ellisse ricavata dal bordo del quadrante più 12 px di margine. I suoi pixel vengono ricopiati dall'originale alla fine.
2. **Maschera dell'acciaio**: GrabCut sulla testa dell'orologio ∩ luminanza > 42 (esclude cinturino, supporto e ombre profonde), con un poligono che esclude lo spazio del cinturino tra le anse. Il bordo è eroso di 2 px, quindi i contorni dei componenti non vengono toccati.
3. **Cassa, lunetta, anse**: mediana orientata lungo la direzione della satinatura (tensore di struttura, σ=25), mescolata con una mediana isotropa dove la satinatura è debole. Separazione delle frequenze con clipping dei residui (±4/±5 livelli): i graffi vengono tolti e la grana fine resta. Due passaggi, poi una leggera micro-contrasto (+12%) per far risaltare i riflessi.
4. **Corona e pulsanti**: solo healing di difetti isolati (≤10 px, inpainting Telea). Il filtro direzionale alterava la zigrinatura e i gradini dei pulsanti, quindi è stato escluso per queste parti.

## Verifica (eseguita sul PNG scritto su disco, prima del JPEG)
| Controllo | Risultato |
|---|---|
| Pixel modificati nell'area protetta (220.704 px) | **0** |
| Pixel modificati fuori dalla maschera dell'acciaio | **0** |
| SHA-256 dell'area protetta, originale = finale | identico |
| SHA-256 di tutto ciò che è fuori dalla maschera, originale = finale | identico |
| Dimensioni | 1512×2016, invariate |
| JPEG | 1512×2016, 4:4:4 |

## Limiti dichiarati
- Le piccole schegge bianche sullo smusso interno della lunetta (lato destro, ore 4–5) cadono nel margine di sicurezza del vetro e sono state lasciate intatte di proposito.
- Alcuni graffi quasi paralleli alla satinatura dell'ansa destra sono attenuati ma non eliminati del tutto: rimuoverli avrebbe cancellato la satinatura.
- Orientamento: il JPEG originale è salvato a 2016×1512 con il tag EXIF "ruota 90°". I file finali contengono gli stessi pixel già ruotati in verticale (1512×2016, come si vede la foto), senza tag di rotazione.
