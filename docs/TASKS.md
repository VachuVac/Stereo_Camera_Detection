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

### K1 – Kamery se otevřou ✔ (2026-12-01, viz LOG.md)
- [x] Firmware obou kamer 5.17.3.10
- [x] Ověření po aktualizaci: kalibrace a profily beze změny, 0 ztrát

### K2 – Vzor projektoru je vidět
- [x] `tools/capture_ir.py`: náhled a série emitor × expozice, ověřen na kameře
- [x] Y8 je rektifikovaný (tovární intrinsiky L = P, zkreslení 0)
- [x] K2a krabice (2026-12-01): vzor viditelný, ~5 400 teček v záběru, optimum ~12 ms při 150 mW, viz LOG.md
- [x] Laser 360 mW a zhasnuto: 360 mW dává ~2× kontrast, okolní světlo ho ~2× ubírá. Pracovní nastavení 360 mW, 6–8 ms
- [x] K2b beton (malý kus, 2026-12-01): tečky dobře vidět, saturace až 33 ms, optimum 12 ms při 360 mW, viz LOG.md
- [ ] Později: metadata snímků na Windows (skutečná expozice, laser)
- [ ] Y16 (1280×800 @ 15/25): nerektifikovaný? Až bude potřeba vlastní kalibrace

**Hotovo když:** máme uložený pár, kde je vzor jasně vidět na betonu, a známe nastavení, které to dává.

### K3 – Jednoduchá 3D rekonstrukce bodů vzoru ✔ (2026-12-01, viz LOG.md)
- [x] `tools/dots3d.py`: tečky, párování po řádcích (NCC 23 px, kontrola L↔P), zpřesnění disparity NCC 41 px, triangulace, `.ply`, rovina RANSAC
- [x] Zeď na 0,87 m: RMS 1,9 mm, lokální šum 0,85 mm; shoda s vestavěnou hloubkou D457 na 0,6 mm
- [ ] Ověřeně rovná deska: oddělit tvar zdi od systematiky kamery (až bude deska)
- [ ] Hrany: velké okno zpřesnění (41 px) rozmazává hrany objektu, ověřit na testovacím objektu
- [ ] Odfiltrovat chybná spárování (~2 %)
- [ ] Zrychlit zpřesnění (teď 1,4 s v Pythonu)
- [ ] Alternativa pro husté mračno: SGBM nad stejným párem

### Fit modelu na testovacím objektu (mimo pořadí plánu)
- [x] První fit z pohledu na jednu plochu: RMS 0,9 mm, posun v rovině plochy neurčen (viz LOG.md)
- [x] Pohled na tři strany (2026-12-02): poloha určená ve všech osách, RMS 1,5 mm, opakovatelnost 0,43 mm / 0,23° (viz LOG.md)
- [x] Symetrie 180°: model je souměrný ve všech osách, čela geometrie nerozliší; horní strana odlitku byla ke kameře vpravo dole (uživatel). Konec označit značkou (fáze 0)
- [x] Rozbor odchylek (`fit_residuals.py`, grafy): odlehlé body = pozadí ve výřezu + řídký vzdálený konec; znovu-segmentace → 93–96 % do 5 mm; RMS roste se Z (viz LOG.md)
- [x] Váhy podle Z (`--weight-z0 700`): natočení 0,34 → 0,19° (LOG.md)
- [x] Kolísání teček mezi snímky (`fit_jitter3d.py`): skoky způsoboval výpočet středu tečky; nový střed gauss → 1 snímek 12 ms 0,19 mm / 0,08° (LOG.md)
- [x] Obrázky a 3D pohledy přesunuty do `vystupy/<měření>/`, referenční pohled `view3d_005_g700`
- [ ] Delší série 30 párů při 12 ms (u sestavy, stejná scéna) pro statistiku slučování 1/2/3/5 snímků (po opravě středu tečky je přínos sporný)
- [ ] Dvě kamery: uspořádání B (každá D457 sama, spojená mračna), pak A (široká základna); ChArUco, snímání obou kamer — čeká na schválení
- [x] Shluk +8–10 mm na boku v y ≈ 560 mm: odlitek sedí s modelem na ±2–3 mm, shluk je přerušovaná chyba disparity na slabých vzdálených tečkách (LOG.md). Uživatel změřil odlitek podle obrázku `vystupy/20261202_142250_prazec_sikmo/mereni_odlitku.png` (A–D od čel po horní hraně, E tloušťka středu; model A = C = 260, B = D = 175, E = 50 mm), porovnat s modelem
- [ ] Zpřesnění disparity se sklonem plochy (okno teď na šikmých plochách škodí)
- [ ] Robustní počáteční poloha (teď jen start do ±50 mm podélně, posuny po 50 mm)
- [x] Segmentace a fit v `tools/experimental/fit_stl.py` (ověřeno, stejné výsledky)
- [ ] Zrychlit fit (25–50 s na pár s 26 starty) a převést do `tools/`

