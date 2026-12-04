# Předání práce mezi sezeními

Stav k 2026-12-03, čtvrtá pracovní session (maketa zpracována, nevyřešený rozdíl kalibrací z desky a z bloku). **Nová session začíná tady**, pak [SHRNUTI.md](SHRNUTI.md) (co víme), [FIT.md](FIT.md) (jak funguje fit a jak číst grafy), [TASKS.md](TASKS.md) (otevřené úkoly) a horní záznamy [LOG.md](LOG.md). Celý plán: [PLAN.md](PLAN.md). Pravidla pro agenta: [../CLAUDE.md](../CLAUDE.md).

## 1. O co jde

Na lince pro pražce PKK13 W49 se má poloha pražce (a z ní poloha hmoždinek pro roboty) určit fitem 3D modelu na data z IR stereo kamer s projekcí náhodného vzoru. Experiment ověřuje metodu na dvou Intel RealSense D457 a betonovém testovacím objektu („rybí kost“, 775 × 157 × 103 mm, `test_object/test_object_model.stl`). Cíl měření: 3σ ≤ 2 mm a ≤ 0,5° na hmoždinkách, hlavně rychle a spolehlivě (PLAN.md, oddíl 2).

## 2. Jak pracujeme

- **Dva počítače.** Notebook u sestavy (Windows, `C:\Users\admin\Desktop\beton_snimani`, host DESKTOP-CNQH821) jen snímá, kamery jsou připojené tam. Server FOTOGRAM-NODE1 (`F:\beton_snimani`, tento repozitář) zpracovává, kamery k němu připojené nejsou.
- **Kód přes git:** GitHub `https://github.com/VachuVac/beton_snimani` (soukromý). **Commity dělá agent; od 2026-12-03 uživatel žádá i push (`git push`) po commitu** (v sezení 2026-12-03 odpoledne push agentovi zablokovalo nastavení oprávnění, pushuje uživatel). Na notebooku uživatel dělá Sync ve VS Code. V commitech ani souborech žádné uvádění agenta jako autora (žádné `Co-Authored-By`). Autor commitů je nastaven lokálně v repozitáři.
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
- **Dvě kamery na maketě** (2026-12-03): kříž a rovina naměřeny postupně jedním kabelem, kamera B se při přepojení pohnula. Zpracováno: kalibrace z desky ±1,2 mm / ±0,06°, fit bloku z každé kamery 93–94 % / RMS 1,6–1,9 mm, opakovatelnost kříž 0,2 mm / 0,1°. **Kalibrace z bloku nesouhlasí s deskou o ~35 mm a ~1,2°** (LOG.md 2026-12-03, zpracování).
- **Fit ze tří stran** (2026-12-02, kamera …764 šikmo): poloha určená ve všech osách, RMS 1,4–1,7 mm, opakovatelnost středu 0,43 mm a natočení 0,23° (1σ). Bez zpřesnění disparity, okno na šikmých plochách škodí.

## 4. Další krok

**Stav 2026-12-03 večer:** maketa zpracována (LOG.md 2026-12-03 „zpracování“). Deska nalezena ve všech snímcích (`calib_pair.py`: černá pole + přímky mřížky, poloha desky z L + P). Kalibrace z desky je vnitřně konzistentní, fity bloku z jedné kamery taky, ale **navzájem se liší o ~35 mm (v místě bloku) a ~1,2°**, hlavně podél délky bloku. Vyloučeno: pohyb kamer při přepojení (kříž A 3 px ≈ 5 mm, jinak ~0), posun disparity. Částečně vysvětluje kratší odlitek (~740 mm místo 775 → rozdíl 7–18 mm). Otevřené nesrovnalosti: měřítko desky ze sterea 1,007–1,009, rozdíl y L/P ~±0,18 px.

