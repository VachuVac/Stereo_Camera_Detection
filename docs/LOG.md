# Deník experimentu

Plán: [PLAN.md](PLAN.md). Nejnovější záznam nahoře.

Šablona záznamu:

```
## YYYY-MM-DD – <fáze> – <název testu>
- Sestava: Z, úhel/základna, emitory, formát, expozice, počet snímků
- Data: captures/<složka>
- Očekávání: (z plánu nebo simulace)
- Výsledek: (čísla)
- Hodnocení: (splněno / nesplněno / nejasné, proč)
- Další krok:
- Rozhodnutí uživatele:
```

---

## 2026-12-14 – Kalibrace – srovnání všech kalibrací ChArUco (na žádost uživatele)
- Data: přepočet kalibrace z 2026-12-11 16:02 (kamery ~938 mm) z jasných párů `captures/20261211_160316_otaceni_0` a `captures/20261211_160240_otaceni_0` (`tools/experimental/calib_pair.py`, 1 poloha desky) → `vystupy/20261214_214346_kalibrace_historie/`. Ostatní čísla z uložených `results/calib_pair*.json`.
- Výsledek:

  | Kalibrace | Kamery | Poloh desky | Reprojekce | Měřítko desky | Kontrola opakovatelnosti |
  |---|---|---|---|---|---|
  | 2026-12-03 kříž | proti sobě, 1471 mm, 177,9° | 1 | L 0,14–0,18 px, L+P 0,26–0,30 px | 1,0068 / 1,0082 (A / B) | – |
  | 2026-12-03 rovina | proti sobě, 1465 mm, 175,7° | 2 | L+P 0,25–0,29 px | 1,007–1,009 | polohy desky ±1,2 mm, ±0,06° |
  | 2026-12-11 16:02 | vedle sebe, 938,1 mm, 40,7° | 1 (2 snímky) | L+P 0,31–0,39 px | 1,0070–1,0086 | 2 snímky: 938,1 mm oba, t do 0,3 mm |
  | 2026-12-11 16:32 (série) | vedle sebe, 641,7 mm, 41,03° | 5 | 0,327 px | 1,0077 (společný fit) | – |
  | 2026-12-14 (p2) | vedle sebe, 640,5 mm, 41,01° | 11 | 0,309 px | 1,0058 (společný fit) | liché/sudé 0,25 mm, 0,068° |

- Hodnocení: měřítko desky vychází 1,006–1,009 ve všech uspořádáních, u obou kamer a při vzdálenosti desky 800–1200 mm. Stálý faktor nezávislý na kameře a vzdálenosti ukazuje spíš na tisk desky (pole ~32,2 mm místo 32,0) než na hloubku kamer. Rozhodne změření 10 polí pravítkem (320 mm, nebo ~322 mm). Jen 2026-12-14 má dost poloh na kontrolu opakovatelnosti.
- Další krok: uživatel změří desku.
- Rozhodnutí uživatele:

---

## 2026-12-14 – Živý běh – kalibrace p2 a čtyřdílný test u sestavy (úkol 04)
- Sestava: kamery vedle sebe jako 2026-12-11, blok naležato na stoličce, emitory AB, IR Y8 1280 × 800, 30 FPS, 12 ms, gain 16, 360 mW, `emitter_always_on` 0. Nástroj `tools/zivy_beh.py`, model `mesh_v2026_osy.stl`, každá část ~60 s.
- Data:
  - Kalibrace `captures/20261214_181409_kalibrace` (11 poloh desky): reprojekce 0,309 px, liché/sudé 0,25 mm / 0,068°, vzdálenost kamer 640,5 mm, úhel 41,01°, měřítko desky 1,0058, **V PORADKU**. Proti 2026-12-11 (640,7–642,1 mm, 40,96–41,04°) se kamery skoro nepohnuly.
  - Běhy `captures/20261214_182127_live_1_stoji`, `…_182535_live_2_otaceni`, `…_182803_live_3_ruka`, `…_183005_live_3_ruka_2`, `…_183257_live_4_pryc`.
  - Přehrání (samostatná detekce na každém okamžiku) `vystupy/20261214_18373*_prehrani_20261214_*_live_*/` (`prehrani.md`, obrázky prohlédnuté).
- Očekávání: (1) poloha stabilní ~1 mm a 0,2°, jen sledování; (2) sledování blok neztratí; (3) správná poloha nebo „blok tu není“, falešná poloha je nález; (4) „blok tu není“ do několika okamžiků, po vrácení nová detekce.
- Výsledek:
  - **Všechny běhy: přehrání na serveru = živý výsledek** (22, 25, 22, 22, 25 okamžiků, max rozdíl 0,000 mm / 0,000°, stejný druh). 0,35–0,41 okamžiku za sekundu, lokalizace medián 0,13–0,16 s, tečky 1,5–2,2 s.
  - **1 stojí:** 22/22 nalezeno, 1 detekce + 21 sledování. Rozptyl středu RMS 0,51 mm (max 1,25 mm, rozsah xyz 1,8 / 0,8 / 0,5 mm), natočení RMS 0,28° (max 0,55°). Samostatná detekce souhlasí 22/22.
  - **2 otáčení:** 25/25 nalezeno, 1 detekce + 24 sledování, 0 ztrát, natočení až ~50° od začátku. Samostatná detekce souhlasí 25/25.
  - **3 ruka (2 běhy):** falešná poloha **0**. Uživatel blok místo dlaní objímal (předklon, obě paže přes blok, pak držel konce). Sledování drželo správnou polohu i pod rukama (obrázky 3_ruka 12, 3_ruka_2 18), samostatná detekce bez paměti tam blok většinou nenašla. Při objetí celým tělem „blok tu není“ (3_ruka 16–21, 3_ruka_2 8–9). Ve 3_ruka_2 po uvolnění **nová detekce správně** (okamžik 10, shoda se samostatnou detekcí 0,0 mm). Ve 3_ruka 21 blok drží ruce za konce a detekce ho odmítla (343 bodů, 87,8 % do 5 mm), tedy opatrná, ne falešná. 3_ruka_2 okamžik 4: samostatná detekce 745 mm jinde, sledování na obrázku sedí (chyba samostatné detekce).
  - **4 pryč:** blok byl ze stoličky pryč po celý běh: 25/25 „blok tu není“, 0 falešných. Vrácení bloku v záznamu není.
  - Posun kamer: části 1–3 v pásmu (−1,8 až +1,4 ms), `vzory` oba u všech okamžiků. **Část 4: nastavení posunu nevyšlo** (20 restartů B, 69 s, konec na +11,1 ms, `v_pasmu` false) a běh přesto pokračoval; u okamžiků pak změřeno +2,8 až +3,1 ms (mimo pásmo 25×, vzory oba 18, částečně 7). Rozdíl 11,1 ms při nastavení proti 2,9 ms v běhu je nevysvětlený.
- Hodnocení:
  - (1) poloha splněno (0,5 mm RMS), natočení 0,28° RMS mírně nad očekáváním 0,2°.
  - (2) splněno.
  - (3) splněno, žádná falešná poloha; scénář se ale lišil (objetí, ne dlaň na bocích), takže jednotlivé boky a horní plocha samostatně ověřené nejsou.
  - (4) „blok tu není“ splněno, vrácení bloku neověřeno v části 4. Cesta „ztráta → nová detekce“ je ale ověřená ve 3_ruka_2.
  - Nesrovnalost: běh pokračuje i po neúspěšném nastavení posunu, a rozdíl mezi posunem při nastavení a v běhu.
- Další krok: návrh uživateli: zopakovat část 4 s vrácením bloku (a případně část 3 s dlaní na bocích); prověřit nastavení posunu v části 4; přehrát běhy s modelem `mesh_v2026_1k` (rychlost, uživatel 2026-12-14).
- Rozhodnutí uživatele:

---

## 2026-12-14 – Živý běh – nástroj pro notebook, ověření s napodobenými kamerami (úkol 03)
- Kód: `tools/zivy_beh.py`. Kalibrace A–B z nejnovější p2 (`captures/*_kalibrace/results/calib_pair.json`). Když chybí, nepovedla se nebo `v_poradku` není true, běh nezačne; starší kalibrace se nepoužije. Role kamer se berou z kalibrace. Kamery spouští `capture_2cam.open_pair` (`global_time`, `emitter_always_on` = 0, nastavení posunu do `--sync-pasmo`). Smyčka: poslední současný pár (fronta se vyprázdní, kamera o snímek pozadu počká na další) → `tecky_z_paru` A a B (float32 jako v uložených tečkách) → lokalizátor beze změny → `ZapisBehu` → náhled. Posun mimo pásmo jen varuje a zapíše `posun_mimo_pasmo`. Výpočet běží ve vlákně a okno se mezitím obsluhuje. Nový záznam kamer `capture_2cam.meta_kamer` sdílí `Session` i živý běh. Testy `tests/test_zivy_beh.py` (11), celkem 24 testů prošlo.
- Ověření na serveru bez kamer: `--simulace` = napodobené kamery přehrávají IR snímky videa 2026-12-11 v reálném čase (30 FPS, B posunutá o zadaný posun), kalibrace ze série (`--kalibrace-serie`). Příkaz: `python tools/zivy_beh.py --nazev overeni --data F:/beton_snimani --simulace F:/beton_snimani/captures/20261211_170505_video_otaceni --kalibrace-serie --max-okamziku 30 --bez-nahledu`.
- Data: `vystupy/20261214_173751_live_sim_overeni/` (30 okamžiků, posun +1 ms), `vystupy/20261214_174314_live_sim_overeni_mimo_pasmo/` (6 okamžiků, posun +5 ms, s náhledem). Přehrání `vystupy/20261214_174005_prehrani_20261214_173751_live_sim_overeni/`. Napodobený běh není měření, proto je ve `vystupy/`.
- Očekávání: přehrání dá stejné polohy jako živý běh; posun u každého okamžiku = nastavený; při pomalém výpočtu se starší snímky zahodí a pár zůstane současný; posun mimo pásmo jen varuje.
- Výsledek:
  - **Přehrání 30/30 shodných poloh (max 0,000 mm / 0,000°)**, stejný druh u všech.
  - Posun +1,00 ms u všech 30 okamžiků, mimo pásmo 0. Při +5 ms varování a `posun_mimo_pasmo` u 6/6 okamžiků, běh pokračoval.
  - Zahozeno 85–232 snímků mezi okamžiky (medián 96). Čísla snímků A = B ve všech okamžicích, tedy pár je současný. První verze párovala nesoučasné snímky, když čtení obrazu trvalo déle než perioda (napodobená kamera čte PNG). Opraveno (obrazy se čtou až po spárování, `par_nesoucasny_ms` hlídá nezabalený rozdíl) a pokryto testem.
  - Časy (server, 1 vlákno): tečky A + B 2,4–3,1 s, sledování medián 0,21 s, detekce 2–6 s, celkem **0,25 okamžiku za sekundu**.
  - Lokalizátor: 30 nalezeno, 8 detekcí, 22 sledování, 7 ztrát. Video se otáčí ~3,5°/s, mezi okamžiky je tedy ~14°. Proti fitu videa s deskou (`otaceni_video.json`, stejný snímek): 29/30 do 5 mm a 1°, všech 8 detekcí správně. **Okamžik 23 (sledování) je falešná poloha: 10,5 mm / 2,9° od reference** (bodu 231, 90,9 % do 5 mm). Samostatná detekce na témže okamžiku je 0,9 mm / 0,19° od reference a `prehrani.py` okamžik označil jako podezřelý. Další okamžik je zase správně.
  - Náhled (obrys modelu, druh, kvalita, posun, okamžiky/s) prohlédnut na vykresleném okamžiku: obrys sedí na bloku v A i B.
- Hodnocení: **nástroj splňuje ověření bez kamer** (časy, posun, ukládání, přehrání se stejnými polohami). Nesrovnalost: sledování po velkém skoku přijalo falešnou polohu. Na živém obrazu s pomalým otáčením by skoky měly být malé; ukáže úkol 04, část 2 (otáčet pomalu, ~1°/s).
- Neověřeno: skutečné kamery (`KameraRS` jen s napodobenou pipeline), okno na notebooku. `sync_kamer.py vzory` umí jen měření se snímky v `meta.json`; u živého běhu jsou vzory v `prehrani.md`.
- Další krok: kalibrace p2 a krátký zkušební běh na notebooku podle HANDOFF.md, pak přehrání na serveru a úkol 04.

---

## 2026-12-14 – Živý běh – zdroj okamžiků z přehrání, přehrání videa z 2026-12-11 (úkol 02)
- Kód: `tools/okamziky.py` (zdroj okamžiků: `prehrani(slozka)` pro uložený živý běh i video z 2026-12-11; `ZapisBehu` = zápis živého běhu pro úkol 03), vyhodnocení `tools/experimental/prehrani.py`, testy `tests/` (`BETON_DATA=F:/beton_snimani python -m pytest tests -q`, 8 testů; pytest doplněn do `environment.yml`). Tvar uloženého živého běhu v `docs/DATA.md` (oddíl Živý běh): `meta.json` s `sync`, `kalibrace`, `lokalizator`; IR snímky, `tecky_<index>.npz`, `okamziky.jsonl` (řádek na okamžik: časy, posun, počty teček, výsledek lokalizátoru), `konec.json`. Lokalizátor, parametry a model `mesh_v2026_osy.stl` beze změny.
- Data: `captures/20261211_170505_video_otaceni` (1030 okamžiků = snímek A + snímek B nejbližším časem, tečky z `results/tecky.npz`), kalibrace `captures/20261211_163245_otaceni_0/results/otaceni.json`.
- Výstup: `vystupy/20261214_172204_prehrani_20261211_170505_video_otaceni/` (`prehrani.md`, `prehrani.json`, `prehrani.png`, `obrazky/`). Příkaz: `python tools/experimental/prehrani.py F:/beton_snimani/captures/20261211_170505_video_otaceni --porovnej F:/beton_snimani/vystupy/20261214_120138_detekce_live_video/video.json`.
- Očekávání: stejně jako dosavadní vyhodnocení (`vystupy/20261214_120138_detekce_live_video/`): 1030 / 1030 do 5 mm a 1° od (b), 0 falešných poloh.
- Výsledek: **1030 / 1030 proti (b), 0 falešných poloh, nenalezeno 0**; 1 detekce (okamžik 0), 1029× sledování, 0 ztrát. Polohy po okamžicích shodné s dosavadním přehráním 1030 / 1030 (max 0,001 mm / 0,000°). Výkyvy reference 176, 180, 288 jako dřív. Sledování medián 0,21 s, detekce 3,1 s, přehrání 219 s.
  - Nová nezávislá reference pro živé běhy (bez desky): **samostatná detekce** (lokalizátor bez paměti) na každém okamžiku: nalezla 1030, shoda s lokalizátorem 1029, proti (b) 1029. Jediný „podezřelý“ okamžik 38: lokalizátor je od (b) 0,00 mm / 0,00°, samostatná detekce 1,73 mm / 1,01° (těsně přes toleranci). Samostatná detekce končí v okamžicích 0–400 a 800–1030 ~1,5–2 mm a 0,2–0,8° od (b) (jiné lokální minimum, známé z úkolu 02). Pro živý běh je tedy neshoda se samostatnou detekcí jen podezření k prohlédnutí, ne důkaz falešné polohy.
  - Posun kamer −15,7 až −14,9 ms, „mimo pásmo“ všech 1030: video nemá hardwarové časy kamery A (LOG výše), skutečný posun ~0, oba vzory vidět (3D teček A 5091–5800, B 5534–6200). Rozptyl „ve stání“ se pro video nepočítá smysluplně (blok se otáčí), u živého běhu `--stani od:do`.
- Obrázky prohlédnuty (začátek 0, střed 515, konec 1029, nejhorší 553, podezřelý 38): obrys sedí na bloku v obou kamerách.
- Hodnocení: **splněno**, nový zdroj okamžiků dává totéž co dosavadní vyhodnocení. Napodobený živý běh (6 okamžiků videa zapsaných `ZapisBehu` s výsledky lokalizátoru) se v testu přehraje se shodnými polohami 6 / 6.
- Další krok: úkol 03 (živý běh na notebooku) ukládá přes `ZapisBehu`, krátký zkušební běh přehrát `prehrani.py`.

---

## 2026-12-14 – Synchronizace kamer – ověření nastavení posunu v `capture_2cam.py`
- Sestava: stejná (blok na stoličce), `python tools/capture_2cam.py --test sync_overeni --emitters AB -n 30`, 12 ms, gain 16, 360 mW, `emitter_always_on` = 0.
- Data: `captures/20261214_164747_sync_overeni`; vyhodnocení `results/vzory.json`, graf `vystupy/20261214_164747_sync_overeni/vzory.png`.
- Očekávání: posun v pásmu 0–2 ms, všech 30 párů „oba vzory“, tečky ~7900 (A) a ~8300 (B).
- Výsledek: nastavení 6 pokusů, 19,3 s (posuny −9,2, +11,8, +10,3, +4,3, −6,4, **+1,13 ms**), obě kamery `global_time`. Posun párů +0,99 až +1,08 ms. **30 z 30 párů vidí oba vzory**, tečky A 7928–8091 (medián 7997), B 8309–8468 (medián 8382).
- Hodnocení: **splněno**, nastavení posunu ve snímacích skriptech funguje na kamerách; bez `always_on` stejný počet teček jako při synchronizaci v testu.
- Další krok: u dalších měření (hlavně delších videí) sledovat `vzory`, a nastavení a hlídání posunu do živého zdroje teček.