### Další fáze: dvě kamery proti sobě (schváleno 2026-12-02, PLAN.md 2a)
- [x] Zmenšená maketa rámu: měřítko 0,30, rozměry v [MAKETA.md](MAKETA.md). Staví uživatel; doplnit vodorovnou polohu kamer na rámu (X)
- [x] Kamery proti sobě postupně (jen 1 kabel USB 3.2): kříž a rovina naměřeny 2026-12-03 (LOG.md); kamera B se při přepojení pohnula
- [x] Zpracování makety 2026-12-03: deska ve všech snímcích, kalibrace z desky (±1,2 mm, ±0,06°), fity 40 párů, kalibrace z bloku, spojený fit (LOG.md)
- [x] Změřeno 2026-12-04: odlitek ~735 mm (model 775), šachovnice 353 mm (tisk v pořádku), vzdálenost kamer nelze (sestava rozebraná) (LOG.md)
- [x] Přepočet s modelem 735 mm (2026-12-04): rozdíl v místě bloku 9–22 mm (dřív 35–38), podél délky jen 3–6 mm; natočení 1,35–1,40° zůstává v obou uspořádáních, spojený fit pořád ~77 % (LOG.md)
- [x] Přesný model odlitku dodán 2026-12-11 (`mesh_v2026.stl`)
- [ ] Na nových datech s přesným modelem ověřit rozdíl kalibrace z bloku a z desky (dřív ~1,4°) a měřítko ~0,5 %. Data z 2026-12-03 nepřepočítávat (uživatel 2026-12-11)
- [ ] Fit: rovina A pár 3 s modelem 735 mm selhal (žádný bod do 5 mm)
- [ ] Při dalším měření: hloubka kamer na známé délce (deska v několika vzdálenostech), změřit vzdálenost kamer
- [ ] Spojený fit a srovnání kříž vs. rovina vyhodnotit až po vyřešení nesrovnalosti
- [ ] Fit: zabránit ujetí podél délky (rovina A pár 5, rovina B pár 4) a kontrolovat počet bodů
- [x] Připravené tři pipeline pro dvě pevné kamery (2026-12-11): `p1_viditelnost.py`, `p2_kalibrace.py`, `p3_mereni.py`; kalibrace deskou A3 (výchozí), A4 jako záloha `--board A4`; ověřeno jen simulací
- [ ] **Teď: od znova** (postup v [HANDOFF.md](HANDOFF.md) oddíl 4): nejdřív kalibrace p2 deskou ChArUco, pak p1 a p3 pro jednotlivé varianty
- [x] p3: kontrola pohybu kamer snímá s expozicí a gainem referenčního snímku z p2 (2026-12-11, na kamerách neověřeno)
- [x] Otáčení bloku na stoličce (série po 10° a video): úhel z fitu proti desce σ 0,07° (LOG.md 2026-12-13)
- [ ] **Ruční anotace polohy bloku (uživatel 2026-12-13):** `vystupy/anotace/index.html`, naklikat rohy na 13 jasných párech série a 7 snímcích videa, pak `anotace.py porovnej` → systematická chyba fitu proti obrazu (nezávislé na hloubce z teček)
- [ ] Podélná chyba polohy bloku ±2,7 mm podle strany natočení: ověřit měřítko hloubky (deska v několika vzdálenostech, metrem změřená délka)
- [ ] Synchronizace projektorů / kamer: druhý vzor je vidět jen při vhodném časovém posunu kamer; hlídat posun při snímání nebo kamery synchronizovat (LOG.md 2026-12-11). **Teď softwarově (uživatel 2026-12-14):** `tools/sync_kamer.py` – změřit posun A–B, jeho drift, viditelnost druhého vzoru podle posunu a s `emitter_always_on`, a nastavení posunu restartem kamery B. Pro živý obraz jde i o současnost snímků: při pohybu na pásu (0,5 m/s) dělá 16 ms rozdílu 8 mm.
  - [x] Změřeno 2026-12-14 (LOG): `emitter_always_on` řeší viditelnost obou vzorů; posun po restartu náhodný, drift −0,064 ms/min, restart B ~6 s.
  - [x] **Metadata kamery A na notebooku** zaregistrována 2026-12-14: obě kamery `global_time`, posun nastaven restartem B na −0,5 ms za 6 s (LOG).
  - [x] `sync_kamer.py posun` a `drift` s hardwarovými časy (2026-12-14): posun ~0 = oba vzory i bez `always_on`, drift −0,115 ms/min, teplota v SDK nedostupná
  - [x] Nastavení posunu do snímacích skriptů (2026-12-14): `capture_2cam.open_pair` → `nastav_posun` (`--sync-pasmo`, výchozí 0,2; `vyp`), posun u každého páru (`posun_ms`) i ve videu p5. Ověřeno 2026-12-14 (`captures/20261214_164747_sync_overeni`: 6 pokusů / 19 s, posun +1,0 ms, 30/30 párů oba vzory).
  - [ ] Po příštím měření `sync_kamer.py vzory <složka>`: kolik párů vidí jen jeden vzor (uživatel 2026-12-14: `always_on` vypnutý, poznat z dat)
  - [ ] Nastavení a hlídání posunu do živého zdroje teček pro lokalizátor (drift ~0,1 ms/min → znovu nastavit při |posun| > 2 ms)
  - [x] `emitter_always_on`: uživatel 2026-12-14 – nechat vypnutý (skripty ho při spuštění nastaví na 0), dopad poznat z dat.
