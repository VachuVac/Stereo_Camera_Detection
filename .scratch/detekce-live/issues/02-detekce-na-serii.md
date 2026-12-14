# 02: Detekce na 13 polohách série

**What to build:** Lokalizátor (jediná testovací hranice: vstup 3D tečky kamery A a B jednoho okamžiku, výstup poloha nebo „blok tu není“, druh výsledku a kvalita) najde blok v každé ze 13 poloh série z 2026-12-11 samostatně, bez paměti, bez desky ChArUco a bez polohy ze série. Detekce: podlaha → shluk velikosti bloku → hlavní osa → starty podle výsledku úkolu 01 → fit → výběr nejlepšího. Ze dvou souměrných poloh vrací tu, kde osa +y modelu míří víc doprava v obraze kamery A. Pod prahem kvality vrací „blok tu není“. Uživatel dostane tabulku proti referenci a obrázky.

**Blocked by:** 01 (Povodí konvergence fitu)

**Status:** ready-for-agent

- [ ] Lokalizátor dostává jen 3D tečky A a B (kalibrace A–B a model při vytvoření); žádná deska, poloha ze série ani čísla snímků
- [ ] Parametry pevné pro všechny snímky a vypsané ve výstupu; stejný příkaz dá stejný výsledek
- [ ] Tabulka pro 13 poloh: rozdíl od reference (mm, st, modulo 180°), kvalita (bodů, do 5 mm, RMS), čas detekce
- [ ] Každá falešná poloha (mimo 5 mm / 1°, ale vrácená jako nalezená) vypsaná zvlášť
- [ ] Obrázky s obrysem modelu z lokalizátoru přes IR obraz obou kamer pro všech 13 poloh, prohlédnuté
- [ ] Zápis do `docs/LOG.md` s odkazem na data, aktualizace `docs/TASKS.md`
