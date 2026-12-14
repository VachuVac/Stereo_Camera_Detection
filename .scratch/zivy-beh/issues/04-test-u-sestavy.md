# 04: Kalibrace a čtyřdílný test u sestavy, vyhodnocení

**What to build:** První živý test lokalizátoru podle spec `.scratch/zivy-beh/spec.md` (oddíl „Test u sestavy“). Agent před měřením připomene scénář a dá přesný postup. Uživatel udělá novou kalibraci p2 (kamery se pohnuly) a pak čtyři části po ~1 minutě, každou jako samostatné měření: blok stojí, pomalé otáčení stoličky, ruka přes blok (postupně boky, pak horní plocha), blok pryč a zpět. Agent každou část vyhodnotí přehráním (úkol 02) a `sync_kamer.py vzory` a porovná s očekáváním.

**Blocked by:** 03 (Živý běh na notebooku)

**Status:** ready-for-human

- [ ] Před měřením připomenut scénář a očekávání každé části; přesný postup pro notebook
- [ ] Nová kalibrace p2 v pořádku (verdikt p2), pak se kamerami nehýbe
- [ ] Blok stojí: rozptyl polohy (očekávání ~1 mm a 0,2°), jen sledování
- [ ] Pomalé otáčení: sledování blok neztratí; počet nových detekcí
- [ ] Ruka přes blok: kdy správná poloha, kdy „blok tu není“, kdy falešná poloha (nález pro slabinu zakrytého bloku)
- [ ] Blok pryč a zpět: za kolik okamžiků „blok tu není“, po vrácení nová detekce a správná poloha (cesta „ztráta → nová detekce“)
- [ ] `python tools/sync_kamer.py vzory captures/<cas>_live_<název>` (čte živý běh zdrojem okamžiků z přehrání): kolik okamžiků vidělo jen jeden vzor, počty teček v levém IR; posun kamer během běhu
- [ ] Zápis do LOG.md s odkazy na data, aktualizace TASKS.md, při změně závěru SHRNUTI.md

## Comments

2026-12-14: kalibrace a čtyři části změřené, vyhodnocení v LOG.md 2026-12-14. Otevřené: část 4 bez vrácení bloku, část 3 jiný scénář (objetí), nastavení posunu v části 4 nevyšlo.