- [ ] Vyříznutí betonu ve 3D podle desky a podlahy + fit převést do `tools/experimental/` (zatím jednorázový výpočet)
- [ ] Fit stojícího bloku (`fit_stl.py` počítá s vodorovnou délkou)
- [ ] **Porovnání uspořádání (uživatel 2026-12-11):** kamery vedle sebe / proti sobě v linii / do kříže, každé s blokem nastojato i naležato = 6 variant. Pro každou p1 (expozice × AB/A/B), v `--note` název varianty. Po každé změně kamer nová kalibrace p2 (otočení bloku ji nevyžaduje). Tečky jen na betonu: `tools/experimental/beton_tecky.py` (nastojato `--thickness 735`). Hotovo: vedle sebe naležato.
- [ ] Test rušení projektorů: obě svítí / jen A / jen B / střídání po snímcích, stejná scéna, 10 párů od každé varianty (dělá `p3_mereni.py`, střídání s `--interleave`). Očekávání: při současném svícení víc teček a možná víc chybných spárování; měřítko = počet teček na objektu, podíl skokanů (`fit_jitter3d.py`), opakovatelnost fitu.
- [x] Snímací skript `tools/capture_2cam.py` (stavy emitorů AB/A/B/0, série nebo střídání, náhled). Bez kamer na serveru neověřen, ověří se u sestavy
- [x] Tiskový soubor ChArUco: `tools/make_charuco.py` → `vystupy/kalibrace/charuco_11x8_32mm_A3.pdf` (detekce na vygenerovaném obrázku ověřena)
- [x] ChArUco vytištěno na A3 a zkontrolováno (2026-12-03): první tisk se zmenšil na ~96 % (přizpůsobení stránce), nový tisk na 100 % sedí
- [x] Kalibrační skript (poloha kamery B vůči A): `tools/experimental/calib_pair.py`, jen rohy šachovnice
- [x] Fit jednoho modelu na spojená mračna obou kamer: `tools/experimental/fit_2cam.py` (výsledek čeká na nesrovnalost výše)
- [x] 3D model skutečného odlitku (uživatel, 2026-12-11) → `mesh_v2026.stl`, porovnán se STL z návrhu (SHRNUTI.md)
- [ ] Výstup fitu: střed díry pro šroub v souřadnicích sestavy; mapa odchylek tvaru odlitku od skenu.

