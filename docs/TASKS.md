# Úkoly

Krátkodobý pracovní seznam. Dlouhodobý plán je v [PLAN.md](PLAN.md), výsledky jdou do [LOG.md](LOG.md). Hotové úkoly po zapsání do LOG.md odsud mazat. Kód se synchronizuje přes git mezi serverem a notebookem (později možná Jetson); data (`captures/`, STL, média, modely) v gitu nejsou a přenášejí se zvlášť.

## Otevřené teď

### Detekce a fit bloku v živém obrazu (od 2026-12-14)
Pojmy v [CONTEXT.md](../CONTEXT.md), rozhodnutí v PLAN.md oddíl 8 (2026-12-14). Lokalizátor `tools/experimental/lokalizator.py`, vyhodnocení na záznamu `tools/experimental/detekce_live.py` (série 130/130, video 1030/1030, 0 falešných poloh; LOG.md 2026-12-14), úkoly v `.scratch/detekce-live/issues/`.
- [ ] **Další cíl: živý běh na notebooku** (spec `.scratch/zivy-beh/spec.md`): kalibrace p2 a čtyřdílný test hotové 2026-12-14 (LOG.md), 0 falešných poloh. Zbývá: část 4 znovu s vrácením bloku, případně část 3 s dlaní na bocích. Postup pro notebook je v HANDOFF.md (oddíl „Živý běh lokalizátoru na notebooku“).
  - Hotovo (úkol 02): zdroj okamžiků z přehrání a vyhodnocení `tools/experimental/prehrani.py`, tvar uloženého živého běhu v `docs/DATA.md` (zápis `ZapisBehu` v `tools/okamziky.py`). Video z 2026-12-11 přes nový zdroj: 1030/1030, 0 falešných (LOG.md 2026-12-14).
  - Falešná poloha u živého běhu: spec chce porovnání s fitem z nezávislého startu. Fit (b) z videa 2026-12-11 (fit bez desky, `lokalizator.fit_ze_startu`) běží i bez desky, ale start bral z fitu s deskou ChArUco na stoličce (`otaceni_video.json`); živý běh desku nemá a kamery se pohnuly, start z výsledku lokalizátoru nebo z předchozího okamžiku je totéž co sledování. `prehrani.py` proto u živého běhu porovnává jen se samostatnou detekcí bez paměti (stejný detektor: odhalí falešnou polohu ze sledování, ne chybu detekce). Nezávislá reference by byla ruční anotace rohů bloku (`anotace.py`, rozšířit na živý běh) na vybraných okamžicích jako start (b); rozhodnout podle výsledku úkolu 04 (hlavně část 3, ruka přes blok).
  - Hotovo (úkol 03): nástroj `tools/zivy_beh.py`. Na serveru ověřený s napodobenými kamerami: časy, posun, zahazování starších snímků, ukládání, přehrání 30/30 se shodnými polohami (LOG.md 2026-12-14). Na kamerách neověřeno: krátký zkušební běh u sestavy a přehrání na serveru.
- [ ] Hlídání posunu kamer během dlouhého běhu (drift ~0,1 ms/min). Živý běh teď posun nastaví po spuštění a během běhu jen varuje a zapisuje; automatické nastavování během běhu je mimo rozsah (spec)
- [ ] Výkon živého běhu: tečky A a B trvají 2,6 s na okamžik (jedno vlákno, server), celkem ~0,25 okamžiku za sekundu. Výkon se teď neřeší (spec); levná možnost je počítat tečky A a B souběžně
- [ ] Nesrovnalost (úkol 04): při částečně odebraném bloku (jen horní plocha, chybějící boky nebo část délky) vrací detekce polohu posunutou o 5–20 mm, u chybějící části délky až 75 mm. Navrženo: kontrola určenosti polohy před vrácením výsledku a test na skutečně zakrytém bloku
- [ ] Nezkoušeno na živém obrazu: cesta „ztráta sledování → nová detekce“ (ve videu byl blok vidět stále). V napodobeném živém běhu z videa (velké skoky mezi okamžiky) 7 ztrát a po každé hned správná nová detekce. Odebrání bloku ověří úkol 04, část 4
- [ ] Nesrovnalost (napodobený živý běh, LOG.md 2026-12-14): **sledování přijalo falešnou polohu** po skoku ~100 snímků videa (~11° otočení mezi okamžiky): okamžik 23 je 10,5 mm / 2,9° od fitu videa s deskou (bodu 231, 90,9 % do 5 mm, kritérium ztráty ho propustilo). Další okamžik je zase správně. Na živém obrazu s pomalým otáčením se to asi nestane. Kdyby se to objevilo v úkolu 04, část 2, zpřísnit kritérium ztráty (např. počet bodů proti minulému okamžiku)

