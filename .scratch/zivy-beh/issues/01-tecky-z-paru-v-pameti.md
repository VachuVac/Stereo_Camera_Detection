# 01: 3D tečky z páru v paměti (předpříprava)

**What to build:** Výpočet 3D teček dnes čte IR snímky jen ze souborů. Vznikne jedna sdílená funkce „IR pár jedné kamery (obrázky v paměti) + geometrie kamery → 3D tečky v mm v souřadnicích kamery“. Použije ji živý běh (úkol 03) i stávající nástroje, které počítají tečky ze souborů (ty ji jen zavolají, výpočet se nekopíruje). Spec: `.scratch/zivy-beh/spec.md`, oddíl Implementation Decisions („3D tečky“).

**Blocked by:** None (can start immediately)

**Status:** resolved

- [ ] Jedna sdílená funkce pro výpočet teček z páru v paměti; souborová cesta ji volá, žádná kopie výpočtu
- [ ] Na vzorku snímků série a videa z 2026-12-11 dává stejné tečky jako uložená mezipaměť (počet i souřadnice v rámci zaokrouhlení float32)
- [ ] Stávající nástroje, které tečky počítají, dál fungují (spuštění na jednom páru)
- [ ] Bez nové závislosti; běží i na Linuxu

## Comments

2026-12-14: hotovo na vetvi zivy-beh, po code review opraveno.
