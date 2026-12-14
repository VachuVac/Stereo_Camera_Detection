# 02: Detekce na 13 polohách série

**What to build:** Lokalizátor (jediná testovací hranice: vstup 3D tečky kamery A a B jednoho okamžiku, výstup poloha nebo „blok tu není“, druh výsledku a kvalita) najde blok v každé ze 13 poloh série z 2026-12-11 samostatně, bez paměti, bez desky ChArUco a bez polohy ze série. Detekce: podlaha → shluk velikosti bloku → hlavní osa → starty podle výsledku úkolu 01 → fit → výběr nejlepšího. Ze dvou souměrných poloh vrací tu, kde osa +y modelu míří víc doprava v obraze kamery A. Pod prahem kvality vrací „blok tu není“. Uživatel dostane tabulku proti referenci a obrázky.

**Blocked by:** 01 (Povodí konvergence fitu)

**Status:** done

- [x] Lokalizátor dostává jen 3D tečky A a B (kalibrace A–B a model při vytvoření); žádná deska, poloha ze série ani čísla snímků
- [x] Parametry pevné pro všechny snímky a vypsané ve výstupu; stejný příkaz dá stejný výsledek
- [x] Tabulka pro 13 poloh: rozdíl od reference (mm, st, modulo 180°), kvalita (bodů, do 5 mm, RMS), čas detekce
- [x] Každá falešná poloha (mimo 5 mm / 1°, ale vrácená jako nalezená) vypsaná zvlášť
- [x] Obrázky s obrysem modelu z lokalizátoru přes IR obraz obou kamer pro všech 13 poloh, prohlédnuté
- [x] Zápis do `docs/LOG.md` s odkazem na data, aktualizace `docs/TASKS.md`

## Comments

**2026-12-14 (implementace):** `tools/experimental/detekce_live.py serie --data F:/beton_snimani` → `vystupy/detekce_live/serie/` (`serie.md`, `serie.json`, `obrazky/`). Všech 13 poloh × páry AB 1–10 (130 vstupů), každý novým lokalizátorem (`Lokalizator.lokalizuj` → `detekce`), 60 procesů, 25 s; dva běhy dají stejné polohy.

- **Úspěch (b) 130/130, falešné polohy 0, nenalezeno 0**; proti (a) 129/130 (−60° pár 10: 1,03°, známá nesrovnalost reference). Max od (b) 2,18 mm / 0,89°. Čas detekce 2,1–7,2 s (medián 4,2 s, 1 jádro).
- Detekce: podlaha RANSAC → vrstvy rovnoběžné s podlahou → shluky o rozměru horní plochy → hlavní osa → až 4 kandidáti × 9 startů → fit → od fitu s nejvíc body do 5 mm první, který projde prahem (≥ 150 bodů do 5 mm, ≥ 70 %) a kontrolou rozporu (≤ 65 bodů). Parametry `DET` v nástroji, vypsané v `serie.md`.
- **Nesrovnalost:** bez kontroly rozporu vyhrávala falešná poloha na desce kulatého stolu (vlevo dole v obraze A, výška 720 mm): model „zapuštěný“ do desky má víc bodů do 5 mm (450–560) i lepší podíl (~91 %) než skutečný blok. Pomohlo počítat body, které bloku odporují: ve výšce horní plochy 10–60 mm vedle obrysu (okolí), tečky před modelem a za ním o víc než 15 mm (z-buffer modelu v obou kamerách). Správné fity ≤ 43, stůl ≥ 89 (3 708 fitů) → práh 65. Práh je nastavený na těchto datech.
- Pro úkol 03 (video): `lokalizuj` zatím vždy dělá detekci; sledování doplnit tam (paměť `posledni` už se plní). Ve videu drží uživatel blok rukama → body před modelem (`pred_modelem`) porostou, kontrola rozporu může detekci zamítat; pro sledování ji asi nepoužívat, nebo jen okolí a „za modelem“. Stolička se mezi sérií a videem posunula, detekce na ni nespoléhá. Detekce 2–7 s je na video pomalá, sledování musí být hlavní cesta.
- Pro úkol 04: kontrola rozporu je hlavní zábrana proti falešné poloze. Kulatý stůl je v záběru vždy, je to přirozený test. Kritérium ztráty z videa samo nestačí (úkol 01).
