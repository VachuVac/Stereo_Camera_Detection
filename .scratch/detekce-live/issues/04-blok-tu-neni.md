# 04: „Blok tu není“

**What to build:** Uživatel ověří, že lokalizátor nevymýšlí polohu, když blok ve scéně není. Najdou se snímky z 2026-12-11 bez bloku (např. měření viditelnosti nebo světla); pokud žádné nejsou, body bloku se ze snímků série uměle odeberou. Lokalizátor tam musí vrátit „blok tu není“.

**Blocked by:** 02 (Detekce na 13 polohách série)

**Status:** ready-for-agent

- [ ] Zjištěno a zapsáno, jestli data z 2026-12-11 obsahují snímky bez bloku (které složky, které snímky)
- [ ] Lokalizátor na nich (nebo na snímcích s uměle odebraným blokem) vrací „blok tu není“, žádná falešná poloha
- [ ] Při částečně odebraném bloku zaznamenáno, kdy začne vracet polohu a jestli je správná
- [ ] Zápis do `docs/LOG.md` s odkazem na data, aktualizace `docs/TASKS.md`
