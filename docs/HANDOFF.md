# Předání práce mezi sezeními

Stav k 2026-12-11, večer. **Teď se počítá na serveru: vyhodnotit otáčení bloku (série po 10° a video), zadání je v oddílu 0.** Notebook je vypnutý, nic se nesnímá. **Nová session začíná tady**, pak [SHRNUTI.md](SHRNUTI.md) (co víme), [FIT.md](FIT.md) (jak funguje fit a jak číst grafy), [TASKS.md](TASKS.md) (otevřené úkoly) a horní záznamy [LOG.md](LOG.md). Celý plán: [PLAN.md](PLAN.md). Pravidla pro agenta: [../CLAUDE.md](../CLAUDE.md).

## Živý běh lokalizátoru na notebooku: postup (2026-12-14)

Nástroj `tools/zivy_beh.py` (spec `.scratch/zivy-beh/spec.md`, úkol 03). Na serveru ověřený jen s napodobenými kamerami (LOG.md 2026-12-14). Čtyřdílný test (úkol 04) má vlastní scénář, který agent připomene před měřením. Tohle je postup pro kalibraci a krátký zkušební běh.

**Na notebooku** (`C:\Users\admin\Desktop\beton_snimani`, Anaconda Prompt):
1. `cd C:\Users\admin\Desktop\beton_snimani`, pak `git pull` a `conda activate beton`. Prostředí se neměnilo, `environment.yml` není potřeba znovu instalovat.
2. Model: musí existovat `test_object\mesh_v2026_osy.stl`. Když chybí, zkopírovat ze serveru `F:\beton_snimani\test_object\mesh_v2026_osy.stl` do `test_object\` na notebooku (soubor není v gitu). Bez něj nástroj skončí hláškou „Chybi model“.
3. Nová kalibrace (kamery se od 2026-12-11 pohnuly): `python tools/p2_kalibrace.py`. Musí skončit „KALIBRACE V PORADKU“. Když neprojde, zopakovat. Živý běh s neúspěšnou nebo chybějící kalibrací nezačne. Od teď kamerami nehýbat.
4. Zkušební běh, blok na stoličce, ~1 minuta: `python tools/zivy_beh.py --nazev zkouska --max-s 60`.
   - Na začátku se ~6–60 s nastavuje posun kamer (restart kamery B). Výpis „Posun kamer B-A … v pasmu“.
   - Pak se otevře okno IR A | IR B se zeleným obrysem modelu. Nahoře je druh (DETEKCE / SLEDOVANI / BLOK TU NENI), body, % do 5 mm, RMS, posun kamer a okamžiky za sekundu. První okamžik (detekce) trvá několik sekund, další jsou rychlejší. Na serveru to bylo ~0,25 okamžiku za sekundu (tečky 2,6 s, sledování 0,2 s, detekce 2–6 s).
   - `q` nebo Esc ukončí běh dřív, Ctrl+C také. Uložené okamžiky zůstanou.
   - Na konci se vypíše `Ulozeno: ...\captures\<YYYYMMDD_HHMMSS>_live_zkouska`.
5. **Zkopírovat zpět na server** do `F:\beton_snimani\captures\` celé složky: `captures\<cas>_kalibrace` (z kroku 3) a `captures\<cas>_live_zkouska` (z kroku 4).

**Na serveru:** `python tools/experimental/prehrani.py F:/beton_snimani/captures/<cas>_live_zkouska` porovná polohy z přehrání s uloženými (musí se shodovat), spočítá samostatnou detekci na každém okamžiku a vytvoří obrázky. `python tools/sync_kamer.py vzory F:/beton_snimani/captures/<cas>_live_zkouska` dá u živého běhu třídy vzorů projektoru (oba / částečně / jen vlastní) s počty teček v levém IR A a B, stejně jako u záznamů (`results/vzory.json`, `vystupy/<složka>/vzory.png`). Třídy podle posunu jsou i v `prehrani.md` (řádek „Posun kamer“).

**Pozor při otáčení (část 2 testu):** při ~0,25 okamžiku za sekundu je mezi okamžiky ~4 s. V napodobeném běhu na videu z 2026-12-11 (otáčení ~3,5°/s, tedy ~14° mezi okamžiky) sledování 7× z 30 ztratilo blok. Pokaždé ho hned našla nová detekce a polohy byly správné. Pro test „sledování blok neztratí“ otáčet pomalu, nejvýš ~1°/s.

## 0. ZADÁNÍ PRO SERVER: otáčení bloku (2026-12-11)

> **Stav 2026-12-13: vyhodnoceno** s `mesh_v2026` (LOG.md 2026-12-13, SHRNUTI.md). Úhel z fitu proti desce σ 0,07°, video stejně. Otevřené: podélná chyba ±2,7 mm podle strany natočení, nesynchronní projektory. Výstupy `_m735` jsou stará zkouška s neplatným modelem. Další krok navrhne agent uživateli (ověření měřítka hloubky).

**Co chce uživatel:** vědět, jak dobře fitujeme na sérii po 10°, pak totéž na videu, a obojí porovnat. K tomu grafický výstup: **video s nafitovaným modelem a jednotlivé snímky s modelem na každý frame.** Na době výpočtu nezáleží. Na serveru jsou až 3 grafické karty. Uživatel je pryč: pracovat samostatně, nečekat na potvrzení dílčích kroků.

### Data (nahrává uživatel do `captures/`)
- **Série, 13 složek:** `20261211_163245_otaceni_0`, `163331_otaceni_10`, `163413_otaceni_20`, `163454_otaceni_30`, `163539_otaceni_40`, `163636_otaceni_50`, `163721_otaceni_60`, `163813_otaceni_-10`, `163852_otaceni_-20`, `163937_otaceni_-30`, `164042_otaceni_-40`, `164120_otaceni_-50`, `164202_otaceni_-60` (všechny s předponou `20261211_`).
  - V každé: pár 0 a 31 bez emitorů (60 ms, gain 16, `step` = `deska`), mezi nimi 10× AB, 10× A, 10× B (12 ms, gain 16, 360 mW, `step` = `serie`).
- **Video:** `20261211_170505_video_otaceni`, 1030 párů z každé kamery, 34,4 s, 29,9 FPS, 0 ztracených, emitory AB, pohyb −60 → 60°. První a poslední index jsou jasné páry bez emitorů (`step` = `deska`), mezi nimi `step` = `video`.
- **Nepoužívat:** `..._160240/160316/160334_otaceni_0` (zkoušky, jiná poloha kamer) a `..._165232_video_zkouska` (bez pohybu).
- Model `test_object/mesh_v2026_osy.stl` má na serveru být (není v gitu). Před výpočtem zkontrolovat počty souborů: série 129 na složku (32 párů × 4 PNG + `meta.json`), video 4129, bez případné složky `results/`.

### Sestava
Kamery vedle sebe, blok naležato na otočné stoličce, deska ChArUco A3 (11 × 8 polí po 32 mm) stojí na výšku těsně za blokem a otáčí se s ním. A = 341522302751, B = 342622302764. Úhel ve jméně složky je jen přibližný (kompas, od ruky), **skutečný úhel se bere z desky**. Při videu uživatel stojí za blokem a drží ho rukama.

### Co už je ověřené
- Mezi sérií a videem se kamery nepohnuly (posun pozadí ≤ 0,16 px), platí jedna kalibrace.
- Desku vidí: A při −60 až 20°, B při −20 až 60°, **obě jen při −20, −10, 0, 10, 20°**. Z každé z těchto poloh zvlášť vychází vzdálenost kamer 640,7–642,1 mm a úhel 40,96–41,04°. Dřívějších 938 mm je z jiné polohy kamer. Metrem 642 mm ověřeno není.
- Ve videu **indexy A a B nejsou současné** (B je o ~48 ms jinde). Párovat podle `timestamp_ms`, nejbližší snímek.
- Šachovnice na snímcích s emitory najít nejde, jen na jasných párech. V jasném páru na začátku videa se nenašla v žádné kameře (proti sérii na −60° téměř stejný pohled, příčina neznámá), na konci ji vidí jen B.
- `sharp_edges` z `fit_stl.py` na skenu s 266 tis. trojúhelníky pravděpodobně nakreslí změť hran (neověřeno). Na kreslení zkusit obrys modelu nebo `mesh_v2026_10k.stl` srovnaný do os; na fit používat plný model.

### Nástroj: `tools/experimental/otaceni_fit.py`
**Doběhl celý (série i video) se zkušebním modelem 735 mm.** Spuštění:
```
python tools/experimental/otaceni_fit.py --serie <13 složek, první otaceni_0> --video captures/20261211_170505_video_otaceni
```
Pořadí složek: 0, 10 … 60, −10 … −60. Princip: kalibrace ze všech 5 společných poloh desky; při 0° se beton vyřízne ve 3D (před rovinou desky, od horní plochy dolů) a fituje z více startů; další úhly startují z polohy desky; video začíná hledáním od nuly uprostřed záznamu a sleduje se na obě strany z předchozí polohy. Fit se dělá z A, z B a společně. `pulky_mm` vyžaduje 6 poloh, takže `v_poradku` v kalibraci bude False i u dobré kalibrace; posoudit podle `vynechana_poloha_mm_st`.

### Úkoly
1. **Série:** pro každý úhel z fitu AB, A a B: počet bodů, % do 5 mm, RMS, opakovatelnost z 10 párů (mm, °). Úhel z fitu proti úhlu desky. Poloha bloku vůči desce musí být ve všech úhlech stejná, její rozptyl je nejlepší dostupná kontrola přesnosti. Rozdíl polohy z A a z B.
2. **Porovnat stavy emitorů** AB, jen A, jen B na stejných úhlech (data jsou, skript zatím bere jen AB).
3. **Video:** totéž pro každý snímek, úhel a poloha v čase. Úhel desky z roviny teček na ní. Šum polohy ve stání (začátek a konec) proti šumu za pohybu. Ověřit, že sledování neuteklo: nezávislý fit několika snímků od nuly, kontrola v obraze.
4. **Porovnat sérii a video** při stejném skutečném úhlu. Koncový úhel videa zjistit z dat, nemusí být přesně 60° (deska je od B 993 mm, v sérii při 60° 1051 mm).
5. **Otevřená otázka:** poloha z A a z B se ve zkoušce lišila o 1,1° (2026-12-03 o ~1,4°). Je rozdíl stálý, nebo se mění s úhlem? Stálý ukazuje na kalibraci nebo hloubku kamer, proměnný na fit z málo viditelných ploch.
6. **Grafika:**
   - každý snímek videa: A vedle B, zesvětlený IR obraz (jas ~3×), obrys nafitovaného modelu, použité body barevně podle odchylky, v rohu čas, úhel, počet bodů a RMS → PNG do `vystupy/20261211_170505_video_otaceni/snimky/`;
   - z nich **MP4 v reálné rychlosti (30 FPS)** a ideálně druhé zpomalené, do `vystupy/20261211_170505_video_otaceni/`;
   - stejné obrázky pro 13 úhlů série, na pozadí jasný pár (beton je na něm dobře vidět);
   - grafy: úhel z fitu proti úhlu desky, chyba podle úhlu (AB / A / B), RMS a počet bodů podle úhlu, u videa průběh v čase s vloženými body série.
7. Vykreslené snímky projít očima (začátek, střed, konec, nejhorší RMS), ne jen věřit číslům.
8. Zapsat do LOG.md (s odkazy na složky), SHRNUTI.md, TASKS.md a commitnout. Uživateli nahoru stručně: jak přesné to je na sérii, jak na videu, co selhává.

**Grafické karty:** současný kód je numpy na CPU a karty nevyužije. Úzká místa jsou hledání teček (~0,8 s na snímek a kameru, dobře se dělí na procesy, `--workers`) a hledání nejbližších bodů modelu ve fitu. Karty použít, jen když to opravdu pomůže; nová závislost patří do `environment.yml`. Nezabírat karty, na kterých běží cizí práce, a neukončovat cizí procesy.

**Meze závěrů:** úhel desky je nezávislá kontrola natočení, ale obě veličiny procházejí stejnými kamerami. Společnou chybu měřítka hloubky tím nepoznáme. Absolutní přesnost tedy tvrdit nelze.

## 1. O co jde

Na lince pro pražce PKK13 W49 se má poloha pražce (a z ní poloha hmoždinek pro roboty) určit fitem 3D modelu na data z IR stereo kamer s projekcí náhodného vzoru. Experiment ověřuje metodu na dvou Intel RealSense D457 a betonovém testovacím objektu („rybí kost“, ~740 × 152 × 100 mm, model `test_object/mesh_v2026.stl`). Cíl měření: 3σ ≤ 2 mm a ≤ 0,5° na hmoždinkách, hlavně rychle a spolehlivě (PLAN.md, oddíl 2).

## 2. Jak pracujeme

- **Notebook snímá, server počítá (uživatel 2026-12-11 večer, mění dopolední rozhodnutí „jen notebook“).** Otáčení bloku se vyhodnocuje na serveru FOTOGRAM-NODE1 (`F:\beton_snimani`), data tam nahrává uživatel. Notebook u sestavy: `C:\Users\admin\Desktop\beton_snimani`. Kamery k serveru připojené nejsou.
- **Jednorázový přenos server → notebook** (není v gitu): složka `test_object/` (12 MB, hlavně `mesh_v2026.stl` a srovnaný `mesh_v2026_osy.stl`).
- **Kód přes git:** GitHub `https://github.com/VachuVac/Stereo_Camera_Detection` (dřív `beton_snimani`, přesměrováno; na notebooku `git remote set-url origin https://github.com/VachuVac/Stereo_Camera_Detection.git`) (soukromý). Commity i push dělá agent (uživatel 2026-12-14), na notebooku stačí `git pull`. V commitech ani souborech žádné uvádění agenta jako autora (žádné `Co-Authored-By`). Na notebooku zkontrolovat `git config user.name` a `user.email`.
- **Prostředí:** conda `beton` z `environment.yml` (Python 3.12, pyrealsense2 2.59.1, numpy 2.5.4, opencv 5.0.0, matplotlib pro grafy) ; před spuštěním `conda activate beton`. scipy ani open3d v prostředí nejsou; nová závislost jen přes `environment.yml`.
- **Komunikace s uživatelem:** jazykem, kterým píše (česky). Kdykoli je potřeba něco udělat u kamery, napsat **přesný postup krok po kroku** (co spustit, kam kliknout, co kontrolovat, co zkopírovat zpět). Uživatel chce úkoly bez rozdělování „kdo co dělá“ a nechce formulace typu „shrnutí pro kolegu“. Výsledky vždy zapsat do LOG.md, závěry do SHRNUTI.md.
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

