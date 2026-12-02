# Fit 3D modelu: jak funguje a jak číst výsledky

Stav k 2026-12-02. Nástroje jsou zatím v `tools/experimental/`. Data a čísla jsou v [LOG.md](LOG.md), závěry v [SHRNUTI.md](SHRNUTI.md).

## 1. Postup (`fit_stl.py`)

1. **Body vzoru:** tečky projektoru v levém a pravém IR, spárování, 3D poloha z disparity (`dots3d`). Pro šikmé plochy bez zpřesnění disparity (`--refine 0`), okno zpřesnění tam škodí.
2. **Pozadí:** největší rovina (podlaha / zeď), RANSAC.
3. **Hrubá segmentace:** body uvnitř `--bbox` a aspoň `--min-offset` mm před pozadím, bez izolovaných bodů (`--iso`).
4. **Hrubý fit:** ICP bod–rovina proti bodům na povrchu STL, z více počátečních poloh (`--shifts`, 2 orientace kolem svislé osy), práh odchylky 80 → 10 mm. Body se párují jen s plochami modelu natočenými ke kameře.
5. **Znovu-segmentace (`--regrow 10`):** všechny body do 10 mm od modelu v poloze z kroku 4, jemný fit znovu (práh 10 → 5 mm).
6. **Váhy (`--weight-z0`)** a **více snímků (`--index 5,6`)** volitelně, viz níže.

Doporučené nastavení: `--refine 0 --regrow 10 --weight-z0 700`, snímky 12 ms.

## 2. Váhy podle vzdálenosti: nejsou výběr podle modelu

- Chyba hloubky bodu roste se čtvercem vzdálenosti od kamery (chyba disparity v pixelech je zhruba stálá, 1 px odpovídá Z²/(f·B) mm). Naměřeno: rozptyl ~1 mm na 0,7 m, ~2–2,5 mm na 1,05–1,1 m.
- Váha bodu ve fitu se počítá **jen z jeho vzdálenosti Z, předem**, nezávisle na tom, jak bod sedí na model: (Z0/Z)² na řádek rovnice, tj. (Z0/Z)⁴ v součtu čtverců. Z0 = 700 mm: bod na 0,7 m má váhu 1, na 1,1 m ~0,4.
- **Žádný bod se vahami nevyřazuje**, vzdálené (méně přesné) body jen méně ovlivní výsledek. Jde o vážené nejmenší čtverce. Výsledek neposouvají, pokud mají chyby nulový průměr (mediány odchylek po délce objektu vycházejí ~0).
- Účinek: opakovatelnost natočení 0,34 → 0,19° (1 snímek). RMS odchylek se tím nezlepší (může i mírně vzrůst), váhy zlepšují stabilitu polohy, ne shodu všech bodů.

## 3. Výběr bodů podle modelu: ano, s riziky

- **Práh 5 mm** (body dál od modelu se při výpočtu polohy nepočítají) a **znovu-segmentace 10 mm** vybírají body podle shody s modelem.
- Důvod: body mimo jsou prokazatelně chyby (pozadí ve výřezu, chybně spárované tečky, které v jiném snímku sedí). Bez prahu jeden chybný bod posune výsledek (robustní fit, běžná praxe).
- Riziko: skutečná odchylka objektu od modelu (otlučená hrana, odchylka odlitku, cizí předmět) by se tiše odřízla. Kontrola: podíl vyřazených bodů (teď 4–7 %) a mapy odchylek (`fit_residuals.py`, `fit_view3d.py`). Náhlý nárůst vyřazených bodů = varování.
- Práh 5 mm je několikanásobek šumu (1–2 mm), běžné body neořezává.

## 4. Opakovatelnost není přesnost

- Všechna dosavadní čísla polohy (σ středu, natočení) jsou **opakovatelnost**: stejná scéna, rozdíly mezi snímky (`fit_compare.py`).
- Systematický posun polohy (kalibrace, model, váhy, práh) opakovatelnost neukáže. **Přesnost** ověří až fáze 0: známé posuny a natočení u dorazu a referenční značky měřené přímo v obraze, nezávisle na fitu.
- Formulace výsledku do té doby: „opakovatelnost X mm a Y°, přesnost neověřena“.

## 5. Výstupy a jak je číst

Všechny v `captures/<měření>/results/`, `<i>` = pár (`000`) nebo více snímků (`005-006-007`), případně s příponou varianty (`_w700`).

| soubor | co ukazuje | barva bodu znamená |
|---|---|---|
| `fit_<i>.png` | levý IR snímek, zelené hrany modelu v poloze z fitu | – |
| `resid_<i>_snimek.png` | levý IR, body fitu, vyřazené body (žluté = u podlahy, oranžové = izolované, fialové × = vyřazené znovu-segmentací) | odchylka bodu od modelu |
| `resid_<i>_plochy.png` | body „rozložené“ na plochy modelu (velká plocha, bok, čelo) | odchylka bodu od modelu |
| `resid_<i>_grafy.png` | rozdělení odchylek po plochách; odchylka vs. vzdálenost od hrany, sklon plochy, vzdálenost od kamery (s pásmem šumu 0,1 a 0,2 px) | plocha modelu |
| `view3d_<i>.png` | 3D: šedý STL model v poloze z fitu a body kamery, 4 pohledy (z kamery, shora, z boku, od čela) | odchylka bodu od modelu |
| `view3d_<i>.html` | totéž interaktivně (myš: otáčení, kolečko: zoom, pravé tl.: posun), bez internetu | odchylka bodu od modelu |
| `fit_<i>.json`, `resid_<i>.json` | čísla: poloha, podíl bodů do 5 mm, RMS, statistiky po plochách / vzdálenostech | – |

- **Odchylka bodu** = vzdálenost naměřeného bodu od povrchu modelu ve směru normály, pro **jeden fit** (jeden snímek, nebo medián z více snímků). Modrá = bod za plochou (uvnitř objektu), červená = před plochou, škála ±5 mm, větší bod = víc než 5 mm.
- Obrázky **neukazují rozdíly mezi snímky**. Ty jsou jen číselně ve výstupu `fit_compare.py` (rozptyl středu, konců a natočení mezi fity).
- Model je v každém obrázku v poloze z daného fitu; rozdíly polohy mezi fity jsou desetiny mm, v obrázku neviditelné.

## 6. Nástroje

| skript | účel |
|---|---|
| `fit_stl.py` | segmentace + fit, výstup poloha, body (`_points.npz`), obrázek hran |
| `fit_compare.py` | opakovatelnost polohy mezi fity, symetrie 180° |
| `fit_residuals.py` | grafy odchylek |
| `fit_view3d.py` | 3D pohled model + body |
