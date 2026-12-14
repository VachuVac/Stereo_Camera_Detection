# Shrnutí: co víme

Stav k 2026-12-03. Podrobnosti a data ke každému bodu jsou v [LOG.md](LOG.md), plán v [PLAN.md](PLAN.md), otevřené úkoly v [TASKS.md](TASKS.md). Tento soubor aktualizovat, když se změní některý závěr.

## Testovací objekt
- **Platný model: `test_object/mesh_v2026.stl`** (uživatel 2026-12-11, 266 tis. trojúhelníků; `_10k` a `_1k` jen kdyby byl potřeba výkon). Skripty fitu používají kopii srovnanou do os `mesh_v2026_osy.stl` (`tools/experimental/srovnat_model.py`; originál má délku v ose x a je pootočený o ~0,6°).
- Rozměry podle modelu: délka mezi čely ~740 mm (s nerovnostmi 744), šířka konců ~152 mm, výška ~99–100 mm, střední část 52 mm. Metrem 2026-12-04 ~735 mm. Starý `test_object_model.stl` (775 mm) i `_735` neplatí: odlitek je kratší na koncích, ne uprostřed, osazení bylo u `_735` až o ~15 mm jinde.
- **Referenční značky (menší terčíky) jsou nalepené přímo na betonu, vždy po třech. Od středu levé do středu pravé je vždy 42 mm** (uživatel 2026-12-11). Poloha prostřední značky a umístění trojic na odlitku zatím nejsou zapsané.

## Kamery (K1)
- Dvě D457 v USB režimu (hlásí se jako D455), sériová čísla **341522302751** a **342622302764**. Obě FW **5.17.3.10** (SDK 2.59.1 pro D455 USB vyžaduje ≥ 5.17.3.10), USB 3.2, každá na vlastním USB řadiči notebooku.
- Levý + pravý IR Y8 1280×800 @ 30 FPS: 60 s bez ztraceného snímku, L a P snímky současné (posun časových značek 0,0 ms).
- **Y8 je továrně rektifikovaný:** intrinsiky L = P, zkreslení 0, posun L→P jen v X. Základna 95,06 mm (…751) a 95,02 mm (…764), fx = 655,66 px pro 1280×800 → pixel 1,53 mm na 1 m.
- Aktualizace FW kalibraci nezměnila (bit po bitu shodná).
- IR režimy: Y8 1280×800 @ 15/30, 1280×720 @ 5/15/30, menší až 90 FPS; Y16 jen 1280×800 a 640×400 @ 15/25. Vestavěná hloubka max. 1280×720.
- Teploty kamera přes SDK nevrací. Metadata snímků (skutečná expozice, výkon laseru) na Windows chodí **od 2026-12-02, kdy je uživatel na notebooku povolil** (dříve chyběla registrace metadat); v sérii `20261202_142250_prazec_sikmo` jsou ve všech snímcích konstantní a shodná s nastavením. Při autoexpozici `get_option(exposure)` nevrací skutečnou hodnotu → snímat s ruční expozicí.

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

## Fit modelu (mimo pořadí plánu)

### Jedna viditelná plocha (2026-12-01)
- Testovací objekt, kamera viděla jen jeho velkou plochu s obrysem rybí kosti. ICP proti STL: 92–93 % bodů na modelu, **RMS 0,9 mm**, poloha mezi snímky shodná na 0,2 mm.
- **Z jedné rovné plochy nelze určit posun v její rovině ani natočení kolem její normály** (model po ploše klouže, podélně ~±25 mm) a objekt je symetrický při otočení o 180°.
- Je nutné vidět víc stran objektu (velká plocha + bok + čelo), nebo použít hrany, nebo referenční značky. U W49 pomohou skloněné boky a zkosení.
- Fit musí přiřazovat body jen k plochám modelu natočeným ke kameře, jinak se body „nalepí“ na odvrácené plochy.

