# Shrnutí: co víme

Stav k 2026-12-01. Podrobnosti a data ke každému bodu jsou v [LOG.md](LOG.md), plán v [PLAN.md](PLAN.md), otevřené úkoly v [TASKS.md](TASKS.md). Tento soubor aktualizovat, když se změní některý závěr.

## Kamery (K1)
- Dvě D457 v USB režimu (hlásí se jako D455), sériová čísla **341522302751** a **342622302764**. Obě FW **5.17.3.10** (SDK 2.59.1 pro D455 USB vyžaduje ≥ 5.17.3.10), USB 3.2, každá na vlastním USB řadiči notebooku.
- Levý + pravý IR Y8 1280×800 @ 30 FPS: 60 s bez ztraceného snímku, L a P snímky současné (posun časových značek 0,0 ms).
- **Y8 je továrně rektifikovaný:** intrinsiky L = P, zkreslení 0, posun L→P jen v X. Základna 95,06 mm (…751) a 95,02 mm (…764), fx = 655,66 px pro 1280×800 → pixel 1,53 mm na 1 m.
- Aktualizace FW kalibraci nezměnila (bit po bitu shodná).
- IR režimy: Y8 1280×800 @ 15/30, 1280×720 @ 5/15/30, menší až 90 FPS; Y16 jen 1280×800 a 640×400 @ 15/25. Vestavěná hloubka max. 1280×720.
- Teploty kamera přes SDK nevrací. Metadata snímků (skutečná expozice) na Windows nechodí. Při autoexpozici `get_option(exposure)` nevrací skutečnou hodnotu → snímat s ruční expozicí.

## Vzor projektoru (K2)
- Vestavěný emitor D457 dává v záběru ~5 400 teček, rozteč ~14 px (na 1 m ~2 cm). Vypnutí emitoru vzor odstraní.
- **Laser 360 mW** (maximum) dává ~2× výraznější tečky než výchozích 150 mW.
- **Okolní světlo** (rozsvícená místnost) ubírá kontrast teček zhruba na polovinu; vzor tvoří jen část jasu obrazu.
- **Beton** odráží méně než světlá zeď, víc než černý karton. Tečky na betonu se saturují až při ~33 ms.
- **Pracovní nastavení v rozsvícené laboratoři:** 360 mW, **12 ms** pro beton, 8 ms když jsou v záběru světlé plochy, gain 16.

## 3D body vzoru z jedné kamery (K3)
- `tools/dots3d.py`: tečky v L a P, párování po řádcích (NCC okno 23 px, kontrola L↔P), zpřesnění disparity NCC 41 px, Z = f·B/d.
- Párování potřebuje okno s několika tečkami (jedna tečka vypadá jako každá jiná): s 23 px je 99,5 % párů shodných mezi snímky.
- Střed jediné tečky má **statickou chybu ~3 mm** na 0,87 m (laserová zrnitost, speckle). Zpřesnění přes okolí 41 px ji sníží na **~0,85 mm**.
- Zeď na 0,87 m: rovina RMS 1,9 mm, z toho ~1,6 mm plynulý tvar (nejspíš nerovnost zdi, bez ověřeně rovné desky nerozlišeno).
- Shoda s vestavěnou hloubkou D457 na stejných pixelech: medián rozdílu +0,6 mm. Vestavěná hloubka má šum ~5,8 mm na pixel.
- Šum disparity mezi snímky ~0,09 px (na 0,6–0,9 m méně než 1 mm hloubky).
- Chybná spárování ~2 % bodů, zatím nefiltrovaná. Zpracování jednoho páru v Pythonu ~2,5 s (zpřesnění 1,4–1,7 s).

## Fit modelu (první pokus, mimo pořadí plánu)
- Testovací objekt, kamera viděla jen jeho velkou plochu s obrysem rybí kosti. ICP proti STL: 92–93 % bodů na modelu, **RMS 0,9 mm**, poloha mezi snímky shodná na 0,2 mm.
- **Z jedné rovné plochy nelze určit posun v její rovině ani natočení kolem její normály** (model po ploše klouže, podélně ~±25 mm) a objekt je symetrický při otočení o 180°.
- Je nutné vidět víc stran objektu (velká plocha + bok + čelo), nebo použít hrany, nebo referenční značky. U W49 pomohou skloněné boky a zkosení.
- Fit musí přiřazovat body jen k plochám modelu natočeným ke kameře, jinak se body „nalepí“ na odvrácené plochy.
- Segmentace a fit: `tools/experimental/fit_stl.py` (pomalý, ~1 min na počáteční natočení).

## Důsledky pro linku (pro fázi 6)
- Okolní světlo: v laboratoři ubírá kontrast vzoru ~2×. V hale má být podle uživatele spíš méně světla, tedy laboratoř je spíš horší případ. Ověřit na místě; kdyby bylo světla víc, pomůže silný projektor, krátká expozice, úzkopásmový filtr.
- Uspořádání kamer musí zajistit pohled na víc ploch pražce, ne jen na horní plochu.

## Otevřené
- Ověřeně rovná deska: oddělit tvar zdi od systematiky kamery.
- Velké okno zpřesnění (41 px ≈ 5 cm na 1 m) a hrany objektu.
- Odfiltrovat chybná spárování, zrychlit zpracování.
- Fit z pohledu na tři strany objektu (probíhá).
- Druhá kamera, měřicí setup, referenční značky (fáze 0–2), simulace (fáze 3a).
