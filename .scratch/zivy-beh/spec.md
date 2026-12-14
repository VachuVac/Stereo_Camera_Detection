Status: ready-for-agent

# Lokalizátor na živých kamerách (první živý běh)

Pojmy podle `CONTEXT.md` (detekce, sledování, fit, souměrná poloha, falešná poloha, okamžik, posun kamer). Rozhodnutí v `docs/PLAN.md` oddíl 8. Navazuje na spec `.scratch/detekce-live/spec.md` (lokalizátor ověřený na záznamu z 2026-12-11) a na softwarovou synchronizaci kamer (LOG.md 2026-12-14).

## Problem Statement

Lokalizátor umí blok najít a sledovat jen z 3D teček obou kamer, ale zatím jen na přehrávaném záznamu z 2026-12-11. Uživatel neví, jak se chová na živém obrazu: jestli blok najde a udrží, co udělá při zakrytí rukou nebo když blok zmizí, a jak pomalý je výpočet na notebooku. Kamery se od 2026-12-11 nejspíš pohnuly, takže stará kalibrace A–B neplatí. Kamery nejsou hardwarově synchronizované a jejich časový posun ujíždí (~0,1 ms/min). Pro krátký test to nevadí, pro hodiny provozu na lince ano.

## Solution

Nástroj pro živý běh na notebooku. Spustí obě kamery, nastaví posun kamer do pásma 0–2 ms, bere vždy poslední současný pár, spočítá 3D tečky a předá je beze změny stávajícímu lokalizátoru. V náhledu ukazuje IR obou kamer s obrysem modelu v nalezené poloze a stav. Každý zpracovaný okamžik uloží, takže se celý běh dá na serveru přehrát stejným lokalizátorem a vyhodnotit. Před během se udělá nová kalibrace deskou (p2). Pak proběhne čtyřdílný test: blok stojí, pomalé otáčení, ruka přes blok, blok pryč. Výsledky se porovnají s očekáváním a zapíšou do LOG.md.

## User Stories

