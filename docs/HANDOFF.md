# Předání práce mezi sezeními

Stav k 2026-12-03, třetí pracovní session (maketa se dvěma kamerami naměřena, zpracování začíná). **Nová session začíná tady**, pak [SHRNUTI.md](SHRNUTI.md) (co víme), [FIT.md](FIT.md) (jak funguje fit a jak číst grafy), [TASKS.md](TASKS.md) (otevřené úkoly) a horní záznamy [LOG.md](LOG.md). Celý plán: [PLAN.md](PLAN.md). Pravidla pro agenta: [../CLAUDE.md](../CLAUDE.md).

## 1. O co jde

Na lince pro pražce PKK13 W49 se má poloha pražce (a z ní poloha hmoždinek pro roboty) určit fitem 3D modelu na data z IR stereo kamer s projekcí náhodného vzoru. Experiment ověřuje metodu na dvou Intel RealSense D457 a betonovém testovacím objektu („rybí kost“, 775 × 157 × 103 mm, `test_object/test_object_model.stl`). Cíl měření: 3σ ≤ 2 mm a ≤ 0,5° na hmoždinkách, hlavně rychle a spolehlivě (PLAN.md, oddíl 2).

## 2. Jak pracujeme

- **Dva počítače.** Notebook u sestavy (Windows, `C:\Users\admin\Desktop\beton_snimani`, host DESKTOP-CNQH821) jen snímá, kamery jsou připojené tam. Server FOTOGRAM-NODE1 (`F:\beton_snimani`, tento repozitář) zpracovává, kamery k němu připojené nejsou.
- **Kód přes git:** GitHub `https://github.com/VachuVac/beton_snimani` (soukromý). **Commity dělá agent; od 2026-12-03 uživatel žádá i push (`git push`) po commitu.** Na notebooku uživatel dělá Sync ve VS Code. V commitech ani souborech žádné uvádění agenta jako autora (žádné `Co-Authored-By`). Autor commitů je nastaven lokálně v repozitáři.
- **Data ručně:** uživatel kopíruje `captures\<složka>` z notebooku do `F:\beton_snimani\captures\`. Data nejsou v gitu (`.gitignore`).
- **Prostředí:** conda `beton` z `environment.yml` (Python 3.12, pyrealsense2 2.59.1, numpy 2.5.4, opencv 5.0.0, matplotlib pro grafy) na obou strojích; na serveru lze volat přímo `C:/Users/vachuvac/.conda/envs/beton/python.exe` (rychlejší než `conda run`). scipy ani open3d v prostředí nejsou; nová závislost jen přes `environment.yml`.
- **Komunikace s uživatelem:** česky. Kdykoli je potřeba něco udělat u kamery, napsat **přesný postup krok po kroku** (co spustit, kam kliknout, co kontrolovat, co zkopírovat zpět). Uživatel chce úkoly bez rozdělování „kdo co dělá“ a nechce formulace typu „shrnutí pro kolegu“. Výsledky vždy zapsat do LOG.md, závěry do SHRNUTI.md.
- Změny plánu (PLAN.md) schvaluje uživatel. Pořadí úkolů nechal uživatel na agentovi.

## 3. Kde jsme

Hotovo (detail v SHRNUTI.md a LOG.md):
- **K0** git, conda, struktura repozitáře.
- **K1** obě kamery (341522302751, 342622302764), FW 5.17.3.10, USB 3.2 na vlastních řadičích, IR bez ztrát, Y8 továrně rektifikovaný.
- **K2** vzor projektoru: krabice i beton, pracovní nastavení **360 mW, 12 ms** (beton, rozsvíceno), 8 ms při světlých plochách.
- **K3** `tools/dots3d.py`: 3D body vzoru, zeď na 0,87 m RMS 1,9 mm, lokální šum 0,85 mm, shoda s vestavěnou hloubkou 0,6 mm.
- **První fit STL** (`tools/experimental/fit_stl.py`) na testovacím objektu, kamera viděla jen jeho velkou plochu: RMS 0,9 mm, ale posun v rovině plochy a natočení kolem její normály neurčené.
- **Dvě kamery na maketě** (2026-12-03): kříž a rovina naměřeny postupně jedním kabelem, kamera B se při přepojení pohnula; zpracování v běhu (LOG.md 2026-12-03, oddíl 4).
- **Fit ze tří stran** (2026-12-02, kamera …764 šikmo): poloha určená ve všech osách, RMS 1,4–1,7 mm, opakovatelnost středu 0,43 mm a natočení 0,23° (1σ). Bez zpřesnění disparity, okno na šikmých plochách škodí.

## 4. Další krok

**Stav 2026-12-03:** naměřena maketa se dvěma kamerami ve dvou uspořádáních („kříž“ a „rovina“), postupně jedním kabelem, data a zjištění v LOG.md 2026-12-03. Zpracování teprve začalo. Postup v tomto pořadí:

1. **Detekce desky ve všech snímcích** (`tools/experimental/calib_pair.py`, funkce `find_corners`). Teď nalezena jen v části (viz LOG). Zkusit: velikost jádra uzavření podle velikosti pole (5–9 px), jiný práh (`adaptiveThreshold` okno, Otsu v okolí desky), oříznutí na oblast desky, `findChessboardCornersSB` s `CALIB_CB_LARGER`, případně vlastní hledání sedlových bodů. Ověřit na všech 10 snímcích desky (levý i pravý obraz). Úhlopříčka ze sterea u roviny p2_A/p3_A vychází +4 %: zkontrolovat, jestli nejsou rohy posunuté o jedno pole nebo špatně spárované L/P (funkce `stereo_size`).
2. **Vzájemná poloha kamer z desky** jen z platných dvojic: rovina p2 + p3 (B se pohnula mezi p1 a p2), kříž p2 (p1 patří ke staré poloze B). Kontrola: shoda mezi polohami desky, reprojekce, rozměr desky ze sterea.
3. **Fit bloku z každé kamery** (`fit_stl.py`): kříž `maketa2_A`/`maketa2_B`, rovina `rovina_blok2_A`/`_B`. Blok leží na velké ploše → `--model-up z`; `--up` z `dots3d` (`plane.normal`; kříž: A 0.0369,0.6423,0.7656, B 0.0554,-0.7174,-0.6945 – znaménko otočit tak, aby mířila ke kameře jako u starých dat, ověřit); `--bbox` odečíst z obrázku (kříž A ~470,230,800,620, B ~480,290,810,630); `--refine 0 --weight-z0` přizpůsobit Z (~800); případně `--zmin`.
4. **Vzájemná poloha kamer z bloku**: T_AB = T_A_blok · T_B_blok⁻¹ (pozor na symetrii 180°: vybrat z obou variant tu bližší kalibraci z desky). Porovnat s deskou: shoda do ~2 mm a ~0,3° = v pořádku.
5. **Spojený fit** z obou mračen (body B převést do A), 3D pohled (`fit_view3d.render`), odchylky, opakovatelnost (10 párů); srovnat kříž vs. rovina (pokrytí ploch, opakovatelnost, shoda kalibrací).
6. Zapsat do LOG.md, SHRNUTI.md, FIT.md/MAKETA.md; commit a push (uživatel o push žádá).

Pak: zopakovat s pevně uchycenými kamerami a dvěma kabely (`capture_2cam.py`, test rušení projektorů), větší deska pro kalibraci na ~1 m (např. 5 × 4 pole po 66 mm, `DICT_4X4_50`, `make_charuco.py`) nebo deska blíž ke kamerám, 3D sken bloku.

**Směr od 2026-12-02 (PLAN.md oddíl 2a):** maketa se 2 kamerami proti sobě; ověřit rušení projektorů; výstupem střed díry pro šroub s přesností ~5 mm; objekt se změří 3D skenerem a fituje se sken; na měření je ~30 s. Rozměry makety a návody: [MAKETA.md](MAKETA.md).

Starší otevřené body z fitu ze tří stran:
1. Zpřesnění disparity se sklonem plochy (nebo menší okno), aby šikmé plochy nebyly horší než bez zpřesnění.
2. Robustní start fitu (teď posuny po 50 mm, 26 startů) a zrychlení (KD-strom), pak převod do `tools/`.

Doporučené nastavení fitu (2026-12-02): `--refine 0 --regrow 10 --weight-z0 700`, střed tečky `--center gauss` (výchozí), snímky 12 ms. Jeden snímek: střed 0,19 mm, natočení 0,08° (1σ). Slučování snímků po opravě středu viditelně nepomáhá (ověřit delší sérií).

Obrázky a 3D pohledy jsou v `vystupy/<měření>/` (mimo git), čísla v `captures/<měření>/results/`. Referenční pohled: `vystupy/20261202_142250_prazec_sikmo/view3d_005_g700.html`, kolísání mezi snímky `jitter_005_g700.html`. Jak je číst: [FIT.md](FIT.md).

Fit ze tří stran, jak byl spuštěn:
`python tools/experimental/fit_stl.py captures/20261202_142250_prazec_sikmo --index <i> --bbox 520,230,930,570 --up 0.08,-0.82,-0.56 --model-up x --iso 3,40 --refine 0 --shifts=-300,-250,-200,-150,-100,-50,0,50,100,150,200,250,300`
a `python tools/experimental/fit_compare.py captures/20261202_142250_prazec_sikmo --model-up x`. `--up` je normála podlahy z `dots3d` (pole `plane.normal` v `results/dots3d_<i>.json`), `--model-up x` když objekt leží na boku.

## 5. Potom (navržené pořadí, uživatel může změnit)

1. `dots3d.py`: odfiltrovat chybná spárování (~2 %), zrychlit zpřesnění (1,4–1,7 s), ověřit chování okna 41 px na hranách.
2. Ověřeně rovná deska: oddělit tvar zdi od systematiky kamery.
3. Fáze 0–2 plánu: měřicí setup (dorazy, referenční značky laserem tištěné, tuhý profil), druhá D457 současně, ChArUco kalibrace externího páru.
4. Fáze 3a: simulace z STL (testovací objekt i W49) pro predikci přesnosti v geometrii linky.
5. Metadata snímků u kamery …751, Y16 režim, jen když bude potřeba.

## 6. Nástroje

| Soubor | Kde běží | Účel | Stav |
|---|---|---|---|
| `tools/usb_diagnose.py` | notebook | kamery, USB rychlost, řadič, FW; `--hubs` pomalá cesta přes huby | ověřeno |
| `tools/check_camera.py` | notebook | výpis profilů kamery | původní |
| `tools/ir_stream_test.py` | notebook | IR L+P N sekund, ztracené snímky, kalibrace, první pár | ověřeno |
| `tools/capture_ir.py` | notebook | náhled (`+`/`-` expozice ×1,4, `e` emitor, `g`/`G` gain, `s` uložit, `q` konec) nebo série emitor × expozice; `--depth` i vestavěná hloubka (jen s `--height 720`); výchozí laser 360 mW | ověřeno |
| `tools/common.py` | oba | společné funkce (kamera, kalibrace, nastavení, složky) | |
| `tools/capture_2cam.py` | notebook | dvě D457 najednou, emitory AB/A/B/0, série nebo střídání po snímcích, náhled (`a`/`b` emitor, `s` uložit) | neověřeno s kamerami |
| `tools/make_charuco.py` | server | tiskový soubor ChArUco (PDF/PNG v měřítku), deska v `common.CHARUCO` | ověřeno |
| `tools/capture_meta.py` | server | čtení `meta.json` (1 i 2 kamery), volba kamery `--serial` | ověřeno |
| `tools/dots3d.py` | server | 3D body vzoru z páru, `.ply`, rovina RANSAC | ověřeno |
| `tools/experimental/fit_stl.py` | server | segmentace objektu + ICP proti STL, overlay hran; `--model-up`, `--shifts`, `--refine`, `--iso` | ověřeno na 3 stranách, pomalý, křehký start |
| `tools/experimental/fit_compare.py` | server | opakovatelnost polohy modelu mezi páry, symetrie 180° | ověřeno |
| `tools/experimental/fit_residuals.py` | server | grafy odchylek fitu: snímek, plochy modelu, vs. hrana / sklon / Z | ověřeno |
| `tools/experimental/fit_view3d.py` | server | 3D pohled: STL model + body kamery podle odchylky, PNG a interaktivní HTML | ověřeno |
| `tools/experimental/fit_jitter3d.py` | server | 3D pohled: kolísání každé tečky mezi snímky na modelu, grafy σ vs. Z | ověřeno |
| `tools/experimental/calib_pair.py` | server | vzájemná poloha 2 kamer z desky ChArUco (jen rohy šachovnice), kontroly | rozpracováno: deska nalezena jen v části snímků |
| `tools/experimental/maketa_plan.py` | server | plánek makety (kříž `--y-ram`, v ose `--y-ram 0`) | ověřeno |
| `tools/experimental/dot_contrast.py` | server | kontrast teček v sérii, i po oblastech | ověřeno |
| `tools/stream*.py`, `smoke_test.py` | notebook | starší živé náhledy RGB+hloubka | původní |
| `tools/legacy/` | – | YOLO detekce, nahrávání .db3, mimo plán | neupravovat |

## 7. Důležitá data (`F:\beton_snimani\captures\`)

| Složka | Co obsahuje |
|---|---|
| `20261201_121423_ir_stream_test`, `..._121617_...` | K1 obě kamery, starý FW |
| `20261201_134029_ir_stream_test`, `..._134054_...` | K1 po aktualizaci FW |
| `20261201_135819_nahled`, `..._140239_emitor_zap_vyp` | K2a krabice, 150 mW, emitor × 1–33 ms |
| `20261201_140636_laser360`, `..._140728_zhasnuto` | K2a 360 mW; zhasnuto 150 mW |
| `20261201_141738_beton_nahled`, `..._141833_beton_emitor` | K2b malý kus betonu (x 658–694, y 458–592), 360 mW, 2–33 ms |
| `20261201_142812_deska` | K3 zeď + beton, 1280×720 + vestavěná hloubka, 6 a 8 ms (páry 5–9 = 8 ms) |
| `20261201_144111_pražec_nahled`, `..._144146_prazec` | testovací objekt, jedna plocha, 1280×720 + hloubka, 8 a 12 ms (páry 5–9 = 12 ms), objekt bbox 200,300,1110,560 |
| `20261203_1040..._maketa_*`, `..._charuco_p*`, `..._maketa2_*` | maketa „kříž“, kamery A …751 / B …764 postupně; B se pohnula mezi deskou p1 a p2 (LOG 2026-12-03) |
| `20261203_114145_rovina_*` … `..._120045_rovina_blok2_B` | maketa „rovina“ (kamery v ose bloku); B se pohnula mezi deskou p1 a p2 |
| `20261202_142105_sikmo_nahled`, `20261202_142250_prazec_sikmo` | kamera …764, testovací objekt na boku šikmo shora, tři strany, 8 ms (0–4) a 12 ms (5–9), bbox 520,230,930,570 |

Čísla ze zpracování jsou v `results/` uvnitř složek, obrázky v `F:\beton_snimani\vystupy\<složka>\`. V `meta.json` je u každého snímku nastavení a tovární kalibrace.

## 8. Technické pasti

- `conda run -n beton python -c "..."` neumí víceřádkový kód: psát skript do souboru. `conda run` vypisuje varování o kanálu `defaults`, výstup filtrovat.
- Kontrola kódu: `python -m pyflakes` ze systémového Pythonu serveru (v prostředí `beton` není).
- **Nikdy neukončovat procesy hromadně** (`taskkill /IM python.exe`): na serveru běží i cizí procesy.
- Pracovní (scratchpad) složka agenta se mezi sezeními nezachová: vše užitečné patří do repozitáře.
- Metadata snímků RealSense na Windows: uživatel je na notebooku 2026-12-02 povolil, od té doby chodí (`actual_exposure`, `frame_laser_power`, čítače L/P); nastavení se zapisuje i z `get_option`. Při autoexpozici `get_option(exposure)` nevrací skutečnou expozici.
- Vestavěná hloubka D457 umí max. 1280×720 a musí mít stejné rozlišení jako IR, proto `--height 720` s `--depth`.
- Při snímání série jdou páry po ~3 snímcích (ukládání PNG), ne po sobě.
- Názvy testů psát bez diakritiky (`--test`), složka `pražec_nahled` vznikla omylem.
- Rotace startů fitu musí mít det +1 (do 2026-12-02 byla polovina zrcadlová a zrcadlový model se do symetrického objektu vešel).
- Interpretace scény: kamera může stát zboku i shora; podlahu a zeď rozlišit podle hloubek a ptát se uživatele, ne odhadovat.

## 9. Otevřené otázky (z PLAN.md a z práce)

- Latence od zastavení pražce k poloze (PLAN.md, oddíl 7).
- Absolutní přesnost robotů a kalibrace kamera–robot u dodavatele.
- Reálný pražec W49 pro fázi 6b.
- Souměrnost W49: vadí robotům, když se poloha pražce určí jen až na otočení o 180° (jsou hmoždinky souměrně)? Pokud ano, musí metoda rozlišit konce (značka, poloha na dopravníku, nesouměrný tvar). Testovací objekt je souměrný ve všech osách. Uživatel zatím neví (2026-12-02).
- Okolní světlo v hale: podle uživatele spíš méně než v laboratoři; poznámka v PLAN.md fázi 6c schválena jako poznámka, ověřit na místě.
