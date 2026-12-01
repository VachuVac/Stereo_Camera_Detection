# Předání práce mezi sezeními

Stav k 2026-12-01, konec první pracovní session. **Nová session začíná tady**, pak [SHRNUTI.md](SHRNUTI.md) (co víme), [TASKS.md](TASKS.md) (otevřené úkoly) a horní záznamy [LOG.md](LOG.md). Celý plán: [PLAN.md](PLAN.md). Pravidla pro agenta: [../CLAUDE.md](../CLAUDE.md).

## 1. O co jde

Na lince pro pražce PKK13 W49 se má poloha pražce (a z ní poloha hmoždinek pro roboty) určit fitem 3D modelu na data z IR stereo kamer s projekcí náhodného vzoru. Experiment ověřuje metodu na dvou Intel RealSense D457 a betonovém testovacím objektu („rybí kost“, 775 × 157 × 103 mm, `test_object/test_object_model.stl`). Cíl měření: 3σ ≤ 2 mm a ≤ 0,5° na hmoždinkách, hlavně rychle a spolehlivě (PLAN.md, oddíl 2).

## 2. Jak pracujeme

- **Dva počítače.** Notebook u sestavy (Windows, `C:\Users\admin\Desktop\beton_snimani`, host DESKTOP-CNQH821) jen snímá, kamery jsou připojené tam. Server FOTOGRAM-NODE1 (`F:\beton_snimani`, tento repozitář) zpracovává, kamery k němu připojené nejsou.
- **Kód přes git:** GitHub `https://github.com/VachuVac/beton_snimani` (soukromý). **Commity dělá agent, push dělá uživatel.** Na notebooku uživatel dělá Sync ve VS Code. V commitech ani souborech žádné uvádění agenta jako autora (žádné `Co-Authored-By`). Autor commitů je nastaven lokálně v repozitáři.
- **Data ručně:** uživatel kopíruje `captures\<složka>` z notebooku do `F:\beton_snimani\captures\`. Data nejsou v gitu (`.gitignore`).
- **Prostředí:** conda `beton` z `environment.yml` (Python 3.12, pyrealsense2 2.59.1, numpy 2.5.4, opencv 5.0.0) na obou strojích. scipy ani open3d v prostředí nejsou; nová závislost jen přes `environment.yml`.
- **Komunikace s uživatelem:** česky. Kdykoli je potřeba něco udělat u kamery, napsat **přesný postup krok po kroku** (co spustit, kam kliknout, co kontrolovat, co zkopírovat zpět). Uživatel chce úkoly bez rozdělování „kdo co dělá“ a nechce formulace typu „shrnutí pro kolegu“. Výsledky vždy zapsat do LOG.md, závěry do SHRNUTI.md.
- Změny plánu (PLAN.md) schvaluje uživatel. Pořadí úkolů nechal uživatel na agentovi.

## 3. Kde jsme

Hotovo (detail v SHRNUTI.md a LOG.md):
- **K0** git, conda, struktura repozitáře.
- **K1** obě kamery (341522302751, 342622302764), FW 5.17.3.10, USB 3.2 na vlastních řadičích, IR bez ztrát, Y8 továrně rektifikovaný.
- **K2** vzor projektoru: krabice i beton, pracovní nastavení **360 mW, 12 ms** (beton, rozsvíceno), 8 ms při světlých plochách.
- **K3** `tools/dots3d.py`: 3D body vzoru, zeď na 0,87 m RMS 1,9 mm, lokální šum 0,85 mm, shoda s vestavěnou hloubkou 0,6 mm.
- **První fit STL** (`tools/experimental/fit_stl.py`) na testovacím objektu, kamera viděla jen jeho velkou plochu: RMS 0,9 mm, ale posun v rovině plochy a natočení kolem její normály neurčené.

## 4. Další krok: fit z pohledu na tři strany testovacího objektu

**Proč:** z jedné rovné plochy nelze určit polohu v její rovině (LOG.md 2026-12-01). Body na boku a čele ji určí.

**U kamery (uživatel), přesně tento postup pošli/připomeň:**
1. Kameru 341522302751 dát šikmo nad roh objektu tak, aby byla vidět velká plocha s obrysem rybí kosti, jeden dlouhý bok a jedno čelo, každá ideálně natočená ~30–45° ke kameře. Vzdálenost ~0,7–1 m, nic do 50 cm od kamery.
2. Náhled, kontrola že tečky jsou na všech třech plochách a nejsou červené:
   `python tools/capture_ir.py --serial 341522302751 --preview --height 720 --laser-power 360 --exposure 12000 --test sikmo_nahled --note "..."`
3. Série: `python tools/capture_ir.py --serial 341522302751 --test prazec_sikmo --height 720 --depth --laser-power 360 --exposure 8000,12000 -n 5 --note "testovaci objekt, kamera sikmo, tri strany, Z ~..."`
4. Zkopírovat `captures\..._prazec_sikmo` na server, poslat výpis.

**Na serveru (agent):**
1. Prohlédnout snímek (mřížka souřadnic) a určit `--bbox` objektu v levém IR. Pozor na orientaci scény: co je podlaha a co zeď, nespoléhat na odhad, ověřit mapou hloubek.
2. `python tools/dots3d.py captures/<..._prazec_sikmo> --index <12 ms pár>`
3. `python tools/experimental/fit_stl.py captures/<...> --index <i> --bbox x0,y0,x1,y1 [--up ...]`; `--up` je přibližný směr „nahoru“ objektu v souřadnicích kamery (x vpravo, y dolů, z dopředu), u šikmého pohledu ho odhadnout ze scény.
4. Vyhodnotit: `coverage_model_mm` v `results/fit_<i>.json` musí mít body na všech třech osách modelu (x: boky −70..88, y: čela 0..775, z: plochy 0..103). Opakovatelnost polohy přes páry stejné expozice (posun a natočení mezi páry). Zkontrolovat obrázek `results/fit_<i>.png` (hrany modelu na objektu).
5. Rozpoznat symetrii 180°: více startů může dát stejně dobrý fit v otočené poloze. Bez referenčních značek ji nelze rozhodnout; zapsat, kolik startů skončilo ve které poloze.
6. Zapsat do LOG.md, SHRNUTI.md, TASKS.md, commit.

## 5. Potom (navržené pořadí, uživatel může změnit)

1. `fit_stl.py` zrychlit (nejbližší body hrubou silou ~1 min/start; KD-strom z OpenCV `cv2.flann` nebo mřížka) a převést z `experimental/` do `tools/`.
2. `dots3d.py`: odfiltrovat chybná spárování (~2 %), zrychlit zpřesnění (1,4–1,7 s), ověřit chování okna 41 px na hranách.
3. Ověřeně rovná deska: oddělit tvar zdi od systematiky kamery.
4. Fáze 0–2 plánu: měřicí setup (dorazy, referenční značky laserem tištěné, tuhý profil), druhá D457 současně, ChArUco kalibrace externího páru.
5. Fáze 3a: simulace z STL (testovací objekt i W49) pro predikci přesnosti v geometrii linky.
6. Metadata snímků na Windows (skutečná expozice, laser), Y16 režim, jen když bude potřeba.

## 6. Nástroje

| Soubor | Kde běží | Účel | Stav |
|---|---|---|---|
| `tools/usb_diagnose.py` | notebook | kamery, USB rychlost, řadič, FW; `--hubs` pomalá cesta přes huby | ověřeno |
| `tools/check_camera.py` | notebook | výpis profilů kamery | původní |
| `tools/ir_stream_test.py` | notebook | IR L+P N sekund, ztracené snímky, kalibrace, první pár | ověřeno |
| `tools/capture_ir.py` | notebook | náhled (`+`/`-` expozice ×1,4, `e` emitor, `g`/`G` gain, `s` uložit, `q` konec) nebo série emitor × expozice; `--depth` i vestavěná hloubka (jen s `--height 720`); výchozí laser 360 mW | ověřeno |
| `tools/common.py` | oba | společné funkce (kamera, kalibrace, nastavení, složky) | |
| `tools/dots3d.py` | server | 3D body vzoru z páru, `.ply`, rovina RANSAC | ověřeno |
| `tools/experimental/fit_stl.py` | server | segmentace objektu + ICP proti STL, overlay hran | první verze, pomalá |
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

Výsledky zpracování jsou v `results/` uvnitř složek. V `meta.json` je u každého snímku nastavení a tovární kalibrace.

## 8. Technické pasti

- `conda run -n beton python -c "..."` neumí víceřádkový kód: psát skript do souboru. `conda run` vypisuje varování o kanálu `defaults`, výstup filtrovat.
- Kontrola kódu: `python -m pyflakes` ze systémového Pythonu serveru (v prostředí `beton` není).
- **Nikdy neukončovat procesy hromadně** (`taskkill /IM python.exe`): na serveru běží i cizí procesy.
- Pracovní (scratchpad) složka agenta se mezi sezeními nezachová: vše užitečné patří do repozitáře.
- Na Windows nechodí metadata snímků RealSense (chybí registrace metadat); nastavení se zapisuje z `get_option`. Při autoexpozici `get_option(exposure)` nevrací skutečnou expozici.
- Vestavěná hloubka D457 umí max. 1280×720 a musí mít stejné rozlišení jako IR, proto `--height 720` s `--depth`.
- Při snímání série jdou páry po ~3 snímcích (ukládání PNG), ne po sobě.
- Názvy testů psát bez diakritiky (`--test`), složka `pražec_nahled` vznikla omylem.
- Interpretace scény: kamera může stát zboku i shora; podlahu a zeď rozlišit podle hloubek a ptát se uživatele, ne odhadovat.

## 9. Otevřené otázky (z PLAN.md a z práce)

- Latence od zastavení pražce k poloze (PLAN.md, oddíl 7).
- Absolutní přesnost robotů a kalibrace kamera–robot u dodavatele.
- Reálný pražec W49 pro fázi 6b.
- Poznámka v PLAN.md fázi 6c (okolní světlo, filtr, pulzní projektor) byla doplněna agentem bez výslovného schválení; uživatel může vrátit.
