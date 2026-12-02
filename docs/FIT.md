# Fit 3D modelu: jak funguje a jak číst výsledky

Stav k 2026-12-02. Nástroje jsou zatím v `tools/experimental/`. Data a čísla jsou v [LOG.md](LOG.md), závěry v [SHRNUTI.md](SHRNUTI.md).

## 1. Postup (`fit_stl.py`)

1. **Body vzoru:** tečky projektoru v levém a pravém IR, spárování, 3D poloha z disparity (`dots3d`). Střed tečky `--center gauss` (výchozí; původní `box5` skákal mezi snímky o 0,3–0,6 px, LOG 2026-12-02). Pro šikmé plochy bez zpřesnění disparity (`--refine 0`), okno zpřesnění tam škodí.
2. **Pozadí:** největší rovina (podlaha / zeď), RANSAC.
3. **Hrubá segmentace:** body uvnitř `--bbox` a aspoň `--min-offset` mm před pozadím, bez izolovaných bodů (`--iso`).
4. **Hrubý fit:** ICP bod–rovina proti bodům na povrchu STL, z více počátečních poloh (`--shifts`, 2 orientace kolem svislé osy), práh odchylky 80 → 10 mm. Body se párují jen s plochami modelu natočenými ke kameře.
5. **Znovu-segmentace (`--regrow 10`):** všechny body do 10 mm od modelu v poloze z kroku 4, jemný fit znovu (práh 10 → 5 mm).
6. **Váhy (`--weight-z0`)** a **více snímků (`--index 5,6`)** volitelně, viz níže.

Doporučené nastavení: `--refine 0 --regrow 10 --weight-z0 700` (střed tečky gauss je výchozí), snímky 12 ms.

## 2. Váhy podle vzdálenosti: nejsou výběr podle modelu

- Chyba hloubky bodu roste se čtvercem vzdálenosti od kamery (chyba disparity v pixelech je zhruba stálá, 1 px odpovídá Z²/(f·B) mm). Naměřeno: rozptyl ~1 mm na 0,7 m, ~2–2,5 mm na 1,05–1,1 m.
- Váha bodu ve fitu se počítá **jen z jeho vzdálenosti Z, předem**, nezávisle na tom, jak bod sedí na model: (Z0/Z)² na řádek rovnice, tj. (Z0/Z)⁴ v součtu čtverců. Z0 = 700 mm: bod na 0,7 m má váhu 1, na 1,1 m ~0,4.
- **Žádný bod se vahami nevyřazuje**, vzdálené (méně přesné) body jen méně ovlivní výsledek. Jde o vážené nejmenší čtverce. Výsledek neposouvají, pokud mají chyby nulový průměr (mediány odchylek po délce objektu vycházejí ~0).
- Účinek: opakovatelnost natočení 0,34 → 0,19° (1 snímek). RMS odchylek se tím nezlepší (může i mírně vzrůst), váhy zlepšují stabilitu polohy, ne shodu všech bodů.

## 3. Výběr bodů podle modelu: ano, s riziky

- **Práh 5 mm** (body dál od modelu se při výpočtu polohy nepočítají) a **znovu-segmentace 10 mm** vybírají body podle shody s modelem.
- Důvod: body mimo jsou prokazatelně chyby (pozadí ve výřezu, chybně spárované tečky, které v jiném snímku sedí). Bez prahu jeden chybný bod posune výsledek (robustní fit, běžná praxe).
- Riziko: skutečná odchylka objektu od modelu (otlučená hrana, odchylka odlitku, cizí předmět) by se tiše odřízla. Kontrola: podíl vyřazených bodů (teď 3–6 %) a mapy odchylek (`fit_residuals.py`, `fit_view3d.py`). Náhlý nárůst vyřazených bodů = varování.
- Práh 5 mm je několikanásobek šumu (1–2 mm), běžné body neořezává.

## 4. Opakovatelnost není přesnost

- Všechna dosavadní čísla polohy (σ středu, natočení) jsou **opakovatelnost**: stejná scéna, rozdíly mezi snímky (`fit_compare.py`).
- Systematický posun polohy (kalibrace, model, váhy, práh) opakovatelnost neukáže. **Přesnost** ověří až fáze 0: známé posuny a natočení u dorazu a referenční značky měřené přímo v obraze, nezávisle na fitu.
- Formulace výsledku do té doby: „opakovatelnost X mm a Y°, přesnost neověřena“.

## 5. Výstupy a jak je číst