1. Jako uživatel chci před živým během udělat novou kalibraci A–B deskou, protože se kamery od 2026-12-11 pohnuly a stará kalibrace neplatí.
2. Jako uživatel chci, aby živý běh vzal nejnovější kalibraci z p2 automaticky, abych ji nemusel zadávat ručně.
3. Jako uživatel chci, aby živý běh varoval a skončil, když kalibrace z p2 neexistuje nebo nevyšla v pořádku, abych nefitoval se špatnou kalibrací.
4. Jako uživatel chci, aby živý běh po spuštění sám nastavil posun kamer do 0–2 ms, aby snímky A a B byly současné a obě kamery viděly oba vzory projektoru.
5. Jako uživatel chci v náhledu vidět IR obraz obou kamer vedle sebe, abych viděl, co kamery vidí.
6. Jako uživatel chci v náhledu obrys modelu v poloze z lokalizátoru přes obě kamery, abych na vlastní oči viděl, jestli poloha sedí.
7. Jako uživatel chci u každého výsledku vidět druh (detekce / sledování / „blok tu není“), abych poznal, kdy se lokalizátor ztrácí.
8. Jako uživatel chci u každého výsledku vidět kvalitu (počet bodů, podíl do 5 mm, RMS), abych posoudil důvěryhodnost polohy.
9. Jako uživatel chci v náhledu vidět posun kamer a počet zpracovaných okamžiků za sekundu, abych věděl, jak rychlý výpočet je a jestli je posun v pořádku.
10. Jako uživatel chci, aby lokalizátor bral vždy poslední současný pár a starší zahodil, aby výsledek odpovídal současnosti i při pomalém výpočtu.
11. Jako uživatel přijímám pro první běh pomalý výpočet (řádově 0,3–1 okamžik za sekundu), protože výkon se teď neřeší.
12. Jako uživatel chci, aby se každý zpracovaný okamžik uložil (IR snímky, 3D tečky, časy, posun, poloha, druh, kvalita), abych měl dohledatelná data podle pravidel projektu.
13. Jako uživatel chci každou část testu jako samostatné měření s vlastním názvem, abych výsledky snadno přiřadil.
14. Jako uživatel chci, aby živý běh při vyjetí posunu z pásma 0–2 ms jen varoval a zapsal to, protože restart kamery uprostřed testu by dělal výpadek ~6 s.
15. Jako uživatel chci ukončit běh klávesou a mít jistotu, že uložená data zůstanou.
16. Jako uživatel chci uložený živý běh na serveru přehrát stejným lokalizátorem a dostat stejné polohy, abych ověřil, že se výsledek dá reprodukovat.
17. Jako uživatel chci u přehraného běhu porovnání s fitem z nezávislého startu, abych poznal falešnou polohu i bez ruční reference.
18. Jako uživatel chci u části „blok stojí“ znát rozptyl polohy (mm, °), abych viděl stabilitu živého výsledku (očekávání ~1 mm a 0,2°).
19. Jako uživatel chci u části „pomalé otáčení“ vědět, jestli sledování blok neztratilo, a kolikrát nastoupila nová detekce.
20. Jako uživatel chci u části „ruka přes blok“ vědět, kdy lokalizátor vrátil správnou polohu, kdy „blok tu není“ a kdy falešnou polohu, protože slabina zakrytého bloku se zatím ověřila jen na uměle odebraných bodech.
21. Jako uživatel chci u části „blok pryč“ vědět, za kolik okamžiků lokalizátor vrátí „blok tu není“ a jestli po vrácení bloku znovu proběhne detekce, aby se ověřila cesta „ztráta → nová detekce“, která se na videu nevyzkoušela.
22. Jako uživatel chci, aby mi agent před měřením připomněl scénář testu (čtyři části, co dělat rukama, co mám vidět), abych nic nevynechal.
23. Jako uživatel chci přesný postup pro notebook (co stáhnout, co spustit, co zkopírovat zpět), protože kamery jsou jen tam.
24. Jako uživatel chci, aby živý běh používal stejný lokalizátor, stejné parametry a přesný model `mesh_v2026` jako vyhodnocení na záznamu, aby se výsledky daly porovnat.
25. Jako uživatel chci, aby parametry běhu (kalibrace, pásmo posunu, expozice, gain, výkon laseru, parametry lokalizátoru) byly vypsané a uložené, abych věděl, co do výsledku vstupovalo.
26. Jako uživatel chci, aby běh fungoval i na Linuxu, kvůli možnému přechodu na Jetson.
27. Jako uživatel chci počítat s měřením i za pohybu pražce, proto musí být snímky A a B současné.
28. Jako uživatel chci, aby `emitter_always_on` zůstal vypnutý a aby se z uložených dat dalo poznat, kolik okamžiků vidělo jen jeden vzor.
29. Jako uživatel chci připomenout problém ujíždění posunu při provozu na několik hodin a možnosti řešení (`emitter_always_on`, nastavení posunu v mezeře mezi pražci, hardwarová synchronizace), až se k dlouhému provozu dostaneme.
30. Jako uživatel chci výsledky v LOG.md s odkazy na data a aktualizovaný TASKS.md, podle pravidel projektu.

## Implementation Decisions

- **Jediná nová hranice: zdroj okamžiků.** Okamžik = 3D tečky kamery A a B (každá ve svých souřadnicích, mm), IR snímky obou kamer, časy obou kamer a posun kamer. Zdroj má dvě podoby se stejným rozhraním: živé kamery (notebook) a přehrání uloženého živého běhu (server). Lokalizátor se nemění a dostává z okamžiku jen 3D tečky A a B.
- **Lokalizátor beze změny:** stávající hranice (vstup tečky A a B, výstup poloha nebo „blok tu není“, druh, kvalita; paměť jen poslední polohy), stejné pevné parametry detekce a sledování. Při vytvoření dostane model a kalibraci A–B, nově z výsledku p2 místo kalibrace ze série.
- **Kalibrace:** nová kalibrace deskou ChArUco stávajícím p2 před živým během. Živý běh bere nejnovější výsledek p2 a odmítne pokračovat, když chybí nebo neprošel kontrolou.
- **Posun kamer:** stávající sdílené nastavení posunu (restart kamery B, dokud |posun| není v pásmu, výchozí 0–2 ms) po spuštění. Během běhu se posun měří u každého okamžiku z časových značek; mimo pásmo jen varování a zápis, žádný restart. `emitter_always_on` = 0.
- **3D tečky:** stávající výpočet z IR páru (detekce teček, párování, triangulace), stejně jako při tvorbě mezipaměti pro záznam z 2026-12-11, aby živé a přehrané výsledky šly porovnat.
- **Pomalý výpočet:** kamery běží na 30 FPS, zpracuje se vždy poslední současný pár, ostatní se zahodí. Výkon se neoptimalizuje.
- **Ukládání:** každé spuštění = jedno měření `captures/<čas>_live_<název>/` podle DATA.md (IR snímky, `meta.json` s nastavením, kalibrací a posunem, 3D tečky a výsledek lokalizátoru u každého okamžiku). Surová data se nepřepisují.
- **Náhled:** IR A | IR B, obrys modelu v poloze z lokalizátoru, druh, kvalita, posun, okamžiky za sekundu; klávesa pro konec.
- **Vyhodnocení na serveru:** přehrání uloženého běhu stejným lokalizátorem (shoda poloh s uloženými), porovnání s fitem z nezávislého startu (falešná poloha), rozptyl polohy ve stání, počty detekcí a „blok tu není“, časy, a `vzory` (kolik okamžiků vidělo jen jeden vzor). Obrázky vybraných okamžiků prohlédnout.
- **Test u sestavy (připomenout uživateli před měřením):** po kalibraci se kamerami nehýbe; čtyři části po ~1 minutě, každá samostatné měření:
  1. blok stojí – očekávání: poloha stabilní na ~1 mm a 0,2°, jen sledování;
  2. pomalé otáčení stoličky (jako video z 2026-12-11) – očekávání: sledování blok neztratí;
  3. ruka přes blok, postupně boky, pak horní plocha – očekávání: správná poloha nebo „blok tu není“; falešná poloha je nález;
  4. blok pryč ze stoličky a zpět – očekávání: „blok tu není“ do několika okamžiků, po vrácení nová detekce a správná poloha.