1. **Změřeno 2026-12-04 (LOG):** odlitek ~735 mm (model 775 mm), šachovnice 353 mm na 11 polí (tisk v pořádku, `--square-mm 32` platí), vzdálenost kamer změřit nelze – sestava je rozebraná. S modelem zkráceným na 735 mm (`test_object/test_object_model_735.stl`, fity `_735`) zbývá v místě bloku 9–22 mm a **natočení 1,35–1,40° v obou uspořádáních**, spojený fit ~77 %. **Čeká na přesný model od uživatele** (i průřez).
2. S přesným modelem přepočítat fity (`fit_stl.py`, parametry níže) a `calib_pair.py` a `fit_2cam.py`, zkontrolovat, jestli zbude rozdíl v natočení ~1°. Pokud zbude: ověřit intrinsiky (fx) a hloubku na známém objektu (deska v různých vzdálenostech, změřené délky).
3. Fit: ošetřit ujetí podél délky (rovina A pár 5, rovina B pár 4 se 71 body), kontrola počtu bodů.
4. Spojený fit (`fit_2cam.py`) a srovnání kříž vs. rovina vyhodnotit až po bodu 2; 3D pohled.
5. Zapsat do LOG.md, SHRNUTI.md, FIT.md/MAKETA.md; commit (push dělá uživatel – automatický push agentem byl v tomto sezení zamítnut nastavením oprávnění).

Spuštění (pro přepočet):
- kalibrace: `python tools/experimental/calib_pair.py --pose captures/20261203_115717_rovina_charuco_p2_A,captures/20261203_115804_rovina_charuco_p2_B --pose captures/20261203_115929_rovina_charuco_p3_A,captures/20261203_115857_rovina_charuco_p3_B --out captures/20261203_115717_rovina_charuco_p2_A/results/calib_pair_rovina.json` (kříž: jen p2, `--out .../calib_pair_kriz.json`; `--mono` jen levý IR);
- fit jedné kamery: `python tools/experimental/fit_stl.py captures/20261203_111216_maketa2_A --index <i> --model-up z --refine 0 --weight-z0 800 --iso 3,40 --shifts=-150,-100,-50,0,50,100,150 --bbox 450,220,820,640 --up=-0.0281,-0.6443,-0.7642` (B `maketa2_B` bbox 450,280,830,650 up 0.0554,-0.7188,-0.6930; rovina A bbox 580,190,800,620 up -0.0431,-0.6361,-0.7704; rovina B bbox 540,280,740,680 up 0.0543,-0.7183,-0.6936);
- dvě kamery: `python tools/experimental/fit_2cam.py captures/20261203_111216_maketa2_A captures/20261203_111121_maketa2_B --calib captures/20261203_110720_charuco_p2_A/results/calib_pair_kriz.json --index 0-9` (rovina `--index 0-3,5-9`; s modelem 735 mm `--fit-suffix _735 --model test_object/test_object_model_735.stl --suffix _735`, rovina `--index 0-2,4-9`); obrázek: `fit_2cam_view.py` se stejnými složkami a `--calib`, `--index <i> --fit-suffix _735 --model ... --name kriz`.

Pak: zopakovat s pevně uchycenými kamerami a dvěma kabely (`capture_2cam.py`, test rušení projektorů), větší deska pro kalibraci na ~1 m (např. 5 × 4 pole po 66 mm, `make_charuco.py`) nebo deska blíž ke kamerám, 3D sken bloku.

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
| `tools/experimental/calib_pair.py` | server | vzájemná poloha 2 kamer z desky (rohy šachovnice z černých polí, přímky mřížky, fit L+P), kontroly, průměr poloh | ověřeno na maketě |
| `tools/experimental/fit_2cam.py` | server | kalibrace A–B z fitu bloku vs. deska, spojený fit obou kamer, opakovatelnost | ověřeno, výsledek čeká na nesrovnalost |
| `tools/experimental/fit_2cam_view.py` | server | obrázek: hrany modelu z vlastního fitu kamery a z fitu druhé kamery přes kalibraci z desky, body podle rezidua | ověřeno |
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
