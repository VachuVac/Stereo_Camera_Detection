# 04: „Blok tu není“

**What to build:** Uživatel ověří, že lokalizátor nevymýšlí polohu, když blok ve scéně není. Najdou se snímky z 2026-12-11 bez bloku (např. měření viditelnosti nebo světla); pokud žádné nejsou, body bloku se ze snímků série uměle odeberou. Lokalizátor tam musí vrátit „blok tu není“.

**Blocked by:** 02 (Detekce na 13 polohách série)

**Status:** done

- [x] Zjištěno a zapsáno, jestli data z 2026-12-11 obsahují snímky bez bloku (které složky, které snímky)
- [x] Lokalizátor na nich (nebo na snímcích s uměle odebraným blokem) vrací „blok tu není“, žádná falešná poloha
- [x] Při částečně odebraném bloku zaznamenáno, kdy začne vracet polohu a jestli je správná
- [x] Zápis do `docs/LOG.md` s odkazem na data, aktualizace `docs/TASKS.md`

## Comments

**2026-12-14 (implementace):** `tools/experimental/detekce_live.py bez_bloku --data F:/beton_snimani` → `vystupy/detekce_live/bez_bloku/` (`bez_bloku.md`, `bez_bloku.json`, `obrazky/`); 182 vstupů (130 párů série + každý 20. snímek videa = 52) × 16 variant = 2 912 detekcí, 60 procesů, 295 s.

- Snímky bez bloku se stejnou polohou kamer z 2026-12-11 nejsou (prověřeny `135940/142125/150000_viditelnost`, `141029/141044_overeni_prepinani`, `152616_svetlo_bez_emitoru`, `160240/160316/160334_otaceni_0`, `165232_video_zkouska`; seznam v LOG.md). Body bloku proto uměle odebrané: do D mm od povrchu modelu v poloze (b) a uvnitř obalu.
- **Úplné odebrání (D = 10 i 20 mm): 0 falešných poloh z 364**, vždy „blok tu není“. Kulatý stůl prošel prahem kvality na 35/130 párech série a 8–10/52 snímcích videa (až 564 bodů do 5 mm), zamítla ho kontrola rozporu; nejmenší rozpor 84 při prahu 65 (rezerva menší než v úkolu 02, kde bylo 89). Ruce a tělo uživatele ve videu falešnou polohu nedaly.
- Částečné, náhodně ponecháno: ≤ 20 % (≤ ~110 bodů bloku) vždy „blok tu není“; poloha se vrací od 30–40 % (~130–220 bodů), od 75 % vždy; mimo toleranci jen málo a blízko (≤ 4,7 mm / 1,8°).
- Částečné po stěnách / délce: jen horní plocha → téměř vždy nalezeno, ale 118 ze 179 mimo toleranci (medián 6,7 mm, max 15 mm); bez horní / jen boky max ~20 mm / 4,5°; ponechaná část délky 50–75 % → 16 hrubých chyb až 75 mm podél délky. Lokalizátor nekontroluje, zda body polohu určují.
- Výhrada: umělé odebrání nechá prázdno; skutečné zakrytí přidá body před modelem a chybějící blok odhalí podlahu za modelem, takže kontrola rozporu by část těchto poloh zamítla. Návrh: kontrola určenosti polohy (podmíněnost ICP, pokrytí konců) a test se skutečně zakrytým blokem.
- Detekce beze změny chování (do kvality přibyl `rozpor_min_vyrazeny`); `serie` znovu: 130/130, 0 falešných.
