# 02: Zdroj okamžiků z přehrání a vyhodnocení běhu

**What to build:** Zdroj okamžiků (jediná nová hranice ze spec `.scratch/zivy-beh/spec.md`) v podobě přehrání uloženého běhu: okamžik po okamžiku dodá 3D tečky A a B, IR snímky, časy a posun kamer a předá tečky lokalizátoru beze změny. Určí tvar, ve kterém živý běh (úkol 03) ukládá okamžiky, a umí přehrát i záznam z 2026-12-11 (s jeho mezipamětí teček). K tomu vyhodnocení přehraného běhu pro uživatele.

**Blocked by:** None (can start immediately)

**Status:** resolved

- [ ] Popsaný tvar uloženého živého běhu podle DATA.md (IR snímky, meta.json s nastavením, kalibrací a posunem; u každého okamžiku tečky A a B, časy, posun, výsledek lokalizátoru)
- [ ] Přehrání videa z 2026-12-11 přes nový zdroj dá stejný výsledek jako dosavadní vyhodnocení: 1030 / 1030 do 5 mm a 1° od fitu bez desky, 0 falešných poloh
- [ ] Vyhodnocení přehraného běhu: shoda poloh s uloženými (u živého běhu), fit z nezávislého startu pro odhalení falešné polohy, rozptyl polohy ve stání (mm, °), počty detekcí, sledování a „blok tu není“, časy, posun kamer v čase
- [ ] Obrázky vybraných okamžiků (začátek, střed, konec, nejhorší) s obrysem modelu přes IR obou kamer, prohlédnuté
- [ ] Lokalizátor, jeho parametry a model `mesh_v2026` beze změny
- [ ] Výstupy do `vystupy/<čas>_<test>/`, zápis do LOG.md s odkazy na data

## Comments

2026-12-14: hotovo na vetvi zivy-beh, po code review opraveno.