## 4. Další krok: od znova, nejdřív kalibrace, pak měření

**Zadání uživatele (2026-12-11):**
- Začít od znova: **nejdřív kalibrace deskou ChArUco, potom jednotlivá měření**. Při každé změně polohy kamer kalibrovat znovu.
- **S daty z 2026-12-03 nepracovat**, ani je nepřepočítávat; uživatel o to nežádal. Žádné výpočty navíc bez domluvy.
- Pro fit používat model s největším počtem polygonů (`mesh_v2026.stl`). `_10k` a `_1k` jen kdyby byl potřeba výkon.
- Porovnat 3 uspořádání kamer (vedle sebe / proti sobě v linii / do kříže) × blok nastojato a naležato = 6 variant, emitory AB, A, B. S „nastojato“ počkat, až bude kalibrace.

> **Pro agenta:** veď uživatele krok po kroku, vždy jen další krok: přesný příkaz, co udělat rukama, co má vidět a jak pozná, že je to v pořádku. Počkej na výsledek, zkontroluj ho a teprve pak pokračuj.

### Co je hotové
- Kamery A = 341522302751, B = 342622302764, USB 3.2, vlastní řadiče. Prostředí `beton` kompletní.
- Deska A3 změřena: delší strana 352 mm, pole 32,0 mm platí (bez `--square-mm`).
- p1 na skutečných kamerách funguje (opravy v LOG 2026-12-11). **p2 a p3 na skutečných kamerách ještě neběžely**, jen se simulovanými; první spuštění je i jejich test.
- Zkušební data kamer vedle sebe, blok naležato na stoličce (`captures/20261211_150000_viditelnost`): 12 ms, na betonu ~250 teček při AB proti ~140–165 s jedním emitorem. Bez kalibrace, při novém začátku se změří znovu.