---

## 2026-12-14 – Synchronizace kamer – nastavení posunu ve snímacích skriptech
- Rozhodnutí uživatele: `emitter_always_on` vypnutý, kolik snímků vidí jen jeden vzor poznat z dat; hardwarová synchronizace dál jen připomínka (PLAN oddíl 8).
- Kód: měření posunu v `tools/common.py` (`zmer_posun`, `posun_snimku`); `capture_2cam.open_pair` po spuštění volá `nastav_posun` (restart B, dokud |posun| není v `--sync-pasmo`, výchozí 0–2 ms, nejvýš 20 pokusů; při neúspěchu jen varuje), nastaví `global_time_enabled` = 1 a `emitter_always_on` = 0. Výsledek nastavení v `meta.json` (`sync`), posun každého uloženého páru (`posun_ms`), i ve videu p5. Platí pro p1–p5 i `capture_2cam.py`.
- Nový režim `sync_kamer.py vzory <složka>` (server): pro páry s emitory AB posun a počet teček, třídy podle posunu (≤ 3 ms oba vzory, 3–11 ms částečně, > 11 ms jen vlastní; hranice z `captures/20261214_162135_sync_posun`). Bez hardwarových časů třída „neznámé“.
- Ověřeno: na serveru jen bez kamer (načtení všech skriptů, `nastav_posun` s napodobenými kamerami, `vzory` na `captures/20261214_162135_sync_posun` a na videu 2026-12-11: video nemá hardwarové časy kamery A, třídy proto neznámé, tečky A medián 7696, B 8044 = oba vzory, posun tam byl skutečně ~0). Na kamerách neověřeno.

---

## 2026-12-14 – Synchronizace kamer – viditelnost vzorů a drift s hardwarovými časy, teploty
- Sestava: stejná, obě kamery `global_time` (metadata zapnutá).
- Data: `captures/20261214_162135_sync_posun` (12 restartů B), `captures/20261214_162419_sync_drift` (10 min), `captures/20261214_163500_sync_info`. Vyhodnocení `captures/20261214_162135_sync_posun/results/sync_posun.json`, graf `vystupy/20261214_162135_sync_posun/sync_posun.png`.
- Očekávání: při skutečném posunu ~0 vidí obě kamery oba vzory i bez `emitter_always_on` (předpověď z předchozího záznamu); drift ~−0,06 až −0,3 ms/min.
- Výsledek:
  - **Potvrzeno: při |posun| ≤ 2,6 ms jsou oba vzory vidět i bez `always_on`** (A 7870–7980, B 8260–8320 teček; s `always_on` 8090–8170 / 8440–8450). S rostoucím posunem tečky ubývají: 4–6 ms ~7200–7800, 6–9 ms ~6000–7000, 12–13 ms jen vlastní vzor (~5050 / 5100). S `always_on` 8030–8190 / 8390–8550 při každém posunu. Hypotéza o posunu ~16 ms v datech bez metadat tím potvrzena.
  - **Drift −0,115 ms/min** (10 min, 3,46 → 2,4 ms, plynule; první měření po startu je rozkmitané). Z pásma ±2 ms kolem nuly vyjde posun za ~35 min.
  - Posuny po restartech nebyly tentokrát rovnoměrně náhodné: −8,8, −12,9, −12,1, −6,3, −7,4, −6,5, −3,7, −1,7, +2,1, +2,6, +5,8, +9,1 ms (spíš postupně rostou o ~1,6 ms na restart; v prvním měření bez metadat náhodné). Nastavení pásma restartem to nebrání, jen počet pokusů není předvídatelný.
  - **Teploty: D457 přes SDK nenabízí žádnou teplotní ani bezpečnostní volbu** na žádném senzoru (A i B); jen `thermal_compensation` = 1 (zapnutá). Teplotu projektoru tedy číst nejde (proto prázdné `temperatures` ve všech datech).
- Hodnocení: **synchronizace softwarově stačí:** posun nastavený na ~0 dává současné snímky i oba vzory bez `always_on`; `always_on` přidá ~2 % teček a je odolný proti driftu. Drift vyžaduje hlídat posun a asi každých ~30 min (nebo při |posun| > 2 ms) B znovu nastavit (~6 s výpadek B na pokus).
- Další krok: nastavení posunu a jeho hlídání přenést do `tools/common.py` a snímacích skriptů / živého zdroje teček; rozhodnutí o `always_on` u uživatele (teplotu nelze hlídat).

---

## 2026-12-14 – Synchronizace kamer – metadata kamery A zapnutá, posun nastaven na −0,5 ms
- Sestava: stejná jako předchozí záznam; na notebooku zaregistrována metadata (`realsense_metadata_win10.ps1 -op install_all`, kamery znovu připojené).
- Data: `captures/20261214_161555_sync_info`, `captures/20261214_161741_sync_nastav`.
- Očekávání: A má `global_time` a `sensor_timestamp`; posun se dá restartem B dostat do 0–2 ms.
- Výsledek: **obě kamery `global_time`** a plná metadata. Rozptyl posunu klesl z 0,2–3 ms na **0,00–0,07 ms**. `nastav --pasmo 0,2`: 2 pokusy, 6,4 s, posun −0,45 ms; dalších 30 s −0,48 až −0,63 ms (drift ~−0,3 ms/min v tomto krátkém úseku, dřívější 5min měření −0,06 ms/min).
- Hodnocení: **splněno – snímky A a B jsou softwarově nastavitelné na současnost do ~0,5 ms** (pás 0,5 m/s → 0,25 mm). Zatím neověřeno, že při skutečném posunu ~0 jsou bez `emitter_always_on` vidět oba vzory (odhad ~16 ms z předchozího záznamu potvrdí `posun` s hardwarovými časy).
- Další krok: `sync_kamer.py posun -n 12` s hardwarovými časy (potvrdit vztah posun – viditelnost vzorů, a drift `drift` znovu); pak nastavení posunu a `emitter_always_on` přenést do snímacích skriptů (sdílená funkce v `tools/common.py`).

---

## 2026-12-14 – Synchronizace kamer softwarově – posun A–B, drift, `emitter_always_on`
- Sestava: jako 2026-12-11 (blok na stoličce, kamery A …751 a B …764 vedle sebe), notebook, IR Y8 1280×800 30 FPS, 12 ms, gain 16, 360 mW, `tools/sync_kamer.py`.
- Data: `captures/20261214_130245_sync_info`, `captures/20261214_130313_sync_posun` (12 restartů B, páry AB bez a s `emitter_always_on`, vlastní vzor A a B), `captures/20261214_130707_sync_drift` (5 min), `captures/20261214_131235_sync_nastav` (pásmo 0–2 ms). Vyhodnocení: `captures/20261214_130313_sync_posun/results/sync_posun.json`, graf `vystupy/20261214_130313_sync_posun/sync_posun.png`.
- Očekávání: posun po restartu náhodný; bez `always_on` druhý vzor jen při některých posunech, s ním vždy; drift malý; nastavení pásma 0–2 ms asi za 8 restartů.
- Výsledek:
  - **`emitter_always_on` = 1 (obě kamery ho umí, FW 5.17.3.10): oba vzory vidět při každém posunu**, tečky v levém IR A 8110–8230, B 8470–8620 (12 z 12). Bez něj při nevhodném posunu jen ~5100–5300 (= vlastní vzor 5034 / 5246), plný počet jen při |posun| ≥ 13 ms, mezi 7 a 13 ms přechod.
  - Posun po restartu B náhodný v celém rozsahu ±16,7 ms; jeden restart B trvá ~6 s (33 pokusů za 198 s, pásmo 0–2 ms trefil až 33. pokus, očekávání ~8).
  - **Drift posunu −0,064 ms/min** (5 min, rozsah 3,90–4,45 ms), tedy ~1 ms za 15 min. Po nastavení posun 30 s stál (1,34–1,59 ms).
  - **Nesrovnalost: kamera A nemá hardwarové časy.** `info`: A má doménu `system_time` a z metadat jen `backend_timestamp`, `time_of_arrival`; B má `global_time` a plná metadata (`sensor_timestamp`, `frame_emitter_mode` …). Na Windows nejsou pro A zaregistrovaná metadata (stejně i v datech 2026-12-11). Čas A je tedy příchod snímku do počítače, ne expozice: u B je příchod o ~50 ms po expozici. Naměřený posun je proto proti skutečnému posunut o ~50 ms mod 33,3 ≈ 16 ms (odhad, pokud má A stejné zpoždění jako B). Sedí to s viditelností vzorů: plný počet teček při naměřeném ±16 ms = skutečný posun ~0 (expozice se překrývají), jen vlastní vzor při naměřeném ~0 = skutečně ~16 ms (protifáze). Tím se vysvětluje i nález z 2026-12-11 („při |posunu| ≤ 5,4 ms druhý vzor není vidět“). Větší rozptyl některých měření (až 3,3 ms) je kolísání příchodu snímků A.
  - Důsledek: běh `nastav --pasmo 0,2` skončil na naměřených +1,5 ms, tedy nejspíš ve skutečné **protifázi** (~16 ms), opak cíle.
- Hodnocení: **projektory vyřešené softwarově** (`emitter_always_on`). Současnost snímků softwarově nastavit jde (restart B, ~6 s na pokus, drift pomalý), ale **ověřit ji půjde až s hardwarovými časy kamery A** (zapnout metadata na notebooku). Do té doby je posun známý jen odhadem (předpoklad stejného zpoždění obou kamer).
- Další krok: na notebooku zaregistrovat metadata pro kameru A (`realsense_metadata_win10.ps1`), znovu `sync_kamer.py info` (A musí mít `global_time`) a `nastav --pasmo 0,2`. Zvážit `emitter_always_on` jako výchozí ve snímacích skriptech (projektor svítí stále: sledovat teplotu projektoru).

## 2026-12-14 – Detekce v živém obraze – refaktor po code review, přepočet, video proti fitu bez desky
- Změny kódu (bez změny detekce a sledování): lokalizátor (`Lokalizator`, `DET`, `SLED`, detekce, kontrola rozporu) přesunut do samostatného modulu `tools/experimental/lokalizator.py`; hranice má jen `lokalizuj(a, b)` (+ `zapomen()` = nový lokalizátor), fit ze startu `fit_ze_startu` je funkce modulu mimo hranici (slouží jen k (b)). Načtení kalibrace A–B a geometrie kamer sjednoceno v `tools/common.py` (`kalibrace_ab`, `geometrie_kamer`, používá i `otaceni_grafika.py`). Kreslení obrázků jedním pomocníkem, varianty odebrání jako slovník. Výstupy nově do `vystupy/<YYYYMMDD_HHMMSS>_detekce_live_<režim>/` (`docs/DATA.md`); starší `vystupy/detekce_live/<režim>/` zůstávají beze změny (odkazy níže platí). Nový režim `obrazky` (obrázky z uloženého json výsledku). Vědomé odchylky detekce od spec zdokumentované v docstringu modulu a v ticketu 02.
- **Rozhodnutí uživatele (PLAN oddíl 8):** video se počítá proti (b) = fit bez desky ze startu v dosavadní poloze videa, jako série; rozdíl od dosavadního fitu se vypisuje vedle.
- Přepočet (stejné příkazy jako dřív, data beze změny) a porovnání s předchozími výstupy řádek po řádku:
  - série `vystupy/20261214_120103_detekce_live_serie/`: **130 / 130, 0 falešných**; polohy, kvalita a odchylky shodné (0 rozdílů).
  - video `vystupy/20261214_120138_detekce_live_video/`: **1030 / 1030 proti (b), 0 falešných poloh, nenalezeno 0**; proti dosavadnímu fitu 1027 / 1030. Výkyvy reference ((b) od dosavadního fitu mimo 1°): snímky **176, 180, 288** (1,25 / 1,21 / 1,04°), lokalizátor je na nich od (b) 0,00°. Polohy, druh a kvalita po snímcích shodné s `vystupy/detekce_live/video/`. Jediný rozdíl: `od_b` se teď počítá z nezaokrouhlené polohy (dřív ze zaokrouhlené na 6 míst), liší se o ≤ 0,07° na 539 snímcích. Samostatná detekce 103 / 103 proti (b). Přehrání 238 s, sledování medián 0,23 s.
  - **Nesrovnalost v předchozím záznamu (úkol 03):** „od (b) po snímku 0 ≤ 0,06° a 0,00 mm“ platí jen pro snímky 176, 180, 288; na celém videu je po snímku 0 max 0,47 mm / 0,22° (starý výstup 0,23°). Závěr se nemění.
  - bez bloku `vystupy/20261214_120615_detekce_live_bez_bloku/`: **0 falešných poloh z 364** při úplném odebrání; všech 2 912 detekcí shodných (0 rozdílů), 229 obrázků.
  - povodí krátce (`--starty 5`) `vystupy/20261214_121118_detekce_live_povodi/`: strop a prvních 520 fitů (poloha 0, stejná náhodná posloupnost) shodné s `vystupy/detekce_live/povodi/`.
- Režim `obrazky` na novém výsledku videa: `vystupy/20261214_121221_detekce_live_obrazky/` (začátek, střed, konec, nejhorší, výkyvy reference 176, 180, 288); obrázky shodné po bajtech s obrázky z běhu videa, prohlédnuté (obrys sedí). Dřívější zkušební běh bez výkyvů reference: `vystupy/20261214_121159_detekce_live_obrazky/`.
- Hodnocení: refaktor čísla nezměnil; video podle nového kritéria splněno (≥ 99 %, 0 falešných poloh).

---

## 2026-12-14 – Detekce v živém obraze – sledování a přehrání videa (úkol 03)
- Data: video otáčení z 2026-12-11 `captures/20261211_170505_video_otaceni` (1030 snímků, snímek A + snímek B nejbližším časem, 3D tečky z `results/tecky.npz`; párování ověřeno proti referenci), reference = dosavadní fit videa `captures/20261211_170505_video_otaceni/results/otaceni_video.json` (s deskou), kalibrace A–B z `captures/20261211_163245_otaceni_0/results/otaceni.json`, model `test_object/mesh_v2026_osy.stl`.
- Výstup: `vystupy/detekce_live/video/` (`video.md` souhrn a parametry, `video.json` všechny snímky, `video.png` odchylka a čas po snímcích, `obrazky/snimek_<k>.png`). Příkaz: `python tools/experimental/detekce_live.py video --data F:/beton_snimani` (přehrání 242 s v jednom procesu; (b) a samostatné detekce předem v 60 procesech). Dva běhy (diagnostický a finální) daly stejné polohy.
- Metoda: **jeden lokalizátor pro celé video**, snímky v pořadí, dostane jen tečky A a B okamžiku, pamatuje si jen poslední polohu. Bez poslední polohy detekce (úkol 02, beze změny), jinak **sledování**: `fit_near` bez desky ze startu v poslední poloze, ze dvou souměrných poloh ta bližší k poslední. Ztráta (→ detekce na tomtéž snímku): < 100 bodů, < 70 % do 5 mm, nebo rozpor sledování (okolí + za modelem) > 65. **Body před modelem se ve sledování nepočítají** (ruce uživatele na bloku); parametry `SLED` v nástroji. Úspěch: do 5 mm a 1° (modulo 180°) od reference; vedle toho (b) = fit bez desky ze startu v referenci na stejném snímku.
- Očekávání: ≥ 99 % snímků, žádná falešná poloha; sledování ~0,2 s (jeden fit), detekce jen na začátku (pohyb mezi snímky v referenci ≤ 1,6° a 4,5 mm).
- Výsledek: **proti referenci 1027 z 1030 (99,7 %), proti (b) 1030 z 1030.** Nenalezeno 0. **Detekce jen jedna (snímek 0, 3,2 s, 1,79 mm / 0,31°)**, pak 1029× sledování bez jediné ztráty. Odchylka od reference medián 0,21 mm / 0,19°, max 1,79 mm / 1,25°; od (b) po snímku 0 ≤ 0,06° a 0,00 mm (sledování končí ve stejném minimu jako fit ze startu v referenci).
- **Nesrovnalost – 3 „falešné polohy“ jsou rozdíl reference, ne chyba sledování:** snímky 176 (1,25°), 180 (1,21°) a 288 (1,04°) jsou od reference přes 1°, ale od (b) 0,00–0,06°; (b) je od reference o totéž (1,25 / 1,21 / 1,04°). Referenční fit s deskou tam má špičky natočení (graf `video.png`), obrázek `obrazky/snimek_0176.png` sedí stejně dobře jako sousední snímky. Stejný jev jako u série při −60° (úkol 01). Při kontrole každého 25. snímku (průzkum) se neukázal, protože ty tři snímky nezachytil. Proti (b) falešné polohy 0.
- Kontrola rozporu se rukama: ve sledování okolí max 4, za modelem max 28, okolí + za max 29, před modelem max 11 (práh 65 daleko). Ruce v tomto videu drží blok za koncem/zezadu a bodů před modelem je málo; vyřazení „před modelem“ ze sledování je pojistka pro jiné záznamy, data ho zde nevynutila. **Samostatná detekce na každém 10. snímku** (103 snímků, bez paměti): 103 / 103 do 5 mm / 1° od reference, žádná falešná poloha, rozpor max 32, před modelem max 9 → detekce by sledování zachránila kdekoli ve videu.
- Čas na snímek (1 jádro): detekce 3,2 s (snímek 0; samostatné detekce v 60 souběžných procesech medián 5,5 s, max 12,4 s); **sledování medián 0,23 s, 95. percentil 0,32 s, max 0,69 s** (včetně kontroly rozporu). Delší časy kolem snímků 120–170 (víc bodů na bloku).
- Obrázky prohlédnuty (začátek 0, střed 515, konec 1029, nejhorší 176, 180, 288, 272, 161): obrys sedí na bloku v obou kamerách i s rukama a postavou uživatele za blokem, tečky do ±5 mm rovnoměrně.
- Hodnocení: splněno proti (b); proti referenci 99,7 % ≥ 99 %, ale 3 snímky „falešné“ kvůli referenci (> 1° jen u ní). **Ztráta sledování ani nová detekce ve videu nenastaly, cesta „ztráta → detekce“ se na videu neověřila** (blok je vidět stále); ověří ji úkol 04 a samostatné detekce výše.
- Další krok: úkol 04 („blok tu není“); rozhodnout, zda na videu počítat úspěch proti (b) jako u série.