### Synchronizace kamer (softwarově, od 2026-12-14)
Snímací skripty po spuštění nastaví posun B−A do 0–2 ms (`--sync-pasmo`) a ukládají posun u každého páru; `emitter_always_on` vypnutý (LOG.md 2026-12-14, ověřeno 30/30 párů oba vzory).
- [x] Po příštím měření `sync_kamer.py vzory <složka>` (2026-12-14 živé běhy: části 1–3 oba vzory u všech okamžiků, část 4 částečně u 7/25): kolik párů vidí jen jeden vzor (uživatel 2026-12-14: `always_on` vypnutý, poznat z dat)

### Přesnost polohy
- [ ] Podélná chyba polohy bloku ±2,7 mm podle strany natočení: ověřit měřítko hloubky (deska v několika vzdálenostech, metrem změřená délka a vzdálenost kamer)
- [ ] Ruční anotace polohy bloku (`vystupy/anotace/index.html`, `anotace.py porovnej`): hotové 2 snímky (0° a −62°), reference pro přesnost fitu; rozšířit na další snímky série a videa, až bude potřeba
- [ ] Rozdíl kalibrace z bloku a z desky (2026-12-03 ~1,4°) a měřítko ~0,5 %: na datech s přesným modelem se rozdíl polohy z A a z B mění s úhlem (LOG.md 2026-12-13), kalibraci se nepřipisuje; uzavřít po ověření měřítka hloubky

- [ ] Nesrovnalost (úkol 04, část 4, LOG.md 2026-12-14): nastavení posunu nevyšlo (20 restartů, +11,1 ms) a živý běh přesto pokračoval; v běhu změřeno +2,9 ms. Prověřit, proč se liší, a jestli má běh při neúspěšném nastavení skončit nebo jen varovat.
- [ ] Přehrát živé běhy 2026-12-14 s modelem `mesh_v2026_1k` (poloha, kvalita, čas proti plnému modelu; uživatel 2026-12-14).

## Připomínat uživateli (až bude detekce z obou kamer spolehlivá)
- **Detekce a fit z jediné kamery** (záloha při zakrytí jedné kamery). Uživatel 2026-12-14: řešit až po spolehlivé detekci z obou kamer; agent má připomenout.
- **Hardwarová synchronizace kamer** (kabel mezi synchronizačními konektory, `inter_cam_sync_mode` master/slave, firmware volbu nabízí). Uživatel 2026-12-14: něco k tomu u D457 viděl, kabel nemá, a neví, jestli to půjde použít na lince. Softwarová synchronizace ověřena (LOG.md 2026-12-14); hardwarová zůstává připomínkou.
- **Hustá hloubka pro detekci** (hloubka pro každý pixel ze stereo párování, např. StereoSGBM, nebo hloubka přímo z kamery): baseline je jen na tečkách (uživatel 2026-12-14). Rozhodnout později, jestli stojí za implementaci. Uživatel se obává výkonu (výpočet pro ~1 milion pixelů na kameru a snímek).
- **Provoz na několik hodin: ujíždění posunu kamer** (~0,1 ms/min, celou periodou za ~5 h). Možnosti: `emitter_always_on` (oba vzory bez ohledu na posun; teplotu projektoru D457 nehlásí), nastavení posunu v mezeře mezi pražci, hardwarová synchronizace. Uživatel 2026-12-14: na krátkých testech neřešit, připomenout.
- **Konečná poloha kamer na lince a virtuální okno pro hledání pražce** (uživatel 2026-12-14: později).
- **Výkon:** když nebudeme stíhat, zkusit nižší fps; 30 fps je podle uživatele zbytečně moc. Řešit až v případě potřeby.