**Obrázky a 3D pohledy:** `vystupy/<měření>/` v kořeni projektu (mimo git). Hlavní výstupy přímo tam, obrázky k jednotlivým párům a starší varianty v `vystupy/<měření>/detail/`. **Čísla** (`fit_*.json`, `_points.npz`, `resid_*.json`, `jitter_*.json`) zůstávají v `captures/<měření>/results/`, čtou je další skripty.

`<i>` = pár (`000`) nebo více snímků (`005-006-007`), s příponou varianty (`_w700` váhy, `_g700` váhy + střed tečky gauss).

| soubor | co ukazuje | barva bodu znamená |
|---|---|---|
| `view3d_<i>.png`, `.html` | 3D: šedý STL model v poloze z fitu a body kamery, 4 pohledy (z kamery, shora, z boku, od čela); HTML interaktivně (myš: otáčení, kolečko: zoom, pravé tl.: posun), bez internetu | **odchylka bodu od modelu** v jednom fitu |
| `jitter_<ref>.png`, `.html` | 3D: tytéž tečky na modelu, jak moc se změřená vzdálenost stejné tečky mění **mezi snímky** stejné scény | **σ mezi snímky**, žlutá 0 → tmavě červená 3 mm, velká = rozpětí nad 5 mm („skokan“) |
| `jitter_<ref>_grafy.png` | σ tečky vs. vzdálenost od kamery (s čarami šumu disparity 0,05 a 0,1 px), histogram rozpětí | červená = skokan |
| `detail/fit_<i>_hrany.png` | levý IR snímek, zelené hrany modelu v poloze z fitu | – |
| `detail/resid_<i>_snimek.png` | levý IR, body fitu, vyřazené body (žluté = u podlahy, oranžové = izolované, fialové × = vyřazené znovu-segmentací) | odchylka bodu od modelu |
| `detail/resid_<i>_plochy.png` | body „rozložené“ na plochy modelu (velká plocha, bok, čelo) | odchylka bodu od modelu |
| `detail/resid_<i>_grafy.png` | rozdělení odchylek po plochách; odchylka vs. vzdálenost od hrany, sklon plochy, vzdálenost od kamery | plocha modelu |

**Referenční pohled** (jak na tom jsme proti modelu): `view3d_005_g700` měření `20261202_142250_prazec_sikmo` = jeden snímek 12 ms s doporučeným nastavením. Ke kolísání mezi snímky: `jitter_005_g700`.

- **Odchylka bodu** (`view3d`) = vzdálenost naměřeného bodu od povrchu modelu ve směru normály, pro **jeden fit**. Modrá = bod za plochou (uvnitř objektu), červená = před plochou, škála ±5 mm, větší bod = víc než 5 mm. Neříká, jestli by bod v jiném snímku vyšel stejně.
- **Kolísání** (`jitter`) = rozptyl vzdálenosti stejné tečky přes snímky, bez ohledu na model. Tečka může být stálá a přitom mimo model (chyba tvaru nebo kalibrace), nebo na modelu v průměru a přitom skákat.
- Rozdíly *polohy celého modelu* mezi fity jsou desetiny mm, v obrázcích neviditelné; čísla dává `fit_compare.py`.

### Proč se lišily dva starší pohledy (`detail/view3d_000` a `detail/view3d_005-006-007-008-009_w700`)

Oba ukazují odchylku od modelu, liší se vstupem:
- `view3d_000`: **jeden snímek** (pár 0, 8 ms), bez vah, původní střed tečky. Odchylky jednoho snímku včetně skokanů (tečka, která v tom snímku náhodou skočila o několik mm), proto víc velkých bodů hlavně na vzdáleném konci.
- `view3d_005-…-009_w700`: **medián z 5 snímků** (12 ms), s vahami. Medián polohy každé tečky odfiltruje jednorázové skoky, proto méně velkých bodů; zbylé větší odchylky na vzdáleném přechodu jsou tečky, které skákaly ve víc snímcích.
- Rozdíl tedy není „lepší kamera“, ale jiné zpracování: víc snímků + medián + 12 ms. Po opravě středu tečky (gauss, LOG 2026-12-02) jsou skokani vzácné a jeden snímek (`view3d_005_g700`) vypadá podobně jako dřívější medián z pěti.

## 6. Nástroje

| skript | účel |
|---|---|
| `fit_stl.py` | segmentace + fit, výstup poloha, body (`_points.npz`), obrázek hran |
| `fit_compare.py` | opakovatelnost polohy mezi fity, symetrie 180° |
| `fit_residuals.py` | grafy odchylek |
| `fit_view3d.py` | 3D pohled model + body podle odchylky (funkce `render()` sdílená) |
| `fit_jitter3d.py` | 3D pohled model + tečky podle kolísání mezi snímky, grafy σ vs. Z |