---

## 2026-12-14 – Detekce v živém obraze – „blok tu není“ (úkol 04)
- **Snímky bez bloku z 2026-12-11 se stejnou polohou kamer neexistují.** Prověřeno (`meta.json`, LOG, IR obraz): `20261211_135940_viditelnost`, `141029_overeni_prepinani`, `141044_overeni_prepinani`, `142125_viditelnost`, `150000_viditelnost` (blok je ve všech, jiná poloha kamer), `152616_svetlo_bez_emitoru` (1 pár bez emitorů, žádné tečky, jiná poloha kamer), `160240/160316/160334_otaceni_0` (blok, kamery se pak posunuly), `165232_video_zkouska` (stejná sestava jako série, ale blok je v záběru). Proto se body bloku z 3D teček **uměle odebraly**.
- Data: série `captures/20261211_163245_otaceni_0` … `captures/20261211_164202_otaceni_-60` (13 poloh × páry AB 1–10 = 130 vstupů) a video `captures/20261211_170505_video_otaceni` (každý 20. snímek = 52 snímků, B nejbližší časem, uživatel u bloku a v záběru), 3D tečky z `results/tecky.npz` (surová data beze změny). Poloha bloku pro odebrání = (b) fit bez desky ze startu v referenci na stejném páru (série: `otaceni.json`, video: `results/otaceni_video.json`).
- Výstup: `vystupy/detekce_live/bez_bloku/` (`bez_bloku.md` tabulky a parametry, `bez_bloku.json` všech 2 912 detekcí, `obrazky/` každá falešná poloha a ukázky odebrání). Příkaz: `python tools/experimental/detekce_live.py bez_bloku --data F:/beton_snimani` (60 procesů, 295 s). Parametry detekce `DET` beze změny.
- Varianty (každá novým lokalizátorem, jen detekce): úplné odebrání bodů do 10 nebo 20 mm od povrchu modelu a uvnitř obalu; částečné z bodů do 20 mm: náhodně ponecháno 2–75 %, ponechaná část délky od jednoho konce 25/50/75 %, jen horní plocha, bez horní plochy, jen boky.
- Očekávání: úplné odebrání → vždy „blok tu není“; kulatý stůl (falešné polohy z úkolu 02) zamítne kontrola rozporu. Částečné: poloha se vrátí až od ~150 bodů do 5 mm (práh), bez záruky správnosti při chybějících stěnách.
- Výsledek, **úplné odebrání: 0 falešných poloh z 364** (130 + 52 vstupů × 2 varianty), vždy „blok tu není“. Na 35 ze 130 párů série a 8–10 z 52 snímků videa prošel prahem kvality fit na kulatém stole (až 564 bodů do 5 mm) a zamítla ho jen kontrola rozporu: nejmenší rozpor zamítnutého fitu 84 (práh 65; v úkolu 02 bylo minimum stolu 89). Ruce a tělo uživatele ve videu falešnou polohu nedaly.
- Výsledek, částečné odebrání (série / video, nalezeno → z toho mimo 5 mm / 1°):
  - náhodně ponecháno ≤ 20 % (≤ ~110 bodů bloku): vždy „blok tu není“; 30 %: 3/130 a 9/52 nalezeno; 40 %: 52/130 a 40/52; 50 %: 93/130 a 52/52; 75 %: vše. Mimo toleranci 1–6 na variantu, všechny blízko (≤ 4,7 mm, ≤ 1,8°): řídká data, ne hrubá chyba.
  - jen horní plocha: nalezeno 127/130 a 52/52, z toho 84 a 34 mimo toleranci, posun 7 mm medián, max 15 mm, natočení ≤ 1,8° (horní plocha sama neurčí polohu podél délky a napříč).
  - bez horní plochy / jen boky: nalezeno 52/41 ze 130 a 23/20 z 52, mimo toleranci 15/12 a 8/6, max 19–21 mm, 4,5°.
  - ponechaná část délky 50 %: nalezeno 27/130 a 8/52, z toho 11 a 4 **hrubě** vedle (až 75 mm podél délky, 3,7°); 75 %: 118/130 a 45/52, 10 a 7 mimo, až 69 mm. Model se posune do místa, kde jsou body odebrané.
- Hodnocení: **splněno pro úplné odebrání** (žádná falešná poloha, i se stolem a uživatelem v záběru). Rezerva kontroly rozporu proti stolu je jen 84 vs. 65 (dřív 89). Částečné odebrání ukazuje, že lokalizátor nemá kontrolu, zda body polohu určují: při chybějících stěnách nebo konci vrací polohu posunutou o 5–20 mm, při chybějící části délky až 75 mm. **Výhrada k metodě:** umělé odebrání nechá na místě bloku prázdno, kdežto skutečné zakrytí přidá body před modelem (ruka) a skutečně chybějící blok odhalí podlahu nebo stoličku za modelem; kontrola rozporu by tedy ve skutečnosti část těchto poloh zamítla. Hrubé chyby u části délky jsou proto horní odhad.
- Detekce nezměněna (jen se do kvality zapisuje `rozpor_min_vyrazeny`); série po změně znovu: 130/130, 0 falešných.
- Další krok: návrh pro uživatele – kontrola určenosti polohy (např. podmíněnost ICP podél délky, pokrytí obou konců horní plochy body) před vrácením výsledku; ověřit na skutečně zakrytém bloku (ruka, jen část v záběru).

---

## 2026-12-14 – Detekce v živém obraze – detekce na 13 polohách série (úkol 02)
- Data: série po 10° z 2026-12-11 `captures/20261211_163245_otaceni_0` … `captures/20261211_164202_otaceni_-60` (13 poloh × páry AB 1–10 = 130 vstupů, 3D tečky z `results/tecky.npz`), reference `captures/20261211_163245_otaceni_0/results/otaceni.json`, model `test_object/mesh_v2026_osy.stl`.
- Výstup: `vystupy/detekce_live/serie/` (`serie.md` tabulky a parametry, `serie.json` všechny detekce, `obrazky/<úhel>_par01.png` obrys modelu z lokalizátoru přes jasný IR pár A a B s tečkami páru 1). Příkaz: `python tools/experimental/detekce_live.py serie --data F:/beton_snimani` (60 procesů, 25 s). Dva běhy dají stejné polohy i kvalitu (liší se jen čas).
- Metoda: každý pár samostatně **novým lokalizátorem** (bez paměti), lokalizátor dostane jen 3D tečky A a B (kalibrace A–B a model při vytvoření), žádnou desku, polohu ze série ani číslo snímku. Detekce: podlaha RANSAC (15 mm) → vrstvy rovnoběžné s podlahou (po 10 mm, ±10 mm) → shluky v rovině podlahy (raster 10 mm, spojení 30 mm) o rozměru horní plochy bloku (délka 450–850, šířka 90–260 mm) → hlavní osa → až 4 kandidáti × 9 startů (stočení −10/0/+10° × napříč −25/0/+25 mm, jeden směr délky) → `fit_near` bez desky → od fitu s nejvíc body do 5 mm první, který má ≥ 150 bodů do 5 mm, ≥ 70 % a **rozpor ≤ 65 bodů** → jinak „blok tu není“. Souměrnost: vrací polohu, kde +y modelu míří víc doprava v obraze A. Úspěch podle rozhodnutí uživatele: do 5 mm a 1° (modulo 180°) od (b) fitu bez desky ze startu v referenci série na stejném páru; (a) odchylka od reference série vedle.
- Očekávání (z úkolu 01): s 9 starty kolem hlavní osy a výběrem podle počtu bodů do 5 mm ≥ 99 %.
- **Nesrovnalost během vývoje:** bez kontroly rozporu dala detekce na páru 1 falešnou polohu v 6 ze 13 poloh, se samotnou kontrolou okolí (viz níže) ještě 3 ze 130 (40° pár 2, −30° pár 10, −50° pár 8): model „zapuštěný“ do desky **kulatého stolu** vlevo dole (výška 720 mm), 449–465 bodů do 5 mm a 91–92 %, tedy víc bodů a lepší podíl než skutečný blok (266–472 bodů). Výběr podle počtu bodů do 5 mm ani práh ztráty z videa to nerozliší. Doplněna kontrola rozporu = body ve výšce horní plochy 10–60 mm vedle jejího obrysu („okolí“) + tečky před modelem a za modelem o víc než 15 mm (z-buffer modelu v obraze každé kamery). Na všech 3 708 fitech: správné polohy rozpor ≤ 43 (okolí ≤ 2, před ≤ 9, za ≤ 37), polohy na stole ≥ 89 → práh 65.
- Výsledek (130 vstupů): **úspěch (b) 130 / 130, falešné polohy 0, nenalezeno 0.** Proti (a) 129 / 130 (−60° pár 10: 2,01 mm / 1,03°, známá nesrovnalost reference). Největší odchylka od (b) 2,18 mm / 0,89° (−50° 0,89°), od (a) 2,37 mm / 1,03°. U poloh −20 až −60° detekce končí ~2 mm od (b) podél délky (jiné lokální minimum fitu, oba výsledky dobré). Kvalita: 266–472 bodů do 5 mm, 85,6–93,9 %, RMS ≤ 2,42 mm; rozpor ≤ 41.
- Čas detekce (1 jádro): 2,1–7,2 s, medián 4,2 s (13 poloh po jedné); při 60 souběžných procesech medián 6,0 s, max 15,9 s. Čas roste s počtem kandidátů (2–4 × 9 fitů po ~0,13 s) a kontrolou rozporu.
- Obrázky všech 13 poloh (pár 1) prohlédnuty: obrys sedí na bloku v obou kamerách, tečky barevně do ±5 mm rovnoměrně, nic mimo blok.
- Hodnocení: splněno na sérii. Výhrada: práh rozporu je nastavený na těchto datech (mezera 43 → 89); okolí předpokládá, že vedle horní plochy bloku ve stejné výšce nic není (na výrobním pásu ověřit), kontrola „před modelem“ bude citlivá na zakrytí (ruce ve videu).
- Další krok: úkol 03 (sledování a přehrání videa), úkol 04 („blok tu není“).

---

## 2026-12-14 – Detekce v živém obraze – povodí konvergence fitu (úkol 01)
- Data: série po 10° z 2026-12-11 `captures/20261211_163245_otaceni_0` … `captures/20261211_164202_otaceni_-60` (13 poloh, páry AB 1–10, 3D tečky z `results/tecky.npz`), reference `captures/20261211_163245_otaceni_0/results/otaceni.json` (`uhly`, průměr 10 fitů AB s deskou), model `test_object/mesh_v2026_osy.stl`.
- Výstup: `vystupy/detekce_live/povodi/` (`povodi.md` tabulky, `povodi.json` všech 135 200 fitů a parametry, `povodi.png`). Příkaz: `python tools/experimental/detekce_live.py povodi --data F:/beton_snimani` (100 startů na polohu a úroveň, semínko 0, 60 procesů, 282 s; opakovaný běh dal stejná čísla).
- Metoda: fit `otaceni_fit.fit_near` beze změny, bez desky ChArUco (`board=None`), přes lokalizátor (`Lokalizator.fit_od`). Start = reference posunutá 0–80 mm (po 10) v ose modelu nebo náhodným směrem a natočená 0–30° (po 5) kolem středu bloku náhodnou nebo svislou osou; náhodný pár AB. Úspěch: střed do 5 mm a natočení do 1° modulo 180°.
- **Nesrovnalost – dvě reference:** fit bez desky z jednoho páru už ze startu přímo v referenci se od reference série liší až o 1,67 mm (10°) a **1,40° (−60°, `captures/20261211_164202_otaceni_-60`)**; při −60° jsou mimo 1° 2 z 10 párů. Proto se hlásí úspěch (b) proti „dosažitelné referenci“ (fit bez desky ze startu v referenci na stejném páru) a (a) proti referenci série. **Závěr o povodí je z (b)**, protože povodí je o konvergenci; (a) je pro −60° strop ~81 %, jinde se od (b) liší o ≤ 1,5 bodu.
- Očekávání: povodí desítky mm a ~10–20°, podle mřížky startů v `search()` (posuny po 40 mm, natočení po 10°).
- Výsledek, úspěšnost (b) ≥ 95 % (jeden start), (a) v závorce:

  | porucha | hranice ≥ 95 % | další úroveň |
  |---|---|---|
  | posun podél délky | 50 mm (99,3 / 98,1 %) | 60 mm: 93,7 % |
  | posun napříč | 30 mm (98,2 / 96,8 %) | 40 mm: 64,5 % |
  | posun svisle | 30 mm (100 / 97,8 %) | 40 mm: 85,6 % |
  | natočení náhodnou osou | 10° (97,0 / 95,2 %) | 15°: 80,8 % |
  | natočení kolem svislé | 10° (100 / 98,4 %) | 15°: 91,2 % |
  | posun náhodným směrem + natočení | 30 mm při ≤ 5°, 10 mm při 10° | 30 mm + 10°: 87,5 % |

  Po polohách (posun ≤ 30 mm, natočení ≤ 5°): (b) 98,9–99,9 % ve všech 13 polohách, (a) stejně kromě −60° (81,0 %).
- Výběr z více startů (simulace z týchž fitů, stejný pár, vybrán fit s nejvíc body do 5 mm): starty přesně 40 mm + 15°: k = 3 → 97,8 %, k = 5 → 99,5 %, k = 10 → 99,9 %; přesně 60 mm + 20°: k = 10 → 96,3 %; rovnoměrně do 80 mm a 30°: k = 5 → 99,0 %, k = 10 → 100 %. **Výběr podle podílu do 5 mm (`do5mm_pct`) s rostoucím k zhoršuje** (do 80 mm/30°: k = 20 → 93,0 %), protože falešné polohy na menší množině bodů mají vysoký podíl: 4 586 selhání má ≥ 85 % do 5 mm (medián 63 mm / 3,7° od správné polohy).
- Kritérium ztráty z videa (< 100 bodů nebo < 70 % do 5 mm) zachytí jen 68 % selhaných fitů (30 126 z 44 562), u úspěšných dá falešnou ztrátu 24× z 90 638. Fit 0,12 s (medián, 1 jádro).
- Hodnocení: splněno. **Požadavek na detekci pro jeden start: střed do 30 mm (podél délky do 50 mm) a natočení do 5°** (nebo do 10 mm při 10°). S více starty vybíranými podle počtu bodů do 5 mm stačí odhad do ~40 mm a ~15°.
- Návrh pro detekci (úkol 02): z hlavní osy ~9 startů: natočení kolem svislé −10/0/+10° × posun napříč −25/0/+25 mm (podél délky stačí jeden start, povodí 50 mm, a jen jeden směr délky, protože obě souměrné polohy se počítají), výběr podle počtu bodů do 5 mm, ne podle `do5mm_pct`. „Blok tu není“ nestavět jen na `do5mm_pct`.
- Další krok: úkol 02 (detekce na 13 polohách série).

---

## 2026-12-14 – Rozhodnutí: reference = ruční anotace, hrany vyřazeny
- Uživatel: poloha z hran v obraze není vizuálně přesná, vyřazuje se. Reference pro přesnost fitu je jen ruční anotace rohů. `anotace_hrany.py` odstraněn z repozitáře (zůstává v historii, commit 59da01b); jeho výstupy `vystupy/anotace/hrany*.json/png` jsou neplatné.
- Fit (AB) − anotace, posun středu v osách bloku a natočení, data `vystupy/anotace/porovnani.json`:

  | snímek | délka | šířka | výška | kolem příčné | kolem dlouhé | kolem svislé | rohy průměr / max |
  |---|---|---|---|---|---|---|---|
  | 0° | +0,95 mm | +1,74 mm | +0,82 mm | +0,48° | −0,34° | −0,23° | 3,4 / 5,7 mm |
  | −62° | +0,59 mm | −1,32 mm | −0,29 mm | +0,37° | +0,84° | −0,02° | 2,6 / 4,5 mm |