### Tři strany, kamera šikmo (2026-12-02)
- Kamera …764 šikmo nad koncem objektu ležícího na boku: vidět čelo, bok a horní plocha. Body pokrývají všechny tři osy modelu, **poloha je určená ve všech osách**.
- 10 párů: 79–81 % bodů do 5 mm, **RMS 1,4–1,7 mm**. Opakovatelnost polohy: střed σ 0,43 mm (3D), natočení RMS 0,23° → 3σ ≈ 1,3 mm a 0,7° (cíl 2 mm a 0,5°). Jen opakovatelnost jedné kamery, absolutní přesnost neověřena.
- **Zpřesnění disparity oknem (41 px) na šikmých plochách škodí:** bez něj RMS 1,6 mm a 80 % bodů, s ním 2,5 mm a 61 %. Pro fit používat body bez zpřesnění (nebo okno přizpůsobené sklonu plochy).
- Fit potřebuje start do ~±50 mm podélně od správné polohy, jinak se rozběhne pryč; zatím se zkouší posuny po 50 mm (25–50 s na pár).
- Symetrie 180° zůstává: 1 z 10 párů skončil otočený. **Model testovacího objektu je souměrný při otočení o 180° kolem všech tří os** (hranol bez úkosů), geometrie tedy neurčí čelo ani horní stranu odlitku; rozliší jen značka. U W49 ověřit, jestli na tom pro roboty záleží (souměrné hmoždinky).
- Opravená chyba: polovina startů fitu byla zrcadlová (det −1); závěry z 2026-12-01 to nemění.
- **Rozbor odchylek:** „20 % bodů mimo“ bylo pozadí ve výřezu a řídké body na vzdáleném konci vyřazené filtrem izolovaných bodů. Po znovu-segmentaci podle modelu (body do 10 mm od modelu, fit znovu) je **93–96 % bodů do 5 mm**, RMS 1,5–1,7 mm.
- **Odchylky rostou se vzdáleností od kamery** (RMS ~1 mm na 0,7 m, ~2–2,5 mm na 1,0–1,1 m), odpovídají chybě disparity 0,1–0,2 px bez zpřesnění. Na blízkosti hrany ani na sklonu plochy (35–75°) zřetelně nezávisí. Medián kolem nuly → šum, ne chyba tvaru.
- Shluk +8–10 mm na přechodu u vzdáleného konce (y ≈ 560 mm, Z ≈ 1,05 m) není chyba tvaru (odlitek sedí s modelem na ±2–3 mm, změřeno uživatelem): tytéž tečky jsou v jiném snímku v pořádku, jde o přerušovanou chybu disparity ~0,5 px na vzdálených slabších tečkách, častější při 8 ms než 12 ms.
- Opakovatelnost se znovu-segmentací: střed 0,38 mm, natočení 0,34° (1σ); vzdálené šumivé body zhoršují natočení → vážit body podle očekávaného šumu.
- Popis metody, vah, výběru bodů a grafických výstupů: [FIT.md](FIT.md). Váhy se počítají jen ze vzdálenosti bodu, ne ze shody s modelem; výběr podle modelu dělá práh 5 mm a znovu-segmentace. **Všechna čísla polohy jsou opakovatelnost, přesnost neověřena** (ověří fáze 0).
- **Váhy bodů podle vzdálenosti** (Z0/Z)² zlepší opakovatelnost natočení ~2×: jeden snímek 12 ms → střed 0,27 mm, natočení 0,16° (1σ), tj. 3σ ≈ 0,8 mm a 0,5°. 12 ms lepší než 8 ms.
- Sloučení 2 snímků (medián polohy každé tečky) + váhy: 0,16 mm a 0,07°, ale jen z 5 skupin; potvrdit delší sérií.
- **„Přeskakování“ teček byla chyba našeho výpočtu středu tečky**, ne kamery: okno 5 × 5 kolem nejjasnějšího pixelu skákalo o 1 px, střed o 0,3–0,6 px v jednom obraze → 20 % teček kolísalo o 5–10 mm mezi snímky. Nový střed (gauss, výchozí): skokanů 4 %, kolísání roste plynule se Z (~0,05 px disparity). Opakovatelnost jednoho snímku 12 ms s vahami: **střed 0,19 mm, natočení 0,08° (1σ), 3σ ≈ 0,6 mm a 0,24°**. Slučování snímků teď nepomáhá viditelně (ověřit delší sérií).
- Segmentace a fit: `tools/experimental/fit_stl.py`, porovnání poloh `fit_compare.py`, grafy odchylek `fit_residuals.py`, 3D pohled model + body `fit_view3d.py`, kolísání mezi snímky `fit_jitter3d.py`. Obrázky v `vystupy/<měření>/`, referenční pohled `view3d_005_g700`.