### Otáčení bloku s deskou za ním
Změřeno (série i video), vyhodnocení viz oddíl 0. Postup níže platí pro varianty bez desky v záběru; `--gain 64` je při současném světle přesvícený, stačí 16.

### Postup pro jedno uspořádání kamer
| | Příkaz | Co dělá uživatel | Výsledek |
|---|---|---|---|
| 0 | `python tools/capture_2cam.py --preview` | namířit kamery (obě vidí celý blok a místo na desku), utáhnout, nechat běžet ~10 min (zahřátí), `q` | – |
| 1 | `python tools/p2_kalibrace.py --fps 15 --exposure 60 --gain 64` | desku pryč ze záběru, mezerník = referenční snímek; pak ~15 poloh desky kolem místa bloku (celá v obou kamerách, různé náklony, prsty mimo pole, opřít, nehýbat), `q` | `captures/<čas>_kalibrace/results/calib_pair.json`, verdikt v konzoli |
| 2 | `python tools/p1_viditelnost.py --note "vedle sebe, lezato, ..."` | **kamerami už nehýbat**; `q`, označit blok v obou oknech s rezervou (fit bere obdélník přesně) | `results/setup.json`, `vystupy/<čas>_viditelnost/prehled.png` |
| 3 | `python tools/experimental/beton_tecky.py captures/<čas>_viditelnost` | spouští agent | tečky jen na betonu, šum Z, rovinnost; `beton_tecky.png` zkontrolovat |
| 4 | `python tools/p3_mereni.py` | zadat název polohy, počkat; prázdný název = konec | `captures/<čas>_mereni_<název>/results/souhrn.json`, příkazy pro fit |