- Další krok: uživatel anotuje další snímky, pak `anotace.py porovnej`.

---

## 2026-12-13 – Fit proti obrazu: ruční anotace rohů a dorovnání na hrany (série 0° a −62°)
- Data: jasné páry bez emitorů `captures/20261211_163245_otaceni_0` (index 0, deska 0°) a `captures/20261211_163721_otaceni_60` (deska −62,3°). Anotace uživatele `vystupy/anotace/anotace.json` (22 a 25 kliků v A i B), výsledky `vystupy/anotace/porovnani.json`, `vystupy/anotace/hrany.json`, obrázky `vystupy/anotace/hrany_serie_*.png`.
- Metoda: obě reference jsou nezávislé na hloubce z teček, jen 2D obraz + intrinsiky + kalibrace A–B. Kliky: poloha modelu z rohů (`anotace.py porovnej`), chyba kliků 1,1 px (1 px ≈ 1,8 mm). Hrany: poloha z ~2 800–3 300 bodů hran v obou kamerách (`anotace_hrany.py`), zbytek 1,4 px; start z kliků i z fitu dá stejnou polohu. Hrany z jediné kamery nemají určenou hloubku (6–15 mm), nepoužívat.
- Průměrná / největší vzdálenost 24 rohů modelu mezi dvěma polohami (mm):

  | snímek | fit − kliky | fit − hrany | kliky − hrany |
  |---|---|---|---|
  | 0° | 3,4 / 5,7 | 3,9 / 6,1 | 3,0 / 4,7 |
  | −62° | 2,6 / 4,5 | 2,9 / 3,8 | 1,5 / 2,0 |

- Ve složkách (fit − kliky; fit − hrany): stočení −0,23°; −0,32° (0°) a −0,02°; 0,00° (−62°). Střed do 2,2 mm ve všech osách. **Náklon kolem příčné osy +0,48; +0,62° (0°) a +0,37; +0,21° (−62°)**, tj. fit má jeden konec bloku o ~2–4 mm výš než obraz, shodně proti oběma referencím. Náklon kolem dlouhé osy se mezi metodami liší až o 1,2° (kliky − hrany 0°: +1,15°), z obrazu je určený slabě.
- Hodnocení: na 0° se obě obrazové reference shodují jen na ~3 mm (průměr rohů), fit je od nich 3,4–3,9 mm. Z obrazu 1280 × 800 tedy přesnost fitu lépe než ~3 mm zatím ověřit nejde. Soustavný je jen náklon fitu kolem příčné osy ~0,2–0,6° (konec o 2–4 mm). Jen 2 snímky.
- Další krok: anotovat další úhly; hrany proti bílé desce mají malý kontrast, zvážit jejich vyřazení. Návrh na ověření měřítka hloubky trvá.

---

## 2026-12-13 – Otáčení bloku: vyhodnocení série po 10° a videa s modelem `mesh_v2026`
- Sestava: kamery vedle sebe (vzdálenost 641,7 mm z desky, úhel 41,0°), blok naležato na otočné stoličce, deska ChArUco A3 za ním; 12 ms, gain 16, 360 mW. Série: 10 párů AB, 10 A, 10 B na úhel; video 30 FPS, emitory AB.
- Data: série `captures/20261211_163245_otaceni_0` … `captures/20261211_164202_otaceni_-60`, video `captures/20261211_170505_video_otaceni`. Čísla: `captures/20261211_163245_otaceni_0/results/otaceni.json`, `captures/20261211_170505_video_otaceni/results/otaceni_video.json`. Obrázky: `vystupy/20261211_163245_otaceni_0/` (`uhel_*.png`, `graf_uhly.png`), `vystupy/20261211_170505_video_otaceni/` (`snimky/`, `otaceni.mp4`, `otaceni_pomalu.mp4`, `graf_cas.png`).
- Výpočet: `tools/experimental/otaceni_fit.py` (série ~4 min, video ~2 min na CPU, KD-strom z OpenCV, karty nebyly potřeba), grafika `tools/experimental/otaceni_grafika.py`.
- Očekávání: úhel z fitu souhlasí s deskou v desetinách stupně, poloha bloku vůči desce je stejná ve všech úhlech, rozdíl A–B ~1,1°.
- Kalibrace z 5 poloh desky: reprojekce 0,33 px, vynechání jedné polohy mění polohu desky o ≤ 0,13 mm a ≤ 0,03°. Měřítko desky ze sterea 1,0077 (stejně jako 2026-12-03, nevysvětleno).
- **Úhel v názvu složky má opačné znaménko než úhel z fitu a desky** (složka +60 → −62,3°). Kompas od ruky se od desky liší až o 5,3°, proto se vše porovnává s deskou.

**Série (body obou kamer, oba emitory zapnuté, 13 úhlů −62 až +57°):**
- **Úhel z fitu proti desce ChArUco: průměr +0,06°, σ 0,07°, nejhůř 0,22°.** Jen kamera B: σ 0,07°, nejhůř 0,20°. Jen kamera A: ≤ 0,36° kromě −62° (deska natočená od A), tam **−1,8°**: A vidí blok jen z ostrého úhlu (109 bodů, opakovatelnost 1,9 mm / 0,46°).
- 264–482 bodů na betonu, 87–95 % do 5 mm, RMS 2,0–2,3 mm. Opakovatelnost z 10 párů: střed 0,21–0,81 mm, natočení 0,08–0,27° (1σ).
- Poloha bloku vůči desce přes všechny úhly: napříč σ 0,47 mm, na výšku 0,40 mm, **podél délky σ 1,9 mm (−2,7 až +2,7 mm), soustavně podle strany natočení** (kladné úhly −, záporné +). Možná příčina: měřítko hloubky (deska 1,0077, tj. ~2,8 mm na 370 mm k čelu), neověřeno.
- Rozdíl poloh z A a z B: 2,5–6,4 mm a 0,1–1,7° (při −62°: 10,9 mm, 2,1°). Rozdíl natočení kolem svislé osy je ≤ 0,3° (kromě −62°), zbytek je náklon. **Rozdíl není stálý, mění se s úhlem** → spíš fit z málo viditelných ploch než kalibrace.
- Emitory (body z obou kamer): jen B svítí → úhel σ 0,13°; jen A svítí → stejné selhání jako kamera A při −62°, jinak ≤ 0,37°. Jen B svítí při +57°: opakovatelnost středu 5,4 mm (jinak ≤ 1,6 mm), úhel v pořádku. V 5 složkách (názvy 0, −10, 30, 50, 60; deska 0, +12, −29, −55, −62°) kamery vzor druhého projektoru nevidí (záznam níže), tam je „AB“ ve skutečnosti každá kamera se svým projektorem; i tak vychází úhel do 0,17° od desky.

**Video (−60 → +57° za 34 s, 1030 snímků):**
- Sledování bez ztráty; fit od nuly na 12 snímcích dal tutéž polohu (≤ 0,5 mm, ≤ 0,05°). 358–542 bodů, 85–97 % do 5 mm, RMS 1,7–2,4 mm.
- Úhel desky ve videu jen z roviny teček na desce (šachovnice na snímcích s emitory nejde). Rovina teček proti ChArUco v sérii: −0,19° ± 0,09° (vlastní chyba této kontroly).
- Fit proti rovině desky: z A **+0,07° ± 0,09°**, z B +0,28° ± 0,09° (max 0,56°). Série proti rovině při stejném úhlu: +0,05 až +0,45°, video +0,03 až +0,31°; rozdíl série – video ≤ 0,35°.
- Šum (odchylka od klouzavého průměru 9 snímků): stání 0,03–0,04° a 0,14–0,23 mm, pohyb (5,4°/s) 0,07° a 0,22–0,49 mm. Snímek B se páruje časem, nejbližší je 15 ms vedle (při 5,4°/s ~0,08°).
- Koncový úhel videa −60,1° (fit), deska z B −60,5°; v sérii „60“ bylo −62,3°.
- Stolička se mezi sérií a videem posunula (~60 mm), kamery ne.

- Vykreslené snímky prohlédnuté (začátek, střed, konec videa, nejhorší RMS snímek 16, série −62°): obrys modelu sedí na betonu v obou kamerách, body barevně bez soustavného vzoru.
- Hodnocení: **splněno pro natočení:** s oběma kamerami souhlasí fit s deskou na 0,1° (σ), nejhůř 0,22°, v sérii i ve videu. Jedna kamera samotná selhává, když vidí blok z ostrého úhlu. Poloha podél délky má soustavnou chybu ±2,7 mm podle strany natočení, příčina neznámá. Absolutní přesnost tvrdit nelze (deska i fit procházejí stejnými kamerami, společnou chybu měřítka to neodhalí).
- Další krok: navrhnout uživateli ověření měřítka hloubky (deska v několika vzdálenostech, změřená délka) a podélné chyby.

---

## 2026-12-11 – Server: příprava vyhodnocení otáčení, chybí přesný model; druhý projektor někdy není vidět
- Data na serveru úplná: 13 složek série (`captures/20261211_163245_otaceni_0` až `captures/20261211_164202_otaceni_-60`) a `captures/20261211_170505_video_otaceni`. **Chybí `test_object/mesh_v2026_osy.stl`**, výsledný fit proto ještě není.
- `otaceni_fit.py` odladěn se starým modelem 735 mm (výstupy s příponou `_m735`, **jen zkouška, nepoužívat jako výsledek**): série doběhne pro všech 13 úhlů, video se sleduje všech 1030 snímků bez ztráty a fit od nuly na 12 snímcích dá totéž (≤ 0,4 mm, ≤ 0,2°). 3D body jsou uložené v `results/tecky.npz`, s novým modelem se nepočítají znovu.
- **Stolička se mezi sérií a videem posunula (~60 mm)**, proto start videa z polohy série selhal. Kamery se nepohnuly. Start se teď hledá od nuly uprostřed videa.
- **Nesrovnalost v datech, na modelu nezávislá:** v 5 z 13 složek (0, 30, 50, 60, −10°) vidí každá kamera jen vzor vlastního projektoru, i když jsou zapnuté oba. Teček je pak ~3600–4200 místo ~5300–6100 na kameru. Rozhoduje posun časových značek B proti A (mod 33,3 ms): při |posunu| ≤ 5,4 ms druhý vzor není vidět, od 8 ms ano (při 8 ms jen zčásti); platí ve všech 13 složkách. Pravděpodobné vysvětlení: projektor svítí jen při expozici své kamery a kamery běží nesynchronně, posun se při každém spuštění nastaví náhodně. Video má posun −15 ms, oba vzory jsou vidět celou dobu.
- Důsledek: porovnání emitorů AB / A / B a počtu bodů mezi úhly je platné jen po rozdělení na tyto dvě skupiny. Pro další měření posun kontrolovat nebo kamery synchronizovat.
- Další krok: zkopírovat model, spustit `otaceni_fit.py` a `otaceni_grafika.py` bez `--model` a `--suffix`.

---

## 2026-12-11 – Video otáčení −60 → 60° změřeno, vyhodnocení přesunuto na server
- Data: `captures/20261211_170505_video_otaceni`, 1030 párů z každé kamery, 34,4 s, 29,9 FPS, 0 ztracených snímků, emitory AB, 12 ms, gain 16.
- Kamery se mezi sérií a videem nepohnuly: posun pozadí ≤ 0,16 px (proti `captures/20261211_164202_otaceni_-60`).
- Kalibrace z jednotlivých poloh desky v sérii (−20 až 20°, desku vidí obě kamery): vzdálenost kamer 640,7–642,1 mm, úhel 40,96–41,04°. Společná kalibrace v `captures/20261211_163245_otaceni_0/results/calib_pair.json`.
- Fit zatím **není**: výpočet byl na notebooku na přání uživatele zastaven před prvním výsledkem.
- Rozhodnutí uživatele: spočítat na serveru včetně videa s modelem na každém snímku. Zadání v HANDOFF.md, oddíl 0.

---

## 2026-12-11 – Otáčení po 10° změřeno (−60 až 60°), příprava videa (p5)
- Data: 13 složek `captures/20261211_163245_otaceni_0` až `captures/20261211_164202_otaceni_-60`. Uživatel před první z nich **pohnul kamerami**, pak už ne → kalibrace a vzdálenost ze zkoušky v 16:02 pro ně neplatí, spočítat znovu ze všech poloh desky. Desku nevidí kamera A ve 4 a kamera B v jiných 4 měřeních. **Zatím nevyhodnoceno** (uživatel: nejdřív video).
- Režimy ověřené na kamerách: nejvyšší rozlišení IR i barvy je 1280×800, Y8 při 15 nebo 30 FPS; 1920×1080 D457 nemá.
- Zkouška `tools/p5_video.py` bez pohybu: `captures/20261211_165232_video_zkouska`, 20 s, 600 párů z každé kamery, 29,8 FPS, ztraceny 3 snímky v jedné mezeře (133 ms), ~47 MB/s. Snímek B je v páru o ~33 ms starší než A → při vyhodnocení párovat podle `timestamp_ms`, ne podle indexu.
- Šachovnici nejde najít na snímcích se zapnutými emitory při 12 ms (zkoušeno na 6 úhlech, nalezena jen ojediněle). Ve videu určit natočení desky z roviny proložené tečkami na ní; šachovnice jen z jasného páru na začátku a na konci.
- Další krok: video −60 → 60°, pak vyhodnotit obě sady a porovnat.

---

## 2026-12-11 – Blok na otočné stoličce s deskou ChArUco za ním – zkouška skriptu p4, 0°
- Sestava: kamery vedle sebe (levá 1330 mm, pravá 1340 mm, vzdálenost ~935 mm, metrem), blok naležato na otočné stoličce, deska A3 stojí na výšku za blokem. Tečky 360 mW, 12 ms, gain 16, AB / A / B po 10 párech; jasný pár bez emitorů 60 ms.
- Data: `captures/20261211_160240_otaceni_0` (jasný pár gain 64, přesvícený), zkoušky jasu `captures/20261211_160316_otaceni_0` (gain 16) a `captures/20261211_160334_otaceni_0` (gain 32), po 1 páru na stav. Obrázek `vystupy/20261211_160240_otaceni_0/fit_bez_oznaceni.png`.
- Jeden úhel trvá ~25 s, posun kamer během snímání ≤ 0,01 px. Světla je teď víc než při zkoušce v 15:26, pro jasný pár stačí **60 ms a gain 16** (výchozí v p4).
- Detekce desky: u kamery A chyběl 1–5 rohů ze 70 a celá deska se zahodila. `calib_pair.py` má teď záložní průchod (stačí 85 % rohů, zbytek z mřížky, v každé krajní řadě aspoň 2 nalezené). Potom deska nalezena ve všech zkušebních snímcích obou kamer; zakrytá celá krajní řada nebo sloupec se správně odmítne.
- Kalibrace z jediné polohy desky: vzdálenost kamer **938,1–938,6 mm** (metrem ~935), úhel mezi kamerami 40,7°.
- Beton vyříznutý ve 3D bez označování (před rovinou desky, výška nad podlahou od horní plochy dolů o 92 mm): 240 (A) a 247 (B) teček. Fit prvních 2 párů AB: do 5 mm 90–91 % (A) a 85–87 % (B), RMS 2,1 mm. Jednorázový výpočet, zatím není v `tools/`. `fit_stl.py` s obdélníkem je tu nevhodný: deska a stolička padají do výběru.
- Nesrovnalost: poloha bloku z A a z B (převedená deskou) se liší o 2,7 mm a **1,1°**. Jen 1 poloha desky a 1 pár, starší rozdíl byl ~1,4°. Ověřit na sérii úhlů.
- Další krok: série úhlů po ~10°, na každém `p4_otaceni.py <úhel>`; kalibrace společně ze všech poloh desky.

---

## 2026-12-11 – Nový model odlitku, světlo pro kalibraci, nový začátek
- Model `test_object/mesh_v2026.stl` (uživatel): délka mezi čely ~740 mm, konce ~152 mm, výška ~99–100 mm, střed 52 mm, uzavřená síť, 266 136 trojúhelníků. Originál má délku v ose x a je pootočený ~0,6° → srovnaná kopie `mesh_v2026_osy.stl` (`tools/experimental/srovnat_model.py`), výchozí ve skriptech fitu a v p3.
- Zkouška modelu na snímcích z 2026-12-03 (kříž, 20 fitů, `results/fit_*_v2026.json` v `captures/20261203_111216_maketa2_A` a `captures/20261203_111121_maketa2_B`): 94–98 % bodů do 5 mm, RMS 1,6–1,9 mm. Srovnání s kalibrací z desky uživatel zastavil, **výsledek není**. Dál se na těchto datech nepracuje.
- Světlo bez emitorů: `captures/20261211_152616_svetlo_bez_emitoru` (60 ms, gain 16): 99. percentil jasu 52 (A) a 58 (B), černá 16. Při 12 ms jen 24–25. Proti 2026-12-03 ~12× tmavší → p2 spouštět s delší expozicí a vyšším gainem (HANDOFF.md oddíl 4).
- Rozhodnutí uživatele: začít od znova v nové session, nejdřív kalibrace ChArUco, pak jednotlivá měření.

---