## Potom (neřešit teď)
- **Porovnání uspořádání (uživatel 2026-12-11):** kamery vedle sebe / proti sobě v linii / do kříže, každé s blokem nastojato i naležato = 6 variant. Pro každou p1 (expozice × AB/A/B), v `--note` název varianty; po každé změně kamer nová kalibrace p2. Hotovo: vedle sebe naležato. Nastojato potřebuje fit stojícího bloku (lokalizátor počítá s ležícím)
- Test rušení projektorů: obě svítí / jen A / jen B / střídání po snímcích, stejná scéna, 10 párů od každé varianty (`p3_mereni.py`, `--interleave`); měřítko = počet teček na objektu, podíl skokanů, opakovatelnost fitu
- Výstup fitu: střed díry pro šroub v souřadnicích sestavy; mapa odchylek tvaru odlitku od skenu
- Měřicí setup (fáze 0): referenční značky, dorazy, uchycení kamer podle PLAN.md
- 3D body (`dots3d.py`): odfiltrovat chybná spárování (~2 %), zrychlit zpřesnění (1,4 s), zpřesnění disparity se sklonem plochy, okno 41 px na hranách, ověřeně rovná deska (oddělit tvar zdi od systematiky kamery)
- Y16 (1280×800 @ 15/25): nerektifikovaný? Až bude potřeba vlastní kalibrace
- Simulace a fit STL v geometrii linky (fáze 3a)

## Otevřené otázky
- Je W49 v místech hmoždinek souměrný, takže stačí poloha až na otočení o 180°? (uživatel zatím neví)
- Výška kamer nad objektem v prvním setupu? (Model rámu v `media/ram.png` ukazuje ~1,46 m, plán počítá s 1,5–1,7 m na lince.)

## Archiv (zastaralé, neřešit)
Hotové úkoly jsou smazané podle pravidla nahoře (výsledky v LOG.md, historie v gitu). Tady jen otevřené body, které ztratily smysl:
- První commit a push, klon a prostředí na notebooku – hotovo (repozitář `VachuVac/Stereo_Camera_Detection`, notebook snímá)
- Metadata snímků na Windows – hotovo 2026-12-14 (obě kamery `global_time`)
- SGBM jako alternativa husté mračna – duplicita připomínky „Hustá hloubka“
- Delší série 30 párů pro slučování 1/2/3/5 snímků – z doby jedné kamery, po opravě středu tečky přínos sporný
- Dvě kamery „uspořádání B, pak A“ – nahrazeno pevnou dvojicí kamer s kalibrací deskou (2026-12-11)
- Robustní počáteční poloha a zrychlení fitu `fit_stl.py` (26 startů, 25–50 s) – nahrazeno detekcí v lokalizátoru (fit 0,2 s, detekce 2–7 s)
- Vyříznutí betonu podle desky a podlahy – deska je pro detekci zakázaná, nahrazeno detekcí z teček
- Fit roviny A pár 3, ujetí podél délky (rovina A pár 5, B pár 4), spojený fit kříž vs. rovina – data z 2026-12-03 se podle uživatele nepřepočítávají (2026-12-11); fit má pojistku proti ujetí podél délky
- „Od znova: kalibrace p2, pak p1 a p3“ – kalibrace a otáčení bloku hotové 2026-12-11; další kalibrace patří k dalšímu měření