Otočení bloku (naležato → nastojato) kalibraci nemění, stačí znovu 2–4. p3 bere nejnovější `setup.json` a nejnovější kalibraci.

### Na co dát pozor
- **Tma v IR:** při kalibraci jsou emitory zhasnuté a místnost je teď v IR ~12× tmavší než 2026-12-03. Výchozích 15 ms nestačí (obraz skoro černý). Změřeno bez emitorů při 60 ms a gain 16 (`captures/20261211_152616_svetlo_bez_emitoru`): nejsvětlejší 1 % obrazu 52–58, černá 16. Proto `--fps 15 --exposure 60 --gain 64`; **gain 64 nevyzkoušený**. Když desku nenajde, přidat světlo s IR složkou (halogen, klasická žárovka, denní světlo; LED svítí v IR málo).
- **Kontrola pohybu kamer v p3** bere expozici a gain referenčního snímku z p2 (opraveno 2026-12-11, ověřeno jen se simulovanými kamerami).
- Kamery proti sobě: obě musí vidět stejnou stranu desky, tedy mířit šikmo dolů. V náhledu hlídat červená místa (oslnění projektorem druhé kamery).
- **Nastojato:** p3 vypisuje příkazy fitu pro ležící blok (`--model-up z`). `fit_stl.py` hledá délku vodorovně a stojící blok zatím neumí, nutno doplnit. `beton_tecky.py --thickness 735` je pro nastojato neověřené, může započítat pozadí.
- Blok na stoličce: stolička je ve výřezu také, u fitu zkontrolovat, že se model nechytil na ni.
- V náhledu p1 není potřeba ukládat klávesou `s`, série se snímá sama.