## 2026-12-11 – Varianta 1/6: kamery vedle sebe, blok naležato – p1 celý
- Sestava: kamery vedle sebe, výška podle uživatele levá 1330 mm, pravá 1340 mm, vzdálenost ~935 mm; blok naležato na stoličce. 360 mW, gain 16, expozice 4–24 ms × AB/A/B, 2 páry na kombinaci.
- Data: `captures/20261211_150000_viditelnost` (páry 0–5 ručně v náhledu, 6–41 série, 42 bez emitorů), `results/setup.json`, `results/beton_tecky.json`; obrázky `vystupy/20261211_150000_viditelnost/prehled.png` a `beton_tecky.png`.
- Očekávání: ~12 ms, nejvíc teček při AB. Splněno: p1 doporučil **12 ms**, saturace 0 %, přepnutí emitorů ověřeno u všech párů.
- Tečky jen na betonu (`tools/experimental/beton_tecky.py`), 12 ms:

  | emitory | kamera | na betonu | z toho horní plocha | šum Z mezi snímky (1σ) | rovinnost horní plochy (RMS) |
  |---|---|---|---|---|---|
  | AB | A | **258** | 158 | 0,69 mm | 3,3 mm |
  | A | A | 141 | 91 | 0,47 mm | 3,3 mm |
  | B | A | 161 | 102 | 0,76 mm | 3,1 mm |
  | AB | B | **250** | 154 | 0,57 mm | 3,6 mm |
  | A | B | 136 | 86 | 0,73 mm | 3,7 mm |
  | B | B | 167 | 105 | 0,51 mm | 3,1 mm |

- Od 8 ms počet teček na betonu neroste (254 / 251 → 258 / 250 při 12 ms), při 4 ms chybí ~25–35 %. Šum Z klesá ještě mezi 8 a 12 ms.
- Hodnocení: **rušení projektorů se v tomto uspořádání neprojevilo.** AB dá o 50–85 % víc teček, šum leží mezi hodnotami s jedním emitorem, jistě chybných spárování je ≤ 1,2 % ve všech stavech. Šum je menší s vlastním emitorem kamery než s cizím. Šum je jen ze 2 párů na stav, poměry brát orientačně; potvrdí p3 (10 párů).
- Výška kamer nad podlahou z hloubky: A 1321 mm, B 1328 mm, tj. o 9–12 mm méně než metrem (místo měření na kameře neznámé, nehodnotit jako chybu měřítka).
- Další krok: stejné kamery, blok nastojato (p1), pak další uspořádání kamer.

---

## 2026-12-11 – Kamery vedle sebe, blok naležato na stoličce – počet teček na betonu (AB / A / B)
- Sestava: kamery vedle sebe, ~1,32 m nad podlahou (z `dots3d`), blok leží na stoličce, horní plocha ~525 mm nad podlahou, Z na bloku ~1,05–1,14 m. 360 mW, gain 16. Poznámka v `meta.json` („stojato“) neplatí, zůstala z příkladu.
- Data: `captures/20261211_142125_viditelnost`, 6 párů uložených ručně v náhledu (1 pár na kombinaci). Vlastní série p1 neproběhla (chybí oblasti i `setup.json`).
- Metoda: spárované tečky s výškou 435–570 mm nad podlahou (rovina z `dots3d`), tj. bez sedáku stoličky (~420 mm); zkontrolováno v obraze. Jednorázový výpočet, není v `tools/`.
- Výsledek (spárované tečky na betonu, v závorce % saturovaných):

  | expozice | emitory | kamera A | kamera B |
  |---|---|---|---|
  | 41 ms | AB | **232** (1) | **229** (0) |
  | 41 ms | A | 138 (0) | 138 (0) |
  | 41 ms | B | 162 (0) | 163 (1) |
  | 165 ms | AB | 294 (34) | 315 (44) |
  | 165 ms | A | 160 (54) | 177 (34) |
  | 165 ms | B | 187 (27) | 208 (72) |

- Hodnocení: obě svítící kamery dají o ~40–70 % víc teček než jedna, jak se čekalo. 165 ms je přesvícené, nepoužívat. Šum a chybná spárování při AB z 1 páru určit nelze.
- **Oprava staršího čísla:** „~900 (A) / ~830 (B) teček na bloku“ z 2026-12-03 byly tečky v celém výřezu včetně podlahy. Stejnou metodou (15–125 mm nad podlahou) je na bloku v `20261203_111216_maketa2_A` 172–174 a v `20261203_111121_maketa2_B` 160–163, což souhlasí se 110–177 body ve fitech.
- Další krok: celý p1 (expozice 4–24 ms, označit blok).

---

## 2026-12-11 – Dvě pevné kamery – první (zkušební) spuštění p1, nedokončené
- Sestava: obě D457 najednou (A …751, B …764, USB 3.2, vlastní řadiče), podle uživatele (hrubě metrem) výška pravé 1350 mm, levé 1340 mm, vzdálenost kamer 927 mm. Kamery vedle sebe, obě se dívají podobným směrem. Blok na snímcích **stojí na čele** (vršek 735–745 mm nad podlahou z `dots3d`), ne na velké ploše.
- Data: `captures/20261211_135940_viditelnost` – **nepoužívat pro měření** (nedokončené, kamery se pak přestavily, oblast B = celý obraz). Ověření opravy: `captures/20261211_141029_overeni_prepinani` (4 ms), `captures/20261211_141044_overeni_prepinani` (12 ms).
- Výsledek: skript skončil po 4 z 37 párů bez chybové hlášky. Log Windows: „Application Hang“, python.exe přestal odpovídat a byl ukončen.
- Příčiny a opravy:
  - okno náhledu zůstalo po `q` otevřené a během série ho nikdo neobsluhoval, Windows ho označily za zamrzlé → náhled se po `q` zavře;
  - „zmena emitoru neni v obraze videt“ při 4 ms byl planý poplach: emitor B zhasl (metadata, obraz), ale slabé tečky změnily o víc než 12 úrovní jen 1,1 % pixelů (limit 1,5 %) → práh 6 úrovní (změna 4 %, šum v dosavadních sériích ≤ 1 %);
  - prázdný výběr oblasti tiše znamenal celý obraz → výběr se teď opakuje.
- Ověřeno na kamerách: přepnutí AB → A → B (při 4 ms i → 0) rozpoznáno ve všech 11 párech. Celý p1 po opravě ještě neproběhl.
- Nesrovnalost: na bloku jen ~110 spárovaných teček z každé kamery (4 ms, hlavně horní konec, Z ~1,15–1,5 m), na maketě 2026-12-03 to bylo ~160–175 (12 ms, 0,75 m, blok naležato; číslo opraveno, viz záznam výše). Fit v p3 navíc počítá s blokem na velké ploše (`--model-up z`).
- Kalibrační deska: delší strana šachovnice změřena znovu **352 mm** (2026-12-04 metrem 353), pole 32,0 mm platí. Měřítko desky ze sterea 1,007–1,009 tisk nevysvětluje.
- Doplnění (uživatel): na betonu jsou nalepené referenční značky vždy po třech, střed levé – střed pravé **42 mm**. Přesný model odlitku se dělá.
- Další krok: potvrdit polohu bloku, spustit celý p1 znovu.

---

## 2026-12-04 – Maketa: změřené rozměry (odlitek, tisk)
- Data: měření uživatele metrem; porovnání s výsledky v `captures/20261203_111216_maketa2_A/results/fit_2cam.json` a `captures/20261203_120011_rovina_blok2_A/results/fit_2cam.json`.
- **Délka odlitku ~735 mm** (uživatel, „73,5 cca“), model má 775 mm → odlitek je o ~40 mm kratší. Souhlasí s odhadem z mračen obou kamer (~740 mm). Uživatel připraví přesnější model. Test se zkráceným modelem 740 mm (záznam 2026-12-03) dal rozdíl blok vs. deska 7–18 mm a **natočení ~1,1–1,2° zůstalo** – pro 735 mm se čeká podobně.
- **Šachovnice 11 polí: 353 mm** (má být 352,0 mm, +0,3 %, v rozlišení metru ~1 mm). Tisk je v pořádku, `--square-mm 32` platí. Měřítko desky ze sterea 1,007–1,009 tím vysvětlené není: zbývá ~0,5 % na straně kamer (hloubka delší), nejisté.
- **Vzdálenost kamer už změřit nelze** (sestava rozebraná).
- Hodnocení: hlavní část rozdílu (~35 mm podél bloku) způsobil kratší odlitek. Zbylé natočení ~1,1° a měřítko ~0,5 % zůstávají nevysvětlené; bez sestavy je nelze dál ověřit.
- **Přepočet s modelem zkráceným na 735 mm** (`test_object/test_object_model_735.stl`: střední rovná část zkrácená o 40,1 mm, průřez je na y 300–465 mm stejný; fity `results/fit_<i>_735.json`, spojení `captures/20261203_111216_maketa2_A/results/fit_2cam_735.json` a `captures/20261203_120011_rovina_blok2_A/results/fit_2cam_735.json`):
  - fity jednotlivých kamer 92–98 % do 5 mm, RMS 1,5–1,8 mm (jako s 775 mm). Rovina B pár 4 teď v pořádku (146 bodů). **Rovina A pár 3 selhal** (ICP skončil bez bodu do 5 mm), pro rovinu tedy páry 0–2, 4–9;
  - rozdíl kalibrace z bloku proti desce v místě bloku: **kříž 35 → 9–11 mm, rovina 38 → 11–22 mm**. Podél délky zbývá jen 3–6 mm, zbytek je napříč (kříž ~6 mm, rovina ~15 mm) a sklon (konce svisle ±3–8 mm);
  - **natočení zůstává: kříž 1,40°, rovina 1,35°** (rozptyl párů kříž 0,14°, rovina 0,71°). Spojený fit s kalibrací z desky se nezlepšil: kříž 77–80 %, rovina 75–79 % bodů do 5 mm;
  - opakovatelnost kříž: A 0,17 mm / 0,09°, B 0,23 mm / 0,14° (1σ); rovina A 1,8 mm / 0,54°;
  - kalibrace z desky jen z levého IR (`_mono`) se od stereo verze liší o 0,17–0,18° a 2 mm, od bloku o 1,22–1,29°. **Způsob výpočtu polohy desky natočení nevysvětlí.**
  - obrázky (`tools/experimental/fit_2cam_view.py`): `vystupy/20261203_111216_maketa2_A/fit_2cam_view_000_735.png` a `_005_735.png`, totéž v `vystupy/20261203_120011_rovina_blok2_A/`. Vlastní fit každé kamery sedí na hrany odlitku v obraze; fit druhé kamery převedený kalibrací z desky je u kříže posunutý o několik px, u roviny je napříč viditelně mimo (~15 mm).
- Hodnocení: délka odlitku vysvětlila posun podél bloku. **Zbylé natočení ~1,4° je v obou uspořádáních stejné**, takže jde spíš o soustavnou chybu než o náhodu. Kandidáti: tvar průřezu modelu proti odlitku (úkosy, zaoblení – fit z šikmého pohledu na tvar průřezu reaguje natočením), měřítko hloubky kamer (~0,5 %), deska není rovná (víko krabice).
- Další krok: přesný model od uživatele → přepočet fitů a `fit_2cam.py`. Při dalším měření (pevné kamery, dva kabely) ověřit hloubku kamer na známé délce (deska v několika vzdálenostech) a změřit vzdálenost kamer.

---

## 2026-12-03 – Maketa: zpracování – kalibrace A–B z desky a z bloku, fity, spojený fit
- Data: viz záznam níže (stejný den). Čísla: kalibrace z desky `captures/20261203_115717_rovina_charuco_p2_A/results/calib_pair_rovina.json` (+ `_mono`), `captures/20261203_110720_charuco_p2_A/results/calib_pair_kriz.json` (+ `_mono`), staré polohy B `..._115635_rovina_charuco_p1_A/results/calib_pair_rovina_p1.json`, `..._110146_charuco_p1_A/results/calib_pair_kriz_p1.json`; fity `results/fit_000..009.json` ve složkách `maketa2_A/B`, `rovina_blok2_A/B`; spojení `captures/20261203_111216_maketa2_A/results/fit_2cam.json` a `captures/20261203_120011_rovina_blok2_A/results/fit_2cam.json` (rovina bez páru 4); obrázky hran `vystupy/<složka>/detail/fit_<i>_hrany.png`.
- **Detekce desky ve všech snímcích** (`calib_pair.py` přepsán): černá pole jako samostatné čtyřúhelníky po adaptivním prahu (značky leží v bílých polích, s černými nesplývají), vnitřní roh = místo dotyku rohů dvou černých polí (limit 0,6 strany pole), seřazení homografií z obrysu. Deska nalezena ve všech 10 snímcích, L i P (dřív 4 z 10 L). Úhlopříčka +4 % u roviny p2/p3 nebyla posunutá pole, ale šum disparity (0,3 px ≈ 5 mm v Z na 1 m).
- **Zpřesnění rohů přímkami mřížky** místo `cornerSubPix` (značky ~2 px od rohu ho stahují): každá čára mřížky proložená hranami polí, rohy = průsečíky. Poloha desky pak ze společného fitu L + P IR (známá základna). Všech 10 snímků:

  | | cornerSubPix (4 px) | přímky | přímky + fit L+P |
  |---|---|---|---|
  | reprojekce L | 0,36–0,74 px | 0,11–0,18 px | (L+P 0,24–0,30 px) |
  | rozdíl y L/P (σ) | 0,16–0,62 px | 0,04–0,12 px | |
  | rovinnost desky ze sterea (σ) | 1,6–3,2 mm | 0,24–0,86 mm | |
  | rovina p2 vs. p3 (B v klidu) | 8,1 mm, 0,53° | 4,0 mm, 0,19° | **2,4 mm, 0,12°** |
  | rovina p1 vs. p2 (B posun 3,5 px) | 9,7 mm, 0,74° | 2,7 mm, 0,43° | 1,3 mm, 0,38° |
  | kříž p1 vs. p2 (B posun 7,1 px) | 1,9 mm, 0,64° | 3,8 mm, 0,52° | 3,7 mm, 0,50° |

- **Kalibrace z desky:** rovina (p2 + p3) B v A t = (101,1; −1128,2; 929,2) mm, vzdálenost kamer 1465 mm, shoda poloh desky ±1,2 mm a ±0,06°. Kříž (jen p2) t = (61,9; −1125,5; 945,1) mm, 1471 mm.
- **Nesrovnalost 1 – měřítko desky ze sterea 1,007–1,009** ve všech 10 snímcích u obou kamer (fit L+P s volným měřítkem). Buď tisk není přesně 32,0 mm na pole (~+0,8 %), nebo hloubka obou kamer je o ~0,8 % delší. Rozhodne změření tisku pravítkem.
- **Nesrovnalost 2 – soustavný rozdíl y stejného rohu v L a P:** kamera A +0,15 až +0,20 px, B −0,17 až −0,18 px ve všech snímcích (rektifikace má dát 0). Malá odchylka tovární rektifikace; párování teček (tolerance 1 px) neruší.
- **Fit bloku z každé kamery** (`fit_stl.py --model-up z --refine 0 --weight-z0 800 --iso 3,40 --shifts=-150..150/50`, `--up` = normála podlahy z `dots3d` otočená ke kameře, bbox kříž A 450,220,820,640, B 450,280,830,650, rovina A 580,190,800,620, B 540,280,740,680): 40 párů, 89–97 % bodů do 5 mm, RMS 1,5–2,0 mm, 110–177 bodů na bloku. Hrany modelu sedí v obraze. Vadné: rovina B pár 4 (71 bodů, chybná poloha), rovina A pár 5 (posunutý podél délky).
- Opakovatelnost polohy bloku (1σ, srovnané souměrné varianty): **kříž** A samotná střed 0,23 mm / natočení 0,11°, B 0,20 mm / 0,21°, spojený 0,22 mm / 0,11°; **rovina** (bez páru 4) A 6,3 mm / 0,96° (pár 5 ujel podél délky – A se dívá podél osy bloku), B 1,9 mm / 0,62°. Kříž je výrazně stabilnější.
- **Nesrovnalost 3 (hlavní) – kalibrace z bloku nesouhlasí s deskou:** T_AB = T_A_blok · T_B_blok⁻¹ (souměrnost vybrána nejblíž desce) se od desky liší o **35 mm (kříž) a 38 mm (rovina) v místě bloku** a o 1,1–1,5°, u všech párů stejně (rozptyl párů kříž 4 mm a 0,27°). Vzdálenost kamer z bloku 1517–1520 mm, z desky 1465–1471 mm (+3,3 %). Rozdíl leží hlavně podél délky bloku (34–37 mm), napříč 4–10 mm, svisle ~2 mm. Spojený fit s kalibrací z desky: jen 74–80 % bodů do 5 mm, RMS 2,0–2,1 mm (jednotlivé kamery 93–94 %, 1,6–1,9 mm); čelo viděné z B leží 36 mm uvnitř modelu.
- Ověřené příčiny:
  - **pohyb kamer při přepojení** (fázová korelace pozadí po mediánovém filtru, emitor vyp vs. zap; kontrola B p1→p2 dala 6,8 px proti 7,1 px v LOG): kříž A se mezi deskou p2 a `maketa2_A` posunula o **3,0 px** (~0,26°, na bloku ~5 mm), rovina B o 0,6 px, ostatní 0. Rozdíl 35–38 mm to nevysvětlí; kalibrace z desky pro kříž je ale pro `maketa2_A` zatížená ~5 mm;
  - **posun disparity** δ 0–1 px u obou kamer (body přepočtené, bloky znovu fitované, srovnání s deskou jen z levého IR): rozdíl zůstává 31–43 mm → ne;
  - **kratší odlitek, než je model**: body z obou kamer přes desku dávají délku ~740 mm (čelo z A na y = 772,5, body B končí na y ≈ 33 resp. 739), žádná kamera nevidí horní plochu až ke vzdálenému konci (chybí 42–67 mm). Model zkrácený ve střední rovné části: 755 mm → rozdíl 20 / 15 mm, 740 mm → 18 / 6,6 mm (rovina / kříž), fity jednotlivých kamer stejně dobré (93–95 %). **Část rozdílu vysvětluje**, natočení ~1,1–1,2° zůstává. Spojený fit se zkráceným modelem se nezlepší (77 %).
  - podlaha jako nezávislá kontrola (rovina z `dots3d` v B převedená do A): deska 0,85–1,0° a 7–9 mm, blok 0,4–0,8° a 3–6 mm. Nerozhodne (sama závisí na hloubce).
