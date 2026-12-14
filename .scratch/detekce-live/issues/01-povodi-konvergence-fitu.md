# 01: Povodí konvergence fitu

**What to build:** Uživatel zjistí, jak daleko smí start ležet od skutečné polohy, aby fit ještě skončil správně. V každé ze 13 poloh série z 2026-12-11 (model `mesh_v2026`, body obou kamer, bez desky ChArUco) se fit spustí z náhodně posunutých a natočených startů (posun 0–80 mm, natočení 0–30°) a výsledek se porovná s referencí (dosavadní fit AB ze série), modulo souměrná poloha. Výsledkem je tabulka úspěšnosti podle velikosti posunu a natočení a z ní požadavek na přesnost detekce a počet startů.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] Fit převzatý ze stávajícího nástroje pro otáčení bloku beze změny (dosavadní výsledky se nemění), výběr bodů bez desky
- [ ] Pro každou polohu série a každou úroveň poruchy dost náhodných startů (pevné semínko, reprodukovatelné)
- [ ] Tabulka: podíl fitů do 5 mm a 1° od reference podle posunu a natočení, zvlášť pro posun podél délky, napříč a svisle
- [ ] Závěr: největší porucha, při které je úspěšnost ≥ 95 %, a z toho požadavek na detekci (mm, st) a navržený počet startů
- [ ] Výstup do `vystupy/` s odkazem na data; zápis do `docs/LOG.md`, aktualizace `docs/TASKS.md`
