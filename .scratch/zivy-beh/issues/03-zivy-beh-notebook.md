# 03: Živý běh na notebooku

**What to build:** Nástroj pro živý běh podle spec `.scratch/zivy-beh/spec.md`: spustí obě kamery, nastaví posun kamer do 0–2 ms (stávající sdílené nastavení), bere vždy poslední současný pár, spočítá 3D tečky (úkol 01) a předá je lokalizátoru vytvořenému s nejnovější kalibrací z p2. Náhled ukazuje IR obou kamer, obrys modelu v nalezené poloze, druh a kvalitu výsledku, posun kamer a okamžiky za sekundu. Každý zpracovaný okamžik uloží ve tvaru z úkolu 02, takže jde na serveru přehrát.

**Blocked by:** 01 (3D tečky z páru v paměti), 02 (Zdroj okamžiků z přehrání a vyhodnocení běhu)

**Status:** resolved

- [ ] Kalibrace A–B z nejnovějšího výsledku p2; když chybí nebo neprošla kontrolou, nástroj odmítne pokračovat se srozumitelnou zprávou
- [ ] Posun kamer nastaven po spuštění; během běhu měřen u každého okamžiku, mimo pásmo jen varování a zápis; `emitter_always_on` = 0
- [ ] Zpracuje se vždy poslední současný pár, starší se zahodí; pomalý výpočet nevadí
- [ ] Náhled podle spec, klávesa pro konec; uložená data zůstanou i při přerušení
- [ ] Každé spuštění = `captures/<čas>_live_<název>/`, parametry běhu vypsané a uložené
- [ ] Samostatný nástroj (docstring, argparse, klávesy, výpisy česky bez diakritiky), sdílí společné funkce kamer, běží i na Linuxu
- [ ] Ověřeno na serveru s napodobenou kamerou (časy, posun, ukládání) a u sestavy krátkým zkušebním během, který se na serveru přehraje (úkol 02) se stejnými polohami
- [ ] Přesný postup pro notebook (git pull, model v `test_object/`, příkaz, co zkopírovat zpět)

## Comments

2026-12-14: hotovo na vetvi zivy-beh, po code review opraveno.