- Hodnocení: kalibrace z desky je vnitřně konzistentní (±1,2 mm, ±0,06°), fity jednotlivých kamer taky (kříž 0,2 mm, 0,1°), **ale navzájem nesouhlasí o ~35 mm a ~1,2°**. Bez skutečných rozměrů (délka odlitku, rozměr tisku, vzdálenost kamer) nelze rozhodnout, která strana chybuje. Spojený fit zatím nemá smysl hodnotit.
- Další krok: změřit délku odlitku, rozměr šachovnice na tisku a (pokud sestava stojí) vzdálenost kamer.

---

## 2026-12-03 – Maketa: dvě kamery „do kříže“ a „v rovině“, postupně jedním kabelem
- Sestava: blok leží na velké ploše na podlaze (pod konci papíry), kamery A = 341522302751, B = 342622302764 na stativech proti sobě, ~850 mm nad podlahou (měřeno nepřesně, ± několik mm), sklon od svislé A ~40°, B ~46° (z normály podlahy). Jen jeden kabel USB 3.2: kamery snímané postupně, kabel se přepojoval. 12 ms, 360 mW, gain 16, Y8 1280 × 800. ChArUco 11 × 8 × 32 mm na A3 (po druhém tisku na 100 % zkontrolováno uživatelem; první tisk byl ~96 %), přilepená páskou na víko krabice 20 cm vysoké, krabice položená přímo na bloku.
- Data (`captures/`):

  | uspořádání | blok začátek | deska (emitor vyp, 1 snímek) | blok konec |
  |---|---|---|---|
  | kříž | `20261203_104039_maketa_A`, `..._104133_maketa_B` | `..._105435_charuco_p1_B`, `..._110146_charuco_p1_A`, `..._110720_charuco_p2_A`, `..._110923_charuco_p2_B` (p3 nepořízena) | `..._111121_maketa2_B`, `..._111216_maketa2_A` |
  | rovina (v ose) | `..._114145_rovina_blok_A`, `..._115444_rovina_blok_B` | `..._115530_rovina_charuco_p1_B`, `..._115635_p1_A`, `..._115717_p2_A`, `..._115804_p2_B`, `..._115857_p3_B`, `..._115929_p3_A` | `..._120011_rovina_blok2_A`, `..._120045_rovina_blok2_B` |

  Bloky po 10 párech, deska po 1 páru (40 ms u kříže, 30 ms u roviny, `--fps 15`).
- Kontrola dat (kříž, `dots3d` pár 0): bez saturace, jas 37–43, ~3900 spárovaných teček na snímek, na bloku ~900 (A) / ~830 (B). Podlaha 856 / 847 mm od kamery (rovina RMS 2,4 mm), horní plocha bloku ~750 mm. Pixel na bloku ~1,4 mm (bližší lince než plánek makety s 435 mm). Každá kamera vidí čelo, bok a horní plochu.
- **ChArUco značky nejdou přečíst**: na 0,9–1,1 m má buňka kódu 1,5–2 px (potřeba ≥ 4–5 px), ani se zvětšením a laděním `DetectorParameters` (nanejvýš 3 značky ze 44). Rohy šachovnice ale ano: uzavření (morfologie, elipsa 7 px) smaže značky, adaptivní práh (51, −5), `findChessboardCornersSB`/`findChessboardCorners` 10 × 7, zpřesnění `cornerSubPix` na původním obraze. Pořadí rohů se sjednocuje podle barvy rohového pole (deska 11 × 8 má černá pole jen v horních rozích tisku) a směru osy z desky od kamery. Nový skript `tools/experimental/calib_pair.py`.
- Kříž, poloha 1 (A + B): A 70 rohů, reprojekce RMS 0,70 px, deska 0,93 m; B 70 rohů, 0,62 px, 1,11 m. **Rozměr desky ze sterea každé kamery** (nezávisle na kalibraci mezi nimi): úhlopříčka 347,8 / 348,2 mm (má být 346,1, +0,5 %), rozteč rohů 32,5 mm. Poloha B v A: vzdálenost kamer 1471 mm, t = (62, −1124, 947) mm. Reprojekce 0,6–0,7 px je vyšší než čekaná (< 0,3 px): možné prohnutí víka krabice pod deskou, nebo nepřesnost rohů po filtrování.
- **Detekce desky zatím jen v části snímků**: kříž p2_A nenalezena; rovina nalezena jen p2_A a p3_A (A: reprojekce 0,75 a 0,47 px, úhlopříčka ze sterea 359,8 a 358,9 mm, tj. +4 %: podezřelé, ověřit), u B ani jedna, p1_A ne. Snímky jsou v pořádku (deska celá vidět, bez saturace), chyba je v detekci.
- **Kamera B se pohnula** (ne A, jak se uživatel obával). Fázová korelace horní části snímků s vypnutým emitorem (stěny, krabice, stojany; šum ~0,5 px): kříž B p1 → p2 posun **7,1 px**, A p1 → p2 0,5 px; rovina B p1 → p2 **3,5 px**, B p2 → p3 0,4 px, A p1 → p2 → p3 0,6 / 0,5 px. Pohyb při přepojení kabelu na B mezi polohou 1 a 2. Platné dvojice: rovina p2 a p3 + `rovina_blok2_*`; kříž p2 + `maketa2_*` (p1 jen pro starou polohu B). Porovnání bloků začátek/konec se zapnutým emitorem nic neřekne (vzor projektoru je vůči kameře pevný).
- Hodnocení: data použitelná, ale kamery nejsou pevně uchycené a přepojování s nimi hýbe. Uživatel: zatím pracovat s tím, co je; celé se zopakuje s pevně uchycenými kamerami a lepším kabelovým vybavením.
- Další krok: viz HANDOFF.md oddíl 4.

---

## 2026-12-02 – Příprava na dvě kamery (bez měření)
- Maketa rámu: měřítko 0,30 (775 / 2600 mm), kamery ~440 mm nad objektem, úhly jako na rámu ([MAKETA.md](MAKETA.md)).
- `tools/capture_2cam.py`: dvě D457 najednou, stavy emitorů AB / A / B / 0, série nebo střídání po snímcích, náhled. Na serveru bez kamer ověřen jen start a chybová hláška; ověří se u sestavy.
- `tools/make_charuco.py`: ChArUco 11 × 8 polí po 32 mm (352 × 256 mm, A3), `vystupy/kalibrace/charuco_11x8_32mm_A3.pdf`. Detekce na vygenerovaném obrázku: 70 rohů z 70.
- Sdílené funkce snímání přesunuty do `tools/common.py`, čtení `meta.json` pro 1 i 2 kamery do `tools/capture_meta.py`; `dots3d.py`, `fit_stl.py`, `fit_jitter3d.py` mají `--serial` a `--zmin` (maketa je blíž než 0,4 m). Kontrola: fit páru 5 vyšel po úpravě shodně (96,1 %, RMS 1,482 mm, stejná poloha).

## 2026-12-02 – Kolísání teček mezi snímky, nový výpočet středu tečky
- Data: `captures/20261202_142250_prazec_sikmo/`, 8 ms (páry 0–4) a 12 ms (páry 5–9). Čísla `results/jitter_<ref>.json`, `results/fit_<i>_g700.*`; obrázky `vystupy/20261202_142250_prazec_sikmo/` (nová složka, viz níže).
- Otázka (uživatel): „přeskakuje“ kamera na stejném místě se vzdáleností? Nový nástroj `tools/experimental/fit_jitter3d.py`: každá tečka objektu se najde ve všech snímcích stejné scény (do 1,5 px v levém IR) a na STL modelu se zobrazí, jak moc se její změřená vzdálenost mění mezi snímky (σ, „skokan“ = rozpětí nad 5 mm). Nic se nefituje znovu.
- Výsledek s původním středem tečky (12 ms): σ medián 0,50 mm, ale **41 z 202 teček (20 %) jsou skokani**, σ 2–8 mm, rozptýlení po celém objektu, víc vzdálených.
- **Příčina nalezena:** skokan je vždy jeden snímek, kde se střed tečky v *jednom* obraze (levém nebo pravém) posune o 0,3–0,6 px, druhý obraz zůstane. Střed se počítal jako vážený průměr v okně 5 × 5 kolem nejjasnějšího pixelu; když je tečka mezi dvěma pixely, nejjasnější pixel se mezi snímky prohodí, okno se posune o 1 px a střed skočí. Rozptyl x středu: stálé tečky 0,02 px, skokani 0,05 px (levý) a 0,18 px (pravý). Na Z ≈ 1,1 m dá 0,4 px ≈ 9 mm. Je to chyba našeho výpočtu, ne kamery.
- Oprava v `tools/dots3d.py`: `--center gauss` (nově výchozí) = iterovaný vážený průměr s gaussovskou vahou (σ 1,5 px) vystředěnou na odhad středu, okno 7 × 7, bez skoku. Původní `--center box5` zůstává pro srovnání. `fit_stl.py` a `fit_jitter3d.py` mají stejný přepínač.
- Kolísání teček mezi snímky (`fit_jitter3d.py`):

  | střed | expozice | σ medián | σ 90. percentil | skokanů (rozpětí > 5 mm) |
  |---|---|---|---|---|
  | box5 (původní) | 8 ms | 0,45 mm | – | 29 z 196 |
  | gauss | 8 ms | 0,54 mm | 1,55 mm | 13 z 195 |
  | box5 (původní) | 12 ms | 0,50 mm | 3,11 mm | 41 z 202 |
  | **gauss** | **12 ms** | 0,50 mm | **1,37 mm** | **8 z 198** |

  S gauss roste σ plynule se Z podle šumu disparity ~0,05 px (graf `jitter_005_g700_grafy.png`), jak odpovídá kameře. Medián se nezmění (stálé tečky byly dobré i dřív), zmizí ocas.
- Fit se středem gauss (váhy Z0 = 700, přípona `_g700`): 94–97 % bodů do 5 mm (dříve 93–97 %), RMS 1,43–1,57 mm (dříve 1,50–1,71). Opakovatelnost (`fit_compare.py`, 1σ):

  | varianta | skupin | střed 3D box5 → gauss | natočení RMS box5 → gauss |
  |---|---|---|---|
  | 1 snímek, všech 10 | 10 | 0,34 → **0,21 mm** | 0,19 → **0,12°** |
  | 1 snímek, 8 ms | 5 | 0,40 → 0,14 mm | 0,19 → 0,12° |
  | 1 snímek, 12 ms | 5 | 0,27 → **0,19 mm** | 0,16 → **0,08°** |
  | 2 snímky (medián) | 5 | 0,16 → 0,21 mm | 0,07 → 0,11° |

- Hodnocení:
  - Jeden snímek 12 ms: **3σ ≈ 0,6 mm a 0,24°**, v cíli (2 mm a 0,5°) s rezervou. Stále jen opakovatelnost, přesnost neověřena.
  - **Nesrovnalost:** slučování 2 snímků (medián) se s gauss zhoršilo (0,07 → 0,11°) a je teď stejné jako jeden snímek. Vysvětlení: medián dřív hlavně odstraňoval skokany, ty teď nejsou. Odhad z 5 skupin je hrubý; zda slučování pomáhá, ukáže delší série. 8 ms vs. 12 ms je teď na 5 skupinách nerozhodné (střed lepší 8 ms, natočení 12 ms).
- **Výstupy k prohlížení přesunuty mimo `captures/`** (přání uživatele): `vystupy/<měření>/` v kořeni projektu (mimo git, v `.gitignore`), hlavní obrázky přímo tam, obrázky k jednotlivým párům a starší varianty v `detail/`. Čísla a mezivýsledky pro skripty (`json`, `npz`) zůstávají v `captures/<měření>/results/`. Dosavadní obrázky přesunuty, nic nesmazáno.
- **Referenční pohled „naměřeno vs. model“: `vystupy/20261202_142250_prazec_sikmo/view3d_005_g700.*`** (jeden snímek 12 ms, váhy, střed gauss = doporučené nastavení; 96 % bodů do 5 mm, RMS 1,48 mm). Starší `view3d_000` a `view3d_005-006-007-008-009_w700` jsou v `detail/`, rozdíl mezi nimi popsán v [FIT.md](FIT.md) odd. 5.
- Další krok: delší série 30 párů 12 ms (slučování snímků); dvě kamery (čeká na schválení).

## 2026-12-02 – Fit: váhy bodů podle vzdálenosti a sloučení více snímků
- Data: `captures/20261202_142250_prazec_sikmo/`, výsledky `results/fit_<i>_ref.*`, `fit_<i>_w700.*`, vícesnímkové `fit_000-001_w700.*` atd.
- Úpravy `fit_stl.py`: `--weight-z0 Z0` váha bodu (Z0/Z)² ve fitu (σ bodu roste se Z²); `--index 5,6,7` více snímků, každá tečka (spárovaná mezi snímky v levém obraze do 1,5 px) = medián 3D polohy, musí být aspoň v polovině snímků; `--suffix` pro varianty; jemný fit po znovu-segmentaci 30 iterací (reference `_ref` přepočtena se stejným nastavením).
- Metadata snímků (povolená uživatelem) ve všech 10 snímcích konstantní: nastavení se mezi snímky neměnilo, přeskakování disparity není změnou nastavení.
- Výsledek (opakovatelnost polohy, `fit_compare.py`, 1σ):

  | varianta | skupin | střed 3D | vzdálený konec | natočení RMS | natočení max |
  |---|---|---|---|---|---|
  | 1 snímek, bez vah | 10 | 0,38 mm | 1,06 mm | 0,34° | 0,71° |
  | **1 snímek, váhy Z0 = 700** | 10 | 0,34 mm | 0,84 mm | **0,19°** | 0,31° |
  | – jen 8 ms (0–4) | 5 | 0,40 mm | 0,97 mm | 0,19° | 0,35° |
  | – **jen 12 ms (5–9)** | 5 | **0,27 mm** | 0,53 mm | **0,16°** | 0,23° |
  | 2 snímky (medián), bez vah | 5 | 0,41 mm | 1,06 mm | 0,14° | 0,21° |
  | **2 snímky, váhy** | 5 | **0,16 mm** | 0,42 mm | **0,07°** | 0,09° |
  | 3 snímky, váhy | 3 | 0,38 mm | 0,94 mm | 0,11° | 0,13° |
  | 5 snímků, váhy (8 ms vs. 12 ms) | 2 | 0,35 mm | 0,92 mm | 0,09° | 0,09° |

- Hodnocení:
  - **Váhy podle vzdálenosti zlepší natočení ~2×** (0,34 → 0,19°) bez ztráty jinde. 12 ms je lepší než 8 ms. Jeden snímek 12 ms s vahami: 3σ ≈ 0,8 mm a 0,5° → poloha v cíli, natočení na hraně cíle (0,5°).
  - Slučování snímků vypadá užitečně (2 snímky + váhy 0,16 mm a 0,07°), ale skupin je jen 2–5, odhad σ je hrubý a nekonzistentní (3 snímky vyšly hůř než 2). Skupiny po 3 a 5 míchají 8 a 12 ms. **K rozhodnutí potřeba delší série** (např. 30 párů při 12 ms).
  - Medián přes 5 snímků neodstraní odlehlé body na vzdáleném přechodu úplně (`results/view3d_005-006-007-008-009_w700.png`): chyba tam není jen náhodná mezi snímky.
- Nový nástroj `tools/experimental/fit_view3d.py`: STL model v poloze z fitu a na něm body kamery obarvené odchylkou; `results/view3d_<i>.png` (4 pohledy) a `view3d_<i>.html` (interaktivní, otáčení myší, bez internetu). Ověřeno: PNG zkontrolováno, skript HTML prošel kontrolou syntaxe a během s napodobeným prohlížečem (node).
- Další krok: delší série 12 ms pro statistiku slučování snímků; návrh přechodu na dvě kamery (čeká na schválení uživatele).