### Dvě kamery vedle sebe, blok na otočné stoličce (2026-12-13)
- Kalibrace z desky ChArUco (5 poloh): reprojekce 0,33 px, stabilní na ≤ 0,13 mm a 0,03°.
- **Natočení bloku kolem svislé osy z fitu obou kamer souhlasí s deskou: σ 0,07°, nejhůř 0,22° v rozsahu −62 až +57°**, ve videu za pohybu stejně (proti rovině desky ±0,09°). Šum ve stání 0,03° a 0,2 mm, za pohybu 5°/s 0,07° a ≤ 0,5 mm.
- Jedna kamera stačí, jen když vidí blok zepředu; při ostrém pohledu chyba až 1,8°. Obě kamery dohromady chybu odstraní.
- Poloha bloku vůči desce: napříč a na výšku σ ~0,5 mm, **podél délky ±2,7 mm podle strany natočení** (nevysvětleno, možná měřítko hloubky 1,0077).
- Rozdíl polohy z A a z B (2,5–6 mm, náklon do 1,7°) se mění s úhlem, kalibraci tedy nepřipisovat.
- **Projektory: kamery nejsou synchronizované, bez dalšího nastavení vidí druhý vzor jen při vhodném časovém posunu** (v 5 ze 13 spuštění ne, počet bodů pak ~2/3, úhel zůstane dobrý). **Řešení: `emitter_always_on` = 1 – oba vzory při každém posunu** (2026-12-14, `sync_kamer.py`). Posun A–B se při každém spuštění nastaví náhodně, drift ~1 ms za 15 min, nastavit jde restartem kamery B (~6 s na pokus). Po zapnutí metadat kamery A (2026-12-14) mají obě kamery hardwarové časy (rozptyl 0,01 ms) a **posun jde restartem B nastavit na ~0,5 ms za několik sekund** – snímky A a B jsou softwarově současné. **Při posunu ~0 (|posun| ≤ 2,6 ms) vidí obě kamery oba vzory i bez `always_on`**; drift −0,1 ms/min → posun hlídat a asi po 30 min znovu nastavit. D457 přes SDK teplotu projektoru nehlásí (jen `thermal_compensation`).

### Lokalizátor na živých kamerách (2026-12-14)
- První živý běh na notebooku (`tools/zivy_beh.py`, LOG.md 2026-12-14): **0 falešných poloh** ve všech čtyřech částech, přehrání na serveru dá přesně stejné polohy jako živý běh.
- Blok stojí: poloha RMS 0,5 mm, natočení RMS 0,28°. Pomalé otáčení (~50°): sledování blok neztratilo. Ruka a tělo přes blok: sledování drží správnou polohu i pod rukama, jinak „blok tu není“, po uvolnění správná nová detekce. Bez bloku: „blok tu není“ u všech okamžiků.
- Rychlost ~0,4 okamžiku za sekundu, většinu času berou 3D tečky (1,5–2,2 s), lokalizace ~0,15 s.

## Směr (2026-12-02)
- Dvě kamery proti sobě na zmenšené maketě rámu, fit 3D skenu objektu, výstup střed díry pro šroub (~5 mm), čas na měření ~30 s. Podrobně PLAN.md 2a.
- Opakovatelnost jedné kamery (0,19 mm, 0,08°) je hluboko pod 5 mm; rozhoduje přesnost a spojení dvou kamer.