### Po měření
1. Porovnat AB / A / B (`souhrn.json`): počet teček a šum Z z 10 párů. Zatím (2 páry) rušení projektorů nevidět.
2. Spustit fity, které p3 vypíše, porovnat opakovatelnost a spojený fit obou kamer s kalibrací z desky.
3. Vzdálenost kamer z p2 porovnat s metrem (vedle sebe ~927–935 mm), zkontrolovat `meritko_desky`.
4. **Otevřené z 2026-12-03:** kalibrace z bloku a z desky se lišily o ~1,4° a 9–22 mm se starým nepřesným modelem. Ověřit na nových datech s novým modelem.
5. Zapsat do LOG.md, SHRNUTI.md, TASKS.md.

### Poznámky k fitu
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
| `tools/p1_viditelnost.py` | notebook | **pipeline 1:** náhled, označení bloku, emitory AB/A/B × expozice, doporučená expozice | jen simulace |
| `tools/p2_kalibrace.py` | notebook | **pipeline 2:** ChArUco A3 (nebo `--board A4`) oběma kamerami, samo ukládá stojící desku, hned spočítá kalibraci | jen simulace |
| `tools/p3_mereni.py` | notebook | **pipeline 3:** beton ve variantách AB/A/B, kontrola pohybu kamer, tečky a šum Z, příkazy fitu | jen simulace |
| `tools/p4_otaceni.py` | notebook | **pipeline 4:** blok a deska na otočné stoličce, jedno spuštění = jeden úhel | ověřeno 0° |
| `tools/p5_video.py` | notebook | **pipeline 5:** souvislý záznam otáčeného bloku, obě kamery, 30 FPS, emitory AB | ověřeno bez pohybu |
| `tools/experimental/otaceni_fit.py` | server | fit bloku v sérii po úhlech a sledování ve videu | doběhl celý, jen se zkušebním modelem |
| `tools/experimental/anotace.py` + `anotace.html` | server | ruční anotace rohů bloku v obou kamerách (HTML v `vystupy/anotace/`), poloha modelu jen z 2D kliků, porovnání s fitem (`porovnej`) | ověřeno na umělých klicích (0,7 px → ~0,4 mm, 0,08°); anotace uživatele je reference pro přesnost fitu (0° a −62° hotové) |
| `tools/experimental/otaceni_grafika.py` | server | snímky a MP4 s modelem, grafy série a videa | ověřeno na zkušebním modelu |
| `tools/calib2cam.py` | notebook | výpočet kalibrace z mnoha poloh desky (společný fit 4 obrazů), jde spustit znovu na uložená data | simulace: 0,04°, 0,3 mm od skutečnosti |
| `tools/rig2cam.py` | notebook | společné funkce pipeline (setup, tečky v oblasti, posun kamer) | |
| `tools/capture_2cam.py` | notebook | dvě D457 najednou, emitory AB/A/B/0, série nebo střídání po snímcích, náhled (`a`/`b` emitor, `s` uložit) | ověřeno |
| `tools/sync_kamer.py` | oba | časový posun kamer A–B: `info`, `posun`, `drift`, `nastav` (notebook), `vyhodnot`, `vzory` (server); nastavení posunu volají i snímací skripty (`--sync-pasmo`) | ověřeno na kamerách 2026-12-14 |
| `tools/zivy_beh.py` | notebook | **živý běh lokalizátoru:** kalibrace z nejnovější p2, nastavení posunu, poslední současný pár → 3D tečky → lokalizátor, náhled s obrysem modelu (`q` konec), každý okamžik do `captures/<cas>_live_<název>/`; `--demo` ukázka bez ukládání; `--fps` snímkování kamer; `--simulace` napodobené kamery ze záznamu (server) | ověřeno jen s napodobenými kamerami |
| `tools/okamziky.py` | oba | zdroj okamžiků: zápis živého běhu (`ZapisBehu`) a přehrání (`prehrani`) | ověřeno |
| `tools/experimental/prehrani.py` | server | přehrání uloženého živého běhu (nebo videa 2026-12-11) lokalizátorem, shoda s uloženými polohami, samostatná detekce, rozptyl, vzory | ověřeno |
| `tools/make_charuco.py` | server | tiskový soubor ChArUco (PDF/PNG v měřítku), deska v `common.CHARUCO` | ověřeno |
| `tools/capture_meta.py` | server | čtení `meta.json` (1 i 2 kamery), volba kamery `--serial` | ověřeno |
| `tools/dots3d.py` | server | 3D body vzoru z páru, `.ply`, rovina RANSAC | ověřeno |
| `tools/experimental/beton_tecky.py` | notebook | tečky jen na betonu, šum Z a rovinnost pro každou expozici a stav emitoru z dat p1 | ověřeno naležato |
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
- **(Opraveno 2026-12-14, metadata zaregistrována; platí pro data do 2026-12-14 13:00 a pro nový počítač/Jetson)** Kamera A (…751) na notebooku neměla metadata snímků → časy `system_time` (příchod do PC, ~50 ms po expozici), B má `global_time`. Posun A–B z časových značek je proto posunutý (~16 ms mod 33,3). Opravit registrací metadat (`realsense_metadata_win10.ps1`), viz LOG 2026-12-14 synchronizace.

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