## 2026-12-02 – Rozbor odchylek fitu ze tří stran, znovu-segmentace
- Data: `captures/20261202_142250_prazec_sikmo/`, všech 10 párů. Výstupy `results/fit_<i>.*`, `fit_<i>_points.npz`, grafy `results/resid_<i>_snimek.png`, `resid_<i>_plochy.png`, `resid_<i>_grafy.png`, čísla `resid_<i>.json`.
- Nový nástroj `tools/experimental/fit_residuals.py` (matplotlib, přidán do `environment.yml`): body obarvené odchylkou ve snímku, odchylky rozložené na plochy modelu (velká plocha, bok = obrysová stěna, čelo), odchylka vs. vzdálenost od hrany, úhel pohledu a vzdálenost od kamery.
- Otázka: proč ve fitu ze tří stran jen 80 % bodů do 5 mm a RMS 1,5 mm (LOG výše).
- Zjištění (pár 0, pak všech 10):
  1. **„20 % bodů mimo“ byla chyba segmentace, ne fitu.** 29 z 36 bodů mimo 5 mm leží na pozadí vlevo nahoře (vyvýšená plocha za objektem uvnitř `--bbox`), ne na objektu. Na objektu bylo mimo 5 mm jen 7 ze 152 bodů.
  2. **Filtr izolovaných bodů vyhazoval vzdálený konec objektu**: na šikmých plochách daleko od kamery jsou tečky řídké (63 bodů v oblasti vyřazeno jako izolované, většina na objektu), naopak hustý shluk pozadí prošel.
  3. Řešení v `fit_stl.py`: **znovu-segmentace** (`--regrow 10`, výchozí): po prvním fitu se vezmou všechny body do 10 mm od ploch modelu natočených ke kameře (a ≥ 5 mm nad podlahou) a jemný fit se zopakuje. Přidá ~49 bodů (vzdálený konec), ubere ~32 (pozadí). Pokrytí modelu v ose y −4..720 mm (předtím ..680).
  4. **Odchylky rostou se vzdáleností od kamery**, ne s blízkostí hrany ani se sklonem plochy (sklony 35–75°, žádný jasný trend):

     | Z [mm] | 600–700 | 700–800 | 800–900 | 900–1000 | 1000–1100 | 1100–1200 |
     |---|---|---|---|---|---|---|
     | RMS do 5 mm (pár 0) | 1,04 | 0,90 | 1,52 | 1,81 | 2,52 | 1,75 |
     | bodů do 5 mm | 100 % | 99 % | 100 % | 94 % | 68 % | 81 % |

     Medián odchylky po délce objektu je kolem nuly (±1,7 mm v malých skupinách), tedy šum, ne posun ani chyba tvaru. Rozptyl odpovídá chybě disparity ~0,1–0,2 px (Z²/(f·B) · Δd). Body bez zpřesnění disparity (`--refine 0`).
  5. **Systematický shluk**: na boku (obrysové stěně) v y ≈ 550–580 mm (začátek rozšíření ke vzdálenému konci, Z ≈ 1,03–1,07 m) 4–6 bodů +8 až +10 mm před modelem, ve všech párech na stejném místě. Nad šumem 0,2 px. Příčina neověřena: odchylka tvaru odlitku od modelu v přechodu, skoro tečný pohled u hrany, nebo chybná spárování.
- Výsledek s `--regrow 10` (10 párů): **93–96 % bodů do 5 mm**, RMS 1,50–1,73 mm. Po plochách (RMS do 5 mm): čelo 0,8–1,5, velká plocha 1,1–1,5, bok 1,8–2,0 mm (bok je nejdál a nejšikměji).
- Opakovatelnost (`fit_compare.py`, 10 párů): střed σ 0,38 mm (3D), bližší konec 0,45, vzdálený 1,06 mm, **natočení RMS 0,34°, max 0,71°**. Bez znovu-segmentace bylo 0,43 mm a 0,23°: poloha stejná, natočení o něco horší, protože přibyly body na vzdáleném konci s velkým šumem a stejnou vahou.
- **Doplnění, shluk v y ≈ 560 mm:**
  - Uživatel změřil odlitek podle `results/mereni_odlitku.png` (A–D od čel po horní hraně, E tloušťka středu): **rozměry sedí s modelem na ±2–3 mm**. To dá na svahu přechodu nejvýš ~2 mm odchylky, ne 8–10 mm → chyba tvaru to není.
  - Odlehlé body v přechodu (y 500–620 mm, Z ≈ 1,03–1,10 m) **nejsou stále tytéž tečky**: tytéž pixely mají v páru 0 (8 ms) +9 až +10 mm, v páru 5 (12 ms) ~0 mm nebo se nespárovaly (`results/shluk_8ms_vs_12ms.png`). Počet > 5 mm na pár: 8 ms 2–8 z 16–19, 12 ms 0–5 z 16–20. Odpovídá chybě disparity ~0,5 px (17,7 mm/px na 1,05 m), převážně směrem ke kameře (31 z 35).
  - Kontrast teček v oblasti je nižší než na zbytku objektu (8 ms: 30 vs. 48, 12 ms: 38–68 vs. 66); u špatných teček ale nižší není, souvislost s jasem jednotlivé tečky neprokázána. Skok hloubky v okně párování (okraj obrysu) vysvětluje jen část (body se skokem 30–100 mm: 9 % mimo 5 mm vs. 5 % bez skoku).
  - Závěr: oblast s přerušovaně chybnou disparitou (vzdálená, slabší tečky, strmý zakřivený přechod), ne systematická chyba. 12 ms je lepší než 8 ms. Fit ji odřízne prahem 5 mm; pomůže vážení podle šumu, delší expozice, kamera blíž.
- Hodnocení: otázka zodpovězena. Skutečné odlehlé body jsou pozadí ve výřezu a řídké body daleko; na objektu je 93–96 % bodů do 5 mm. Hlavní zdroj RMS je přesnost bodů bez zpřesnění disparity, rostoucí se Z². Další zlepšení: vážit body podle očekávaného šumu (∝ 1/Z⁴), zpřesnění disparity se sklonem plochy, kamera blíž; prověřit shluk v y ≈ 560 mm (změřit odlitek, kde začíná rozšíření).

## 2026-12-02 – Testovací objekt, pohled na tři strany, fit STL modelu
- Sestava: kamera **342622302764** (ne …751 jako dosud), šikmo shora nad koncem objektu. Objekt leží na podlaze **na boku** (osa x modelu, šířka 157 mm, míří nahoru), pod konci papíry. Vidět: bližší čelo, jeden dlouhý bok a horní plocha po celé délce, objekt v Z ≈ 0,6–1,0 m. Y8 + vestavěná hloubka 1280×720, 360 mW, 8 ms (páry 0–4) a 12 ms (páry 5–9). Poznámka v `meta.json` zůstala s „...“, které čelo je ke kameře, není zapsáno.
- Data: `captures/20261202_142105_sikmo_nahled/` (náhled, 7 párů 4–34 ms), `captures/20261202_142250_prazec_sikmo/` (série). Výsledky `results/fit_000..009.*`, `results/dots3d_007.*`.
- Očekávání (návrh v sezení): body na všech třech osách modelu, RMS ~1 mm, poloha mezi páry < 0,5 mm a < 0,1°.
- Postup: `fit_stl.py --bbox 520,230,930,570 --up 0.08,-0.82,-0.56 --model-up x --iso 3,40 --refine 0 --shifts` po 50 mm (−300..300); pozadí = podlaha (RANSAC, normála 0,08/−0,82/−0,56, Z ≈ 743 mm); objekt ~245 bodů, po filtru izolovaných ~180.
- Úpravy `fit_stl.py` během vyhodnocení (každá na základě selhání):
  - filtr izolovaných bodů nastavitelný (`--iso`): při šikmém pohledu jsou tečky na plochách řidší, výchozí „6. soused do 25 mm“ nechal z 247 bodů 38,
  - `--model-up x`: objekt leží na boku, start s osou z nahoru byl natočený o 90°,
  - starty posunuté podél délky (`--shifts`), hrubý ICP s 8 000 body modelu, jemný jen pro 3 nejlepší. Správnou polohu najde jen start do ~±50 mm od ní; s krokem 150 mm pár 3 skončil v chybné poloze (33 % bodů),
  - **chyba: polovina startů byla zrcadlová** (rotace s det −1), ICP zrcadlení zachoval a zrcadlový model se díky symetrii objektu vešel do bodů stejně dobře. Opraveno, starty jsou jen vlastní rotace (2 orientace kolem svislé osy). Týká se i 2026-12-01: tehdy vybraný fit páru 7 byl zrcadlový (92,5 %, RMS 0,93 mm), nezrcadlový start dal 91,6 %, RMS 0,90 mm, závěr se nemění.
- **Zpřesnění disparity oknem na šikmých plochách škodí** (pár 7, stejné body a starty):

  | zpřesnění | body do 5 mm | RMS |
  |---|---|---|
  | NCC 41 px (výchozí `dots3d`) | 61 % | 2,46 mm |
  | NCC 23 px | 77 % | 2,29 mm |
  | **bez** | **80 %** | **1,60 mm** |

  Okno předpokládá plochu kolmou ke kameře; na šikmé ploše se disparita uvnitř okna mění, čelo má v obraze jen ~45 px.
- Výsledek (bez zpřesnění, 10 párů):
  - všech 10 párů ve správné poloze, 79–81 % bodů do 5 mm, **RMS 1,40–1,68 mm** (8 ms 1,40–1,58, 12 ms 1,51–1,68),
  - pokrytí modelu body (1.–99. percentil): x −28..90 (svislý směr: horní plocha + bok), y −4..680 (bližší čelo až ~100 mm před vzdáleným koncem), z −3..95 → **body na všech třech osách, podélný posun určen**,
  - opakovatelnost (`tools/experimental/fit_compare.py`, 10 párů): σ středu X/Y/Z 0,24/0,27/0,23 mm (3D 0,43 mm), bližší konec 0,37 mm, vzdálený konec 1,0 mm, natočení RMS 0,23°, max 0,42°. 8 ms samotné: 3D 0,38 mm, 0,20°,
  - 1 z 10 párů (7) skončil v poloze otočené o 180° (stejně dobrý fit, 80,4 %), symetrii nelze z dat rozhodnout,
  - hrany modelu promítnuté do IR (`fit_000.png`) sedí na obrysu objektu včetně zúžení.
- Hodnocení: pohled na tři strany určí polohu ve všech osách, splněno. Opakovatelnost polohy středu 3σ ≈ 1,3 mm, natočení 3σ ≈ 0,7° (cíl ≤ 2 mm, ≤ 0,5°): pozice v cíli, natočení zatím ne. Je to jen opakovatelnost jedné kamery, ne absolutní přesnost. Horší než očekávání: RMS 1,5 mm místo ~1 mm a 20 % bodů mimo 5 mm (příčina neověřena: hrany, body u podlahy, chybná spárování ~2 %). Fit je křehký na počáteční polohu (oblast konvergence ~±50 mm podélně).
- Jiné: metadata snímků (`actual_exposure`, `frame_laser_power`) chodí, protože je uživatel 2026-12-02 na notebooku povolil (ne rozdíl kamer, opraveno). Ve všech 10 snímcích konstantní: 8000/12000 µs, gain 16, 360 mW, emitor zap., L a P stejné číslo rámce, rozestup snímků 100–133 ms.
- Doplnění (uživatel): na objektu žádná nálepka není (moje „nálepka SUS“ na bližším čele byla chybná interpretace snímku). Podle povrchu je **horní strana odlitku ta plocha vpravo dole v obraze** (svislá plocha natočená ke kameře); levé a pravé čelo rozlišit nejde.
- Model `test_object_model.stl` je souměrný při otočení o 180° kolem každé ze tří os i při zrcadlení v z (hranol s obrysem souměrným v x i y, bez úkosů; odchylka na úrovni vzorkování, medián 1,4 mm jako vzorky proti sobě). Geometrie tedy čela ani horní a spodní stranu odlitku nerozliší. Konvence pro tuto sérii: **horní strana odlitku = plocha z = 0 modelu** → páry 0–6, 8, 9 ji mají ke kameře (normála −z míří vpravo dolů ke kameře), pár 7 je stejná poloha s prohozeným označením, ne chyba.
- Další krok: rozbor zbytků fitu po plochách (kde je 20 % bodů mimo), robustnější počáteční poloha, zrychlení. Pro rozlišení čel značka na jednom konci (fáze 0, referenční značky).

## 2026-12-01 – Testovací objekt, jedna viditelná plocha, první fit STL modelu (pokus mimo plán)
- Sestava: kamera 341522302751 **zboku** (podle uživatele), testovací objekt („rybí kost“, `test_object/test_object_model.stl`) nejspíš leží na boku, takže ke kameře míří jeho velká plocha s obrysem rybí kosti. Za objektem zeď (Z 0,7–0,9 m, ke kameře natočená), pod konci papíry, na ploše nálepky. Y8 + vestavěná hloubka 1280×720, 360 mW, 8 a 12 ms, 5 párů každá. Plocha objektu v Z ≈ 0,53–0,59 m.
- Data: `captures/20261201_144111_pražec_nahled/`, `captures/20261201_144146_prazec/` (páry 5–9 = 12 ms). Zpracování zatím skripty mimo repozitář (segmentace + ICP), ne v `tools/`.
- Postup: `dots3d` (zpřesnění 41 px) → zeď jako největší rovina → objekt = body ≥ 30 mm před zdí v oblasti objektu (439 bodů) → ICP bod–rovina proti 40 000 bodům ze STL, práh 80 → 5 mm, 4 počáteční natočení, jen plochy modelu natočené ke kameře.
- Výsledek (páry 7 a 9, 12 ms):
  - 92–93 % bodů objektu na modelu do 5 mm, **RMS 0,9 mm**, medián 0,74 mm,
  - poloha mezi páry 7 a 9 shodná na 0,2 mm,
  - **všechny shodné body leží na jedné velké ploše s obrysem rybí kosti** (horní, resp. symetrická spodní plocha modelu), na bocích 5 bodů, na čelech 0 → vzdálenost a náklony plochy určené, **posun v rovině plochy a natočení kolem její normály ne**: body pokrývají Y 24–748 z 0–775 mm, model po ploše klouže (podélně ~±25 mm). Pár 5 skončil v poloze otočené o 180° (symetrie objektu).
  - Chybný start fitu nalepil body na odvrácené plochy modelu; nutná podmínka, že plocha modelu míří ke kameře.
- Hodnocení: řetězec snímek → body → fit modelu funguje, plochy sedí pod 1 mm. Pohled, ve kterém je vidět jen jedna rovná plocha objektu se svislými stěnami, ale neurčí polohu v rovině této plochy; potvrzuje předpoklad v PLAN.md, oddíl 4 (tvarové rozdíly). Řešení: šikmý pohled, ve kterém jsou vidět tři strany (velká plocha, dlouhý bok, čelo), nebo dvě kamery; fit hran/obrysu v IR obraze; referenční značky (vyřeší i symetrii 180°); u W49 pomohou skloněné boky (11°) a zkosení (20°).
- Další krok (uživatel): kamera šikmo nad rohem objektu, vidět tři strany.

## 2026-12-01 – K3 – zeď jako rovina, srovnání s vestavěnou hloubkou, zpřesnění disparity
- Sestava: kamera 341522302751, Y8 + vestavěná hloubka Z16 1280×720 @ 30, laser 360 mW, 6 a 8 ms, 5 párů každá. Zeď ~7° od kolmice, Z ≈ 0,87 m, malý kus betonu u zdi (Z ≈ 0,70 m), vlevo dole předměty. Zeď není ověřeně rovná.
- Data: `captures/20261201_142812_deska/` (páry 5–9 = 8 ms). Vestavěná hloubka platná na 70 % pixelů.
- Výsledek (oblast zdi bez betonu a předmětů, RANSAC 10 mm):

  | metoda | bodů | RMS od roviny | plynulá složka (tvar) | lokální zbytek |
  |---|---|---|---|---|
  | vestavěná hloubka D457 (na pixel) | husté | 3,5 mm | – | 5,8 mm |
  | naše tečky, střed tečky | 1 611 | 3,8 mm | 1,6 mm | 3,4 mm |
  | naše tečky + NCC zpřesnění 23 px | 1 625 | 2,2 mm | 1,6 mm | 1,4 mm |
  | **naše tečky + NCC zpřesnění 41 px** | 1 628 | **1,9 mm** | 1,6 mm | **0,85 mm** |

  - Lokální chyba „středu tečky“ (3,4 mm) je statická, opakuje se mezi snímky (časový šum ~1 mm). Příčina nejspíš laserová zrnitost (speckle): tečka vypadá v L a P jinak. NCC přes okolí s více tečkami ji průměruje.
  - Plynulá složka 1,6 mm je stejná u všech variant a podobná ve vestavěné hloubce (korelace 0,61): nejspíš tvar zdi, případně společná tovární kalibrace. Bez ověřeně rovné desky nerozlišeno.
  - Naše vs. vestavěná hloubka na stejných pixelech: medián rozdílu **+0,6 mm**, beton 697,6 vs. 697,0 mm. Měřítko obou metod sedí.
- Změna: `dots3d.py --refine 41` (výchozí). Celá zeď (RANSAC 5 mm): 2 074 bodů, RMS 1,81 mm (bez zpřesnění 1 657 bodů, 2,55 mm). Čas zpřesnění v Pythonu 1,4 s, zrychlit později.
- Hodnocení: kritérium K3 (RMS v jednotkách mm na ~1 m, shoda s vestavěnou hloubkou) splněno. Otevřené: velké okno 41 px (~5 cm na 1 m) rozmazává hrany, ověřit na hranách objektu; chybná spárování (~2 %).

