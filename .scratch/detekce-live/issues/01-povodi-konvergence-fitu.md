# 01: Povodí konvergence fitu

**What to build:** Uživatel zjistí, jak daleko smí start ležet od skutečné polohy, aby fit ještě skončil správně. V každé ze 13 poloh série z 2026-12-11 (model `mesh_v2026`, body obou kamer, bez desky ChArUco) se fit spustí z náhodně posunutých a natočených startů (posun 0–80 mm, natočení 0–30°) a výsledek se porovná s referencí (dosavadní fit AB ze série), modulo souměrná poloha. Výsledkem je tabulka úspěšnosti podle velikosti posunu a natočení a z ní požadavek na přesnost detekce a počet startů.

**Blocked by:** None (can start immediately)

**Status:** done

- [x] Fit převzatý ze stávajícího nástroje pro otáčení bloku beze změny (dosavadní výsledky se nemění), výběr bodů bez desky
- [x] Pro každou polohu série a každou úroveň poruchy dost náhodných startů (pevné semínko, reprodukovatelné)
- [x] Tabulka: podíl fitů do 5 mm a 1° od reference podle posunu a natočení, zvlášť pro posun podél délky, napříč a svisle
- [x] Závěr: největší porucha, při které je úspěšnost ≥ 95 %, a z toho požadavek na detekci (mm, st) a navržený počet startů
- [x] Výstup do `vystupy/` s odkazem na data; zápis do `docs/LOG.md`, aktualizace `docs/TASKS.md`

## Comments

**2026-12-14 (implementace):** `tools/experimental/detekce_live.py povodi --data F:/beton_snimani` → `vystupy/detekce_live/povodi/` (`povodi.md`, `povodi.json`, `povodi.png`); 13 poloh × 100 startů na úroveň, 135 200 fitů, semínko 0, 282 s na 60 procesech, reprodukovatelné (dva běhy, stejná čísla). Lokalizátor (`Lokalizator`, zatím jen `fit_od`) volá `otaceni_fit.fit_near` beze změny s `board=None`.

- Úspěch se hlásí proti (b) dosažitelné referenci (fit bez desky ze startu v referenci, stejný pár) a (a) referenci série. Závěr z (b). Nesrovnalost: při −60° je fit bez desky od reference série až 1,40° i z ideálního startu (2 z 10 párů mimo 1°), (a) tam má strop ~81 %; jinde se (a) od (b) liší o ≤ 1,5 bodu.
- Jeden start, ≥ 95 % (b): podél délky 50 mm, napříč 30 mm, svisle 30 mm, natočení 10° (náhodná i svislá osa); kombinace 30 mm při ≤ 5°, 10 mm při 10°.
- **Požadavek na detekci pro jeden start: 30 mm a 5°.** S k starty a výběrem podle počtu bodů do 5 mm (`bodu × do5mm_pct`): přesně 40 mm/15° k = 5 → 99,5 %; rovnoměrně do 80 mm/30° k = 10 → 100 %. Výběr podle samotného `do5mm_pct` se s rostoucím k zhoršuje (falešné polohy na menší množině bodů mají vysoký podíl).
- Návrh pro 02: ~9 startů (stočení −10/0/+10° × napříč −25/0/+25 mm), jeden směr délky (souměrnost), výběr podle počtu bodů do 5 mm. Kritérium ztráty z videa zachytí jen 68 % selhaných fitů → pro „blok tu není“ samo nestačí.
