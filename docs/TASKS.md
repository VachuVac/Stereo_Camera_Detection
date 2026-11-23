# Úkoly

Krátkodobý pracovní seznam. Dlouhodobý plán je v [PLAN.md](PLAN.md), výsledky jdou do [LOG.md](LOG.md). Hotové úkoly po zapsání do LOG.md odsud mazat.

## K0 – Git pro skripty
Kód se synchronizuje přes git mezi serverem a snímacím zařízením (notebook, později možná Jetson). Data (`captures/`, STL, média, modely) v gitu nejsou a přenášejí se zvlášť.
- [x] `git init`, `.gitignore` vylučuje všechna data
- [x] `environment.yml` (conda prostředí `beton`), postup synchronizace v README.md
- [ ] První commit a push do GitHub repozitáře `beton-snimani`
- [ ] Na notebooku: klon + `conda env create -f environment.yml`

## Měřicí setup (fáze 0)
- [ ] Objekt, referenční značky, dorazy, uchycení kamer podle [PLAN.md](PLAN.md), fáze 0

## Aktuální krok: kamery → vzor → 3D body

Jedna D457 stačí: levý a pravý IR snímač mají továrně známou kalibraci a základnu ~95 mm. Externí pár ze dvou D457 až v dalším kroku.

### K1 – Kamera se otevře
Začínáme s jednou D457, druhá se přidá později.
- [ ] `tools/usb_diagnose.py`: kamera vidět, na USB 3 (po opravě timeoutu znovu)
- [x] `tools/ir_stream_test.py` pro 341522302751: OK, viz LOG.md. Profily IR (Y8 / Y16, rozlišení, FPS), FW, tovární kalibrace a IR levá + pravá 1280×800 1 min bez ztracených snímků. Výstup v `captures/<čas>_ir_stream_test/`
- [ ] `tools/ir_stream_test.py --serial <druhá>` pro druhou D457
- [ ] Později: obě D457 současně, každá ideálně na jiném USB řadiči

**Hotovo když:** kamera jde otevřít podle sériového čísla a dává oba IR streamy bez ztrát.

### K2 – Vzor projektoru je vidět
- [ ] Skript `tools/capture_ir.py`: pro zvolenou kameru (serial) nasnímá N párů IR levá/pravá, ruční expozice a gain, emitor zap/vyp, uloží PNG + `meta.json` podle [DATA.md](DATA.md). Vychází ze `stream_usb3.py --mode dual-ir`.
- [ ] Snímek emitor **vyp** vs **zap** na betonový objekt a na bílou stěnu, Z ≈ 1 m
- [ ] Vyhodnotit: kontrast teček (rozdíl zap − vyp), velikost tečky v px, hustota teček, saturace
- [ ] Najít expozici, kde tečky nejsou saturované a beton bez emitoru je tmavý
- [ ] Ověřit, zda Y8 je rektifikovaný (stejné řádky v L a P) a co dává Y16

**Hotovo když:** máme uložený pár, kde je vzor jasně vidět na betonu, a známe nastavení, které to dává.

### K3 – Jednoduchá 3D rekonstrukce bodů vzoru
- [ ] Z kamery načíst intrinsiky L/P a extrinsiku L→P (`get_extrinsics_to`), uložit do `calib/<serial>_factory.json`
- [ ] Detekce teček v obou snímcích (blob / lokální maxima, subpixel)
- [ ] Párování po epipolárních řádcích (Y8 je rektifikovaný → stejné y) + kontrola korelací okolí
- [ ] Triangulace → mračno bodů v mm, export `.ply`
- [ ] Kontrola: bílá rovná stěna / deska → fit roviny, RMS odchylka bodů; porovnat s vestavěnou hloubkou D457 ve stejném snímku
- [ ] Alternativa pro husté mračno: SGBM nad stejným párem

**Hotovo když:** body z vlastní triangulace leží na rovině s RMS v řádu jednotek mm na Z ≈ 1 m a sedí s vestavěnou hloubkou.

## Potom (neřešit teď)
- Externí pár ze dvou D457 + ChArUco kalibrace (fáze 2)
- Simulace a fit STL (fáze 3a), může běžet souběžně

## Otevřené otázky
- Výška kamer nad objektem v prvním setupu? (Model rámu v `media/ram.png` ukazuje ~1,46 m, plán počítá s 1,5–1,7 m na lince.)
