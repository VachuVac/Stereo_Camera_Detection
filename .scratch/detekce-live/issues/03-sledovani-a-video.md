# 03: Sledování a přehrání videa

**What to build:** Simulace živého obrazu: video z 2026-12-11 (~1030 snímků, snímek A spárovaný se snímkem B nejbližším časem) se přehraje snímek po snímku do lokalizátoru, který nevidí budoucí snímky. Na začátku detekce, pak sledování od poslední polohy (ze dvou souměrných poloh ta bližší k předchozímu snímku), při ztrátě znovu detekce. Uživatel dostane spolehlivost proti dosavadnímu fitu videa, počet falešných poloh a nových detekcí, časy a obrázky.

**Blocked by:** 02 (Detekce na 13 polohách série)

**Status:** ready-for-agent

- [ ] Přehrání v pořadí snímků, lokalizátor má v paměti jen poslední polohu
- [ ] Podíl snímků do 5 mm a 1° od reference (modulo 180°); cíl ≥ 99 %
- [ ] Počet a seznam falešných poloh (cíl 0), počet a místa nových detekcí
- [ ] Čas na snímek zvlášť pro detekci a pro sledování (jen informativně)
- [ ] Obrázky začátku, středu, konce a nejhorších snímků, prohlédnuté
- [ ] Zápis do `docs/LOG.md` s odkazem na data, aktualizace `docs/TASKS.md`