## Maketa se dvěma kamerami (2026-12-03)
- Kříž i rovina naměřeny postupně jedním kabelem. Expozice 12 ms a záběr v pořádku, ~160–175 spárovaných teček na bloku z každé kamery (dřív uváděných 850–900 zahrnovalo podlahu ve výřezu).
- **Obě kamery svítí (AB): o 40–85 % víc teček na betonu než jedna** (2026-12-11, vedle sebe, ~1,1 m; při 12 ms 250–258 proti 136–167, tj. +50–85 %). Rušení projektorů se v tomto uspořádání neprojevilo: šum Z 0,6–0,7 mm leží mezi hodnotami pro jeden emitor (0,5–0,8 mm, jen 2 páry na stav), chybných spárování ≤ 1,2 %.
- ChArUco značky jsou na ~1 m nečitelné (buňka 1,5–2 px); použitelné jsou jen rohy šachovnice.
- Kamery na stativech se při přepojování kabelu pohybují (B o 3,5–7 px, A o 3 px). Pro další měření nutné pevné uchycení a dva kabely.
- **Kalibrace A–B z desky:** rohy šachovnice z černých polí a přímek mřížky (reprojekce ~0,15 px), poloha desky z L + P IR. Mezi dvěma polohami desky shoda ±1,2 mm a ±0,06°. Stereo vidí desku o 0,7–0,9 % větší (tisk nebo měřítko hloubky, neověřeno). Rektifikace má soustavný rozdíl y L/P ~0,18 px (A +, B −).
- **Fit bloku z jedné kamery na maketě:** 93–94 % bodů do 5 mm, RMS 1,6–1,9 mm. Opakovatelnost kříž 0,2 mm a 0,1–0,2° (1σ); v rovině (kamera se dívá podél osy bloku) horší, poloha podél délky občas ujede.
- **Nevyřešeno: kalibrace z bloku a z desky se liší o ~35 mm a ~1,2°** (hlavně podél délky bloku), proto spojený fit dává jen ~77 % bodů do 5 mm. Pohyb kamer ani posun disparity to nevysvětlí. **Odlitek je ~735 mm, model 775 mm** (změřeno 2026-12-04): s modelem zkráceným na 735 mm klesne rozdíl v místě bloku na 9–22 mm (podél délky 3–6 mm), **natočení 1,35–1,40° ale zůstává v obou uspořádáních** a spojený fit dává pořád ~77 %. Tisk desky sedí (353 vs. 352 mm), měřítko desky ze sterea 1,007–1,009 tedy ukazuje spíš na hloubku kamer (~0,5 %, nejisté). Čeká na přesný model (LOG 2026-12-03, 2026-12-04).

## Důsledky pro linku (pro fázi 6)
- Okolní světlo: v laboratoři ubírá kontrast vzoru ~2×. V hale má být podle uživatele spíš méně světla, tedy laboratoř je spíš horší případ. Ověřit na místě; kdyby bylo světla víc, pomůže silný projektor, krátká expozice, úzkopásmový filtr.
- Uspořádání kamer musí zajistit pohled na víc ploch pražce, ne jen na horní plochu. Šikmý pohled na tři strany s jednou kamerou dal polohu s opakovatelností ~0,4 mm a ~0,2° (1σ).
- Zpřesnění disparity musí počítat se sklonem ploch (W49 má skloněné boky a zkosení).

## Otevřené
- Ověřeně rovná deska: oddělit tvar zdi od systematiky kamery.
- Velké okno zpřesnění (41 px ≈ 5 cm na 1 m) a hrany objektu.
- Odfiltrovat chybná spárování, zrychlit zpracování.
- Zpřesnění disparity se sklonem plochy.
- Robustní počáteční poloha fitu, zrychlení.
- Druhá kamera, měřicí setup, referenční značky (fáze 0–2), simulace (fáze 3a).