### Detekce a fit bloku v živém obrazu (od 2026-12-14)
Pojmy v [CONTEXT.md](../CONTEXT.md). Rozhodnutí v PLAN.md oddíl 8 (2026-12-14). Lokalizátor `tools/experimental/lokalizator.py`, vyhodnocení `tools/experimental/detekce_live.py`, úkoly v `.scratch/detekce-live/issues/`.
- [x] Povodí konvergence fitu (úkol 01, LOG.md 2026-12-14): jeden start ≥ 95 % do 30 mm a 5° (podél délky 50 mm); více startů vybírat podle počtu bodů do 5 mm
- [x] Nesrovnalost pro uživatele: fit bez desky z jednoho páru je od reference série při −60° až 1,40° i z ideálního startu; tolerance 1° proti referenci série je tam nedosažitelná. Rozhodnout, zda reference = průměr párů, nebo tolerance větší → **Rozhodnuto (uživatel 2026-12-14, PLAN oddíl 8):** na sérii se úspěch počítá proti fitu bez desky ze startu v referenci, rozdíl od reference série se vypisuje vedle.
- [x] Detekce na 13 polohách série (úkol 02, LOG.md 2026-12-14): 130 z 130 párů do 5 mm / 1° od fitu bez desky, žádná falešná poloha, 2–7 s na detekci (1 jádro). Pevné parametry `DET` v nástroji; falešné polohy na kulatém stole vyřadila až kontrola rozporu (body vedle horní plochy, před a za modelem)
- [x] Sledování a přehrání videa z 2026-12-11 (úkol 03, LOG.md 2026-12-14): proti fitu bez desky (rozhodnutí uživatele) 1030 z 1030, 0 falešných poloh; proti dosavadnímu fitu 1027 z 1030 (99,7 %); jedna detekce (snímek 0), pak sledování bez ztráty; sledování 0,23 s na snímek (medián, 1 jádro), detekce 3,2 s. Parametry `SLED` v nástroji; ve sledování se nepočítají body před modelem (ruce)
- [x] Nesrovnalost pro uživatele: 3 snímky videa (176, 180, 288) jsou od dosavadního fitu 1,04–1,25°, ale od fitu bez desky ze startu v referenci ≤ 0,06°; špičky jsou v referenci (fit s deskou). Rozhodnout, zda na videu počítat úspěch proti fitu bez desky jako u série → **Rozhodnuto (uživatel 2026-12-14, PLAN oddíl 8):** ano; přepočet 1030 / 1030, 0 falešných poloh, 176, 180, 288 = výkyv reference (LOG.md 2026-12-14, refaktor)
- [x] Code review `detekce-live` (LOG.md 2026-12-14, refaktor): lokalizátor v samostatném modulu `tools/experimental/lokalizator.py` (hranice jen `lokalizuj`), výstupy do časových složek `vystupy/<čas>_detekce_live_<režim>/`, sdílené načtení kalibrace a geometrie kamer v `tools/common.py`, nový režim `obrazky` (obrázky z uloženého výsledku). Série, video a „blok tu není“ přepočítané se stejnými polohami
- [x] Baseline: sledování (úkol 03) a „blok tu není“ (úkol 04) hotové; deska ChArUco zakázaná. Pozor: cesta „ztráta sledování → detekce“ se na videu neověřila (blok vidět stále)
- [x] Vyhodnocení proti dosavadnímu fitu: do 5 mm a 1° (modulo 180°), cíl ≥ 99 % snímků, žádná falešná poloha; čas na snímek jen informativně (série úkol 02, video úkol 03; obojí podle rozhodnutí uživatele proti fitu bez desky ze startu v dosavadní poloze: série 130 / 130, video 1030 / 1030, 0 falešných poloh)
- [x] Ověřit „blok tu není“ (úkol 04, LOG.md 2026-12-14): snímky bez bloku se stejnou polohou kamer nejsou, body bloku uměle odebrané → 0 falešných poloh z 364 (série 130 + video 52, dvě šíře odebrání). Rezerva kontroly rozporu proti stolu 84 vs. práh 65
- [ ] Nesrovnalost pro uživatele (úkol 04): při částečně odebraném bloku (jen horní plocha, chybějící boky nebo část délky) vrací detekce polohu posunutou o 5–20 mm, u chybějící části délky až 75 mm. Navrženo: kontrola určenosti polohy před vrácením výsledku a test na skutečně zakrytém bloku
- [ ] Spustit na živých kamerách na notebooku (až uživatel řekne, že jsme ready)

## Připomínat uživateli (až bude detekce z obou kamer spolehlivá)
- **Detekce a fit z jediné kamery** (záloha při zakrytí jedné kamery). Uživatel 2026-12-14: řešit až po spolehlivé detekci z obou kamer; agent má připomenout.
- **Hardwarová synchronizace kamer** (kabel mezi synchronizačními konektory, `inter_cam_sync_mode` master/slave). Uživatel 2026-12-14: něco k tomu u D457 viděl, kabel nemá, a neví, jestli to půjde použít na lince. Nejdřív ověřit softwarové řešení (`sync_kamer.py`); agent má připomenout po jeho vyhodnocení, hlavně když softwarově nepůjde zajistit současnost snímků pro pohyb.
- **Hustá hloubka pro detekci** (hloubka pro každý pixel ze stereo párování, např. StereoSGBM, nebo hloubka přímo z kamery): baseline je jen na tečkách (uživatel 2026-12-14). Rozhodnout později, jestli stojí za implementaci. Uživatel se obává výkonu (výpočet pro ~1 milion pixelů na kameru a snímek).
- **Výkon:** když nebudeme stíhat, zkusit nižší fps; 30 fps je podle uživatele zbytečně moc. Řešit až v případě potřeby.

## Potom (neřešit teď)
- Externí pár ze dvou D457 + ChArUco kalibrace (fáze 2)
- Simulace a fit STL (fáze 3a), může běžet souběžně

## Otevřené otázky
- Je W49 v místech hmoždinek souměrný, takže stačí poloha až na otočení o 180°? (uživatel zatím neví)
- Výška kamer nad objektem v prvním setupu? (Model rámu v `media/ram.png` ukazuje ~1,46 m, plán počítá s 1,5–1,7 m na lince.)