- **Kód:** nový samostatný nástroj (docstring, argparse, klávesy, výpisy česky bez diakritiky); kamerová část sdílí stávající společné funkce (otevření dvojice kamer, nastavení posunu, ukládání), ne kopie. Nástroj pro živý běh musí běžet i na Linuxu.

## Testing Decisions

- Dobrý test ověřuje jen vnější chování přes hranici zdroje okamžiků a lokalizátoru: co lokalizátor vrátí pro okamžiky z daného zdroje, ne jak to spočítal.
- **Přehrání uloženého běhu** je hlavní test na serveru: stejné polohy jako v živém běhu, porovnání s fitem z nezávislého startu, počty a druhy výsledků.
- **Zdroj z přehrání** se nejdřív ověří na existujícím záznamu z 2026-12-11: přes nový zdroj musí dát stejné výsledky jako dosavadní vyhodnocení videa (1030/1030 proti fitu bez desky, 0 falešných poloh).
- **Živé kamery** jen u sestavy čtyřdílným testem výše; bez kamer na serveru jde ověřit jen napodobenou kamerou (časy, posun), jako u nastavení posunu.
- Prior art: vyhodnocení lokalizátoru na záznamu (režimy série, video, „blok tu není“), `sync_kamer.py vzory`, ověření nastavení posunu v `capture_2cam.py`.

## Out of Scope

- Výkon a zrychlení (nižší fps, GPU, Jetson).
- Řešení slabiny zakrytého bloku (kontrola určenosti polohy); teď se jen změří na živých datech, řešení podle výsledku.
- Automatické nastavování posunu během běhu a provoz na několik hodin (drift ~0,1 ms/min); jen připomínka: možnosti `emitter_always_on`, nastavení posunu v mezeře mezi pražci, hardwarová synchronizace.
- Hardwarová synchronizace kamer (zůstává připomínkou).
- Dlouhé měření driftu.
- Konečná poloha kamer na lince a virtuální okno, ve kterém se pražec hledá (později).
- Scéna výrobního pásu, pražec W49, detekce z jediné kamery, hustá hloubka.
- Přesnost polohy (podélná chyba ±2,7 mm, měřítko hloubky).

## Further Notes

- Grilling 2026-12-14: hlavní cíl živé kamery (před přesností a zakrytým blokem); zakrytý blok řešit podle živých dat; pomalý výpočet přijat; nová kalibrace, protože se kamery skoro jistě pohnuly; náhled a ukládání podle User Stories; scénář testu připomenout před měřením; posun při běhu jen varovat; počítat i s měřením za pohybu; dlouhé měření driftu teď ne.
- Snímací skripty už nastavení posunu mají a ověřené (30/30 párů oba vzory, LOG.md 2026-12-14).
- Notebook potřebuje složku `test_object/` (model) a nejnovější kód z gitu; data a výsledky se kopírují zpět na server do `captures/`.