## 2026-12-01 – K2b – vzor projektoru na betonu
- Sestava: kamera 341522302751, Y8 1280×800 @ 30, gain 16, **laser 360 mW**, rozsvíceno. Malý kus betonu (stejný materiál jako testovací objekt) stojí před zdí, v obraze ~50 × 150 px (x 650–700, y 450–600), tj. ~4 × 11 cm čelní plochy. Podle 3D bodů je v Z ≈ 0,73 m (ne 1 m).
- Data: `captures/20261201_141738_beton_nahled/` (6 párů 5,7–32 ms), `captures/20261201_141833_beton_emitor/` (emitor vyp./zap. × 2–33 ms × 3).
- Výsledek (levý IR, oblast betonu vs. světlá zeď vedle):

  | exp. [ms] | beton: jas bez emitoru | beton: výška tečky | beton: výška / σ | beton: saturované tečky | zeď: výška tečky | zeď: saturované tečky |
  |---|---|---|---|---|---|---|
  | 4 | 27 | 48 | 191 | 0 | 90 | 0 |
  | 8 | 38 | 90 | 228 | 0 | 124 | 1 |
  | **12** | 49 | **124** | **278** | 0 | 103 | 23 |
  | 16 | 61 | 133 | 256 | 0 | 70 | 148 |
  | 24 | 83 | 120 | 206 | 0 | 24 | 360 |
  | 33 | 108 | 93 | 149 | 21 | 13 | 395 |

  - Beton odráží méně než světlá zeď (výška tečky při 8 ms 90 vs. 124), ale výrazně víc než černá krabice. Tečky na betonu se saturují až při 33 ms, zeď už od 8–12 ms. Souhlasí s náhledem uživatele (beton červený až ~32 ms, okolí od ~22 ms).
  - 3D (`dots3d.py`, páry 36–38 = 12 ms): na betonu spárováno všech 24 teček, Z = 733 mm. Čelní plocha: rovina RMS **1,6–1,7 mm**. Opakovatelnost mezi 3 snímky: disparita σ 0,02 px (~0,2 mm), tedy RMS je systematická (povrch betonu, posun středu tečky), ne šum.
- Hodnocení: vzor na betonu je dobře vidět. **Pro beton v rozsvícené laboratoři: 360 mW, 12 ms** (optimum poměru k šumu). Když jsou v záběru světlé plochy, které nesmí saturovat, 8 ms.
- Poznámka: kus je malý (24 teček), na rozložení chyby po ploše nestačí; to až na testovacím objektu.

## 2026-12-01 – K3 – první 3D body vzoru (`tools/dots3d.py`)
- Data: `captures/20261201_140636_laser360/`, páry 15–17 (laser 360 mW, 8 ms, krabice u zdi). Výstup v `results/dots3d_015.*`.
- Metoda: tečky = lokální maxima jasu nad mediánem okolí 9×9, střed váženým průměrem 5×5; párování po řádcích (Y8 rektifikovaný), disparita 15–156 px (Z 0,4–4 m), výběr NCC okolí, kontrola L→P i P→L; Z = f·B/d.
- Velikost okna NCC (páry 15 a 16 stejné scény):

  | okno | spárováno | stejná disparita v obou snímcích | šum disparity σ | body Z > 1,1 m (chybné) |
  |---|---|---|---|---|
  | 15 px | 3 013 | 95,1 % | 0,064 px | 239 |
  | **23 px** | 3 838 | 99,5 % | 0,087 px | 79 |
  | 31 px | 3 861 | 99,7 % | 0,088 px | 79 |

  Okno 15 px obsahuje skoro jen jednu tečku a ty vypadají všechny stejně (u 2/3 párů měl i druhý kandidát NCC > 0,9). Jednoznačné je až uspořádání sousedních teček → okno **23 px**.
- Výsledek (pár 15, okno 23 px, min. NCC 0,6): L 5 014 / P 5 127 teček, **spárováno 3 540**, rozdíl řádků L–P medián 0,18 px. Hloubky 0,4–1 m odpovídají scéně, ~2 % bodů dál než 1,1 m jsou chybná spárování. Čas v Pythonu: detekce 0,13 s, párování 0,64 s.
- Rovina (RANSAC 5 mm, boční stěna šikmo, Z ≈ 0,6 m): 1 254 bodů, **RMS 1,9 mm**; časový šum disparity 0,087 px odpovídá jen ~0,5 mm. Odchylky mají pravidelný tvar (střed nad rovinou, kraje pod, ±2–3 mm): buď nerovná zeď, nebo systematika kamery. Nelze rozlišit bez známé rovné desky.
- Hodnocení: řetězec tečky → páry → 3D body funguje. Přesnost zatím neověřena.
- Další krok: rovná deska kolmo ke kameře na ~1 m, nasnímat i vestavěnou hloubku (`capture_ir.py --depth`), srovnat rovinnost a hloubku obou metod. Zbavit se chybných spárování (jednoznačnost, kontrola sousedů).

## 2026-12-01 – K2a – výkon laseru a okolní světlo
- Sestava: stejná scéna i kamera jako série `140239` (krabice, Z ≈ 1 m), nic se nehýbalo.
- Data: `captures/20261201_140636_laser360/` (laser 360 mW, rozsvíceno), `captures/20261201_140728_zhasnuto/` (laser 150 mW, zhasnuto).
- Výsledek (výška tečky = medián jasu tečky nad okolím, σ = časový šum ze 3 snímků):

  | podmínky | exp. [ms] | jas bez emitoru | výška tečky | výška / σ | max. px |
  |---|---|---|---|---|---|
  | rozsvíceno, 150 mW | 12 | 71 | 80 | 160 | 251 |
  | rozsvíceno, **360 mW** | 4 | 34 | 66 | 197 | 237 |
  | rozsvíceno, **360 mW** | **8** | 52 | **116** | **243** | 255 |
  | rozsvíceno, 360 mW | 12 | 71 | 115 | 213 | 255 |
  | zhasnuto, 150 mW | 12 | 23 | 85 | 292 | 243 |
  | zhasnuto, 150 mW | 24 | 31 | 144 | 356 | 255 |

  - Laser 360 mW dává při stejné expozici ~2× vyšší tečky. Stejného kontrastu jako 150 mW / 12 ms dosáhne už za 4 ms, nejlepší kontrast při rozsvícení je 360 mW / 8 ms.
  - Zhasnuto: jas bez emitoru klesne ~3× (12 ms: 71 → 23), tečky lze exponovat déle bez saturace a poměr k šumu je ~2× lepší než při rozsvícení.
  - Černá matná krabice zůstává slabá ve všech variantách (výška ~15–30, bílá ~100–150): limituje odrazivost povrchu, ne nastavení.
- Hodnocení: okolní světlo ubírá kontrast vzoru zhruba na polovinu, silnější projektor a kratší expozice to vrací. **Pro linku (denní světlo v hale):** vyšší výkon projektoru + krátká expozice, případně úzkopásmový filtr na vlnovou délku projektoru. Doplnit do seznamu pro fázi 6.
- Nastavení pro další práci (rozsvícená laboratoř): **laser 360 mW, expozice ~6–8 ms**, na betonu ověřit v K2b.

## 2026-12-01 – K2a – vzor projektoru na krabici, emitor × expozice
- Sestava: kamera 341522302751, FW 5.17.3.10, Y8 1280×800 @ 30, gain 16, laser 150 mW, ruční expozice. Scéna: bílá krabice s potiskem a černá krabice (Jetson) u zdi, Z ≈ 1 m, rozsvíceno.
- Data: `captures/20261201_135819_nahled/` (3 páry 5,7 / 8 / 11,3 ms, emitor zap.), `captures/20261201_140239_emitor_zap_vyp/` (emitor vyp./zap. × 1–33 ms × 3 páry). `capture_ir.py` na kameře poprvé, funguje (náhled i série).
- Očekávání: vzor viditelný, optimum expozice před saturací teček.
- Výsledek (levý IR, „výška tečky“ = jas tečky nad mediánem okolí 9×9 px):

  | exp. [ms] | teček v obraze | výška tečky (medián) | časový šum σ | max. px |
  |---|---|---|---|---|
  | 1 | 2 001 | 10 | 0,15 | 53 |
  | 4 | 5 397 | 29 | 0,28 | 183 |
  | 8 | 5 401 | 57 | 0,41 | 239 |
  | **12** | **5 400** | **80** | 0,50 | 251 |
  | 16 | 5 489 | 85 | 0,56 | 255 |
  | 24 | 6 749 | 64 | 0,61 | 255 |
  | 33 | 9 491 | 33 | 0,54 | 255 |

  - Teček je v celém záběru ~5 400 (průměrná rozteč ~14 px, na 1 m ≈ 2 cm). Nad 16 ms se tečky saturují: výška klesá a počet „teček“ roste o falešné detekce.
  - Bez emitoru ~250 „teček“ = textura scény (potisk, hrany), vzor projektoru není vidět → emitor se zapíná/vypíná správně.
  - Na černé krabici jsou tečky slabé (výška ~10–20 nad pozadím ~20), na bílé ~100. Tmavé a světlé plochy v jednom záběru jsou kompromis.
  - **Okolní světlo tvoří většinu jasu:** bez emitoru jas roste s expozicí stejně (8 ms: 52 bez emitoru vs. 61 s emitorem). Vzor přidává jen část signálu a zbytek dynamického rozsahu zabírá osvětlení místnosti.
  - Metadata snímků (skutečná expozice, výkon laseru) na Windows nechodí, nastavení se zapisuje ze `get_option`.
- Hodnocení: vzor zachycen, optimum pro tuto scénu **~12 ms** (souhlasí s volbou 11,3 ms v náhledu). Pro beton se určí zvlášť (K2b).
- Další krok: K3 nad páry z 12 ms; volitelně test laseru 360 mW a scény se zhasnutým světlem.

## 2026-12-01 – K1 – aktualizace firmwaru
- Obě D457 aktualizovány na FW **5.17.3.10** přes RealSense Viewer 2.59.2. Důvod: SDK 2.59.1 pro D455 USB (tak se D457 v USB režimu hlásí) vyžaduje 5.17.3.10 nebo novější; předtím 5.17.0.10 (…751) a 5.15.1.55 (…764).
- Ověření po aktualizaci (data: `captures/20261201_134029_ir_stream_test/` (…751), `captures/20261201_134054_ir_stream_test/` (…764), stejné běhy i v `…133722…` a `…133747…`):
  - obě FW 5.17.3.10, USB 3.2, každá na vlastním řadiči,
  - 20 s: 601 / ~600 párů, 30,04 FPS, 0 ztrát, posun L/P 0,0 ms,
  - intrinsiky L/P a extrinsika L→P **bit po bitu shodné** s hodnotami před aktualizací, seznam IR profilů Y8/Y16 shodný,
  - snímky stejné scény mají stejný jas a saturaci jako před aktualizací.
  - Pozor: při zapnuté autoexpozici `get_option(exposure)` nevrací skutečnou expozici (před aktualizací 33 000 µs, po ní 8 500 µs při stejném jasu obrazu). Skutečnou expozici brát z metadat snímku, nebo snímat s ruční expozicí (`capture_ir.py` to tak dělá).
- Hodnocení: aktualizace v pořádku, K1 uzavřeno.

## 2026-12-01 – K1 – obě kamery, režimy IR
- Sestava: notebook (DESKTOP-CNQH821), obě D457 připojené, každá na vlastním USB řadiči (AMD USB 3.10, různá PCI zařízení), obě USB 3.2. Y8 1280×800 @ 30, emitor zap. (laser 150), autoexpozice, 60 s, kamera namířená volně do místnosti.
- Data: `captures/20261201_121423_ir_stream_test/` (342622302764), `captures/20261201_121617_ir_stream_test/` (341522302751), starší pokusy z 2026-11-23 ve stejném tvaru (`..._170133_...` je bez report.json, běh přerušen).
- Výsledek:
  - obě kamery 1801 / ~1800 párů, 30,01 FPS, 0 ztracených snímků, posun časů L/P 0,0 ms; základna 95,02 mm (…764) a 95,06 mm (…751),
  - firmware různý: …751 5.17.0.10, …764 5.15.1.55; SDK doporučený FW neuvádí,
  - IR profily (obě stejné): Y8 1280×800 @ 15/30, Y8 1280×720 @ 5/15/30, Y8 848×480 až 90 FPS; Y16 jen 1280×800 a 640×400 @ 15/25,
  - **Y8 je továrně rektifikovaný:** intrinsiky L a P shodné, zkreslení 0, rotace L→P jednotková, posun jen v X. Y16 (nerektifikovaný, kalibrační) zatím netestován,
  - fx = 655,66 px pro 1280×800 → GSD 1,53 mm/px na Z = 1 m (plán počítal s fx ≈ 640–675),
  - autoexpozice v místnosti dojela na 33 ms (maximum pro 30 FPS), gain 16; blízké plochy saturované 0,7–5,6 % pixelů,
  - vzor projektoru je vidět, výrazně na blízkých plochách, slabě na stěnách v dálce,
  - teploty (ASIC, projektor) kamera přes SDK neposkytla.
- Hodnocení: K1 splněno pro obě kamery.
- Další krok: K2 s ruční expozicí na betonu, Z ≈ 1 m.

## 2026-11-23 – K1 – IR stream jedné kamery
- Sestava: notebook, obě D457 připojené, test na první nalezené. Y8 1280×800 @ 30, emitor zap., 60 s
- Data: `captures/20261123_165657_ir_stream_test/` (zatím jen na notebooku)
- Očekávání: 0 ztracených snímků
- Výsledek: kamera 341522302751, USB 3.2. 1801 párů / ~1800 očekávaných, 30,01 FPS, ztráty ir1 0, ir2 0, neúplné sady 0, timeouty 0. Základna L–P 95,06 mm, posun časů L/P 0,0 ms (snímky L a P jsou synchronní).
- Hodnocení: splněno pro tuto kameru.
- Problém: `usb_diagnose.py` na notebooku s oběma kamerami spadl na timeout 120 s. Opraveno (hromadný dotaz na Windows, při chybě se vypíše aspoň SDK), na serveru doběhne za ~10 s, na notebooku neověřeno.
- Další krok: znovu `usb_diagnose.py`, test druhé kamery podle sériového čísla, pak K2.
- Doplnění: `usb_diagnose.py` (po první opravě) na notebooku znovu timeout cesty přes huby, ale SDK vidí obě kamery na USB 3.2: 341522302751 FW 5.17.0.10, 342622302764 FW **5.15.1.55**, tedy různý firmware. Skript přepracován: řadič každé kamery jedním rychlým dotazem, cesta přes huby jen s `--hubs`.

## 2026-11-23 – K0 – git a prostředí
- Git: v repozitáři jen kód a dokumentace, data (`captures/`, `calib/`, `test_object/`, `media/`, modely) vyloučená v `.gitignore`.
- `environment.yml` (conda `beton`): Python 3.12, pyrealsense2 2.59.1, numpy 2.5.4, opencv 5.0.0. Na serveru vytvořeno a ověřeno (importy OK). `requirements.txt` zrušen.
- Nový `tools/ir_stream_test.py` pro K1. Na serveru bez kamery ověřeno jen chování „kamera nenalezena“.
- Další krok: na notebooku klon, prostředí, `ir_stream_test.py` s jednou D457.

## 2026-11-23 – Organizace – struktura repozitáře a první krok
- Úkoly: měřicí setup (fáze 0), kamery, zachycení vzoru a jednoduchá 3D rekonstrukce z obou IR jedné D457 (fáze 1 + začátek 3b). Detail v [TASKS.md](TASKS.md).
- Struktura: `experiment/` → `docs/`, přidány README.md, CLAUDE.md, docs/TASKS.md, docs/DATA.md, .gitignore. Smazány duplicitní kopie PLAN.md a test_object_model.stl v kořeni (byly bajtově shodné). YOLO skripty a record.py přesunuty do `tools/legacy/`, podklady do `media/`.
- Zjištěno: systémový Python nemá pyrealsense2, je třeba `.venv`.
- Další krok: K1 v TASKS.md (otevřít obě kamery, výpis profilů).

## 2026-11-11 – Plán – verze 2
- Doplněna tolerance robota (±5 mm, ±3°) a rozpočet chyb. Návrh cíle měření: 3σ ≤ 2 mm a ≤ 0,5°.
- Upravená reference (posuvka, pravítko, úhelník, dorazy), nalepené značky místo otvorů, betonový objekt, laboratoř, tuhý profil, tištěný ChArUco.
- Přidány metriky spolehlivosti (nepoznané chybné fity) a srovnání s vestavěnou hloubkou D457 jako zástupcem hotové 3D kamery.
- Další krok: fáze 0 (značky, dorazy, rozměry objektu), fáze 1 (akvizice) a fáze 3a (simulace) mohou běžet souběžně.

## 2026-11-11 – Plán – verze 1
- Sepsán plán experimentu. Testovací objekt a pražec W49 analyzovány ze STL.
- Další krok: odpovědi na otevřené otázky v PLAN.md, oddíl 6. Fáze 0 (objekt, reference) a 3a (simulace) mohou začít souběžně.
