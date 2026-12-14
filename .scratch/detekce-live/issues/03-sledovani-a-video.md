# 03: Sledování a přehrání videa

**What to build:** Simulace živého obrazu: video z 2026-12-11 (~1030 snímků, snímek A spárovaný se snímkem B nejbližším časem) se přehraje snímek po snímku do lokalizátoru, který nevidí budoucí snímky. Na začátku detekce, pak sledování od poslední polohy (ze dvou souměrných poloh ta bližší k předchozímu snímku), při ztrátě znovu detekce. Uživatel dostane spolehlivost proti dosavadnímu fitu videa, počet falešných poloh a nových detekcí, časy a obrázky.

**Blocked by:** 02 (Detekce na 13 polohách série)

**Status:** done

- [x] Přehrání v pořadí snímků, lokalizátor má v paměti jen poslední polohu
- [x] Podíl snímků do 5 mm a 1° od reference (modulo 180°); cíl ≥ 99 %
- [x] Počet a seznam falešných poloh (cíl 0), počet a místa nových detekcí
- [x] Podle rozhodnutí uživatele (2026-12-14, PLAN oddíl 8) úspěch a falešné polohy proti fitu bez desky ze startu v dosavadní poloze videa: 1030 / 1030, 0 falešných poloh; rozdíl od dosavadního fitu vedle, snímky 176, 180, 288 = výkyv reference
- [x] Čas na snímek zvlášť pro detekci a pro sledování (jen informativně)
- [x] Obrázky začátku, středu, konce a nejhorších snímků, prohlédnuté
- [x] Zápis do `docs/LOG.md` s odkazem na data, aktualizace `docs/TASKS.md`

## Comments

**2026-12-14 (implementace):** `tools/experimental/detekce_live.py video --data F:/beton_snimani` → `vystupy/detekce_live/video/` (`video.md`, `video.json`, `video.png`, `obrazky/`). Jeden lokalizátor, 1030 snímků v pořadí, jen tečky okamžiku, v paměti jen poslední poloha. Přehrání 242 s; dva běhy dají stejné polohy.

- `Lokalizator.lokalizuj`: s poslední polohou `sledovani` (fit_near ze startu v poslední poloze, ze dvou souměrných poloh bližší k poslední), při ztrátě detekce na tomtéž snímku. Ztráta: < 100 bodů, < 70 % do 5 mm, nebo okolí + za modelem > 65 (`SLED`). Body před modelem se ve sledování nepočítají (ruce). Data: okolí + za max 29, před max 11, takže by prošla i plná kontrola; vyřazení „před“ je pojistka.
- **Proti referenci 1027/1030 (99,7 %), proti (b) 1030/1030; nenalezeno 0.** Detekce jen na snímku 0 (3,2 s), pak 1029× sledování bez ztráty. Sledování medián 0,23 s, p95 0,32 s, max 0,69 s (1 jádro).
- **Nesrovnalost:** 3 „falešné polohy“ (snímky 176: 1,25°, 180: 1,21°, 288: 1,04°) jsou od (b) ≤ 0,06°; (b) je od reference o totéž → špičky reference (fit s deskou), ne chyba sledování. Proti (b) falešné polohy 0. Rozhodnutí pro uživatele: počítat video proti (b) jako sérii?
- Samostatná detekce na každém 10. snímku (103, bez paměti): 103/103 OK, 0 falešných, rozpor max 32 → detekce funguje i s rukama na bloku. Cesta „ztráta → detekce“ se ve videu nespustila (blok vidět stále).
- Obrázky 0, 515, 1029, 176, 180, 288, 272, 161 prohlédnuty: obrys sedí v obou kamerách.

**2026-12-14 (po code review, rozhodnutí uživatele):** Video se počítá proti (b) = fit bez desky ze startu v dosavadní poloze videa, stejně jako série (PLAN oddíl 8). Nástroj upraven (`video.md`: úspěch a falešné polohy proti (b), odchylka od dosavadního fitu vedle, oddíl „Výkyvy reference“; graf obě odchylky). Přepočet `vystupy/20261214_120138_detekce_live_video/`: **1030 / 1030 proti (b), 0 falešných poloh**, proti dosavadnímu fitu 1027 / 1030; výkyvy reference (b od dosavadního fitu > 1°) přesně snímky 176, 180, 288. Polohy, kvalita a druh výsledku po snímcích shodné s předchozím během. Odchylka od (b) se teď počítá z nezaokrouhlené polohy (dřív ze zaokrouhlené na 6 míst → umělých až 0,07°), proto se `od_b` liší o ≤ 0,07° na 539 snímcích. Medián od (b) 0,00 mm / 0,00°, po snímku 0 max 0,47 mm / 0,22° (pozor: v LOG úkolu 03 uvedené „od (b) po snímku 0 ≤ 0,06° a 0,00 mm“ platilo jen pro snímky 176, 180, 288, ne pro celé video; i starý výstup má max 0,47 mm / 0,23°). Samostatná detekce 103 / 103 proti (b). Obrázky z výsledku (režim `obrazky`) `vystupy/20261214_121221_detekce_live_obrazky/` včetně 176, 180, 288, prohlédnuté.
