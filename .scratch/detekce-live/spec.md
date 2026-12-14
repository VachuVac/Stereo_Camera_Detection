Status: ready-for-agent

# Detekce a fit bloku v živém obrazu (baseline z IR teček)

Pojmy podle `CONTEXT.md` (detekce, sledování, fit, souměrná poloha, falešná poloha). Rozhodnutí v `docs/PLAN.md` oddíl 8, záznamy z 2026-12-14.

## Problem Statement

Fit přesného modelu `mesh_v2026` na 3D tečky z kamer A a B je přesný (proti ruční anotaci ~3 mm), ale potřebuje start. Dnes ho dávají jen předpoklady o konkrétní scéně: deska ChArUco za blokem, rovina podlahy, natvrdo zadaný ořez prostoru, nebo mřížka startů kolem polohy známé ze série. V ostrém nasazení (pražec na výrobním pásu) žádná deska ani známá poloha nebude a obraz poběží živě. Uživatel potřebuje vědět, jestli umíme blok v živém obrazu sami najít a udržet jen z dat z kamer, a jak spolehlivě, dřív než se začne řešit výkon.

## Solution

Lokalizátor, který pro každý okamžik dostane jen 3D tečky z obou kamer a vrátí polohu bloku, nebo „blok tu není“. Na prvním snímku a po ztrátě dělá detekci bez jakékoli předchozí znalosti, jinak sledování od poslední polohy; vždy zakončené fitem. Živý obraz se zatím simuluje přehráním záznamu z 2026-12-11 snímek po snímku. Výsledky se porovnají s dosavadním fitem a uživatel uvidí, na kolika snímcích je poloha správná, jestli se objevila falešná poloha, a jak dlouho trvá snímek. Stejný lokalizátor se později pustí na živých kamerách na notebooku.

## User Stories

1. Jako uživatel chci, aby lokalizátor našel blok bez desky ChArUco, abych věděl, že metoda nezávisí na pomůckách, které v nasazení nebudou.
2. Jako uživatel chci, aby detekce nepoužívala polohu ze série ani žádnou zadanou polohu, abych měl jistotu, že výsledek je jen z dat z kamer.
3. Jako uživatel chci, aby lokalizátor neviděl budoucí snímky, aby simulace na záznamu odpovídala živému obrazu.
4. Jako uživatel chci, aby lokalizátor po prvním nalezení sledoval blok od předchozí polohy, aby byl výsledek stabilní a rychlejší.
5. Jako uživatel chci, aby se při selhání sledování automaticky spustila znovu detekce, aby se lokalizátor sám zotavil.
6. Jako uživatel chci, aby lokalizátor vrátil „blok tu není“, když blok nenajde, protože falešná poloha je pro robota nebezpečnější než žádná.
7. Jako uživatel chci u každého výsledku vidět, jestli vznikl detekcí, nebo sledováním, abych poznal, jak často se lokalizátor ztrácí.
8. Jako uživatel chci u každého výsledku kvalitu (počet bodů, podíl do 5 mm, RMS), abych mohl posoudit důvěryhodnost polohy.
9. Jako uživatel chci, aby ze dvou souměrných poloh vracelo sledování tu bližší k předchozímu snímku, aby poloha mezi snímky nepřeskakovala o 180°.
10. Jako uživatel chci, aby detekce ze dvou souměrných poloh vracela tu, kde osa +y modelu míří víc doprava v obraze kamery A, aby byl výstup jednoznačný.
11. Jako uživatel chci přehrát celé video z 2026-12-11 (~1030 snímků) a dostat podíl snímků do 5 mm a 1° od dosavadního fitu (modulo 180°), abych viděl spolehlivost.
12. Jako uživatel chci spustit detekci samostatně na každé ze 13 poloh série, abych viděl spolehlivost detekce bez pomoci sledování.
13. Jako uživatel chci seznam snímků, kde výsledek leží mimo toleranci, abych je mohl prohlédnout.
14. Jako uživatel chci, aby každá falešná poloha byla v souhrnu vypsaná zvlášť, protože cíl je žádná.
15. Jako uživatel chci ověřit „blok tu není“ na snímcích z 2026-12-11 bez bloku (pokud existují), abych věděl, že lokalizátor nevymýšlí polohu.
16. Jako uživatel chci znát čas na snímek (detekce zvlášť, sledování zvlášť), abych měl představu o výkonu, i když ho teď neřešíme.
17. Jako uživatel chci vědět, jak daleko smí start ležet od skutečné polohy, aby fit ještě skončil správně, abych věděl, jak přesná musí detekce být.
18. Jako uživatel chci obrázky vybraných snímků s obrysem modelu z lokalizátoru přes IR obraz obou kamer, abych výsledek viděl na vlastní oči.
19. Jako uživatel chci, aby výsledky šly do `vystupy/` nebo `results/` u dat a souhrn do `docs/LOG.md` s odkazem na data, podle pravidel projektu.
20. Jako uživatel chci, aby lokalizátor používal jen přesný model `mesh_v2026` beze změny rozměrů.
21. Jako uživatel chci, aby se lokalizátor dal později napojit na živé kamery jen výměnou zdroje teček, beze změny jeho logiky.
22. Jako uživatel chci, aby surová data zůstala nedotčená a 3D tečky se braly z existující mezipaměti, pokud je k dispozici.
23. Jako uživatel chci, aby se výsledek dal reprodukovat stejným příkazem, abych mohl ověřit, že se do něj nezasahuje ručně.
24. Jako uživatel chci, aby parametry lokalizátoru byly pevné pro všechny snímky a vypsané ve výstupu, abych viděl, co do výsledku vstupuje.

## Implementation Decisions

- **Jediná hranice (seam): lokalizátor.** Vytvoří se s modelem a kalibrací A–B. Jedno volání = jeden okamžik: vstup 3D tečky kamery A a kamery B (každá ve svých souřadnicích), výstup poloha (natočení, posun v souřadnicích A) nebo „blok tu není“, druh (detekce / sledování) a kvalita. Mezi voláními si pamatuje jen poslední polohu. Žádný jiný vstup (deska, poloha ze série, čísla snímků, budoucí snímky).
- **Detekce (baseline, jen tečky):** rovina podlahy z bodů (RANSAC) a její odstranění; rozdělení zbylých bodů na skupiny; výběr skupiny velikostí odpovídající bloku (~152 × 744 × 103 mm, s rezervou na částečný pohled); hlavní osa skupiny v rovině podlahy dá směr délky, svislá osa z podlahy; několik startů (oba směry délky, posuny napříč a dolů kvůli pohledu jen na část stěn); fit z každého startu; vybrat nejlepší podle robustní chyby a podílu bodů do 5 mm; pod prahem kvality → „blok tu není“.
- **Sledování:** start = poslední poloha, fit; když kvalita klesne pod práh (vzor: dnešní kritérium ztráty ve videu, < 100 bodů nebo < 70 % do 5 mm), znovu detekce.
- **Fit:** stávající point-to-plane ICP s váhami podle vzdálenosti, filtrem ploch natočených ke kameře, postupným zužováním mezí a pojistkou proti ujetí podél délky. Převzít, ne přepisovat; výběr bodů u desky (vynechání bodů před deskou) se v lokalizátoru nepoužívá.
- **Souměrnost:** po fitu normalizace na jednu ze dvou souměrných poloh podle pravidel výše.
- **Zdroj teček:** pro simulaci 3D tečky z mezipaměti záznamu z 2026-12-11, snímek A spárovaný se snímkem B nejbližším časem (jako dosud). Výpočet teček z IR páru zůstává stávající (detekce, párování, triangulace).
- **Data:** jen záznamy z 2026-12-11 (série otáčení a video otáčení) a model `mesh_v2026` srovnaný do os.
- **Reference pro vyhodnocení:** dosavadní fit (série: poloha AB z výsledků série; video: polohy z výsledků videa). Úspěch: do 5 mm (střed) a 1° od reference modulo 180°; cíl ≥ 99 % snímků, žádná falešná poloha.
- **Experiment povodí konvergence (před baseline):** ze 13 poloh série start náhodně posunutý 0–80 mm a natočený 0–30°, fit, podíl úspěchů podle velikosti poruchy. Výsledek určí požadavek na přesnost detekce a počet startů.
- **Nový samostatný nástroj** v experimentálních nástrojích (docstring, argparse, výpisy česky bez diakritiky), s režimy: povodí konvergence, série (jen detekce), video (detekce + sledování), obrázky. Sdílenou logiku fitu převzít importem, ne kopírováním.

## Testing Decisions

- Dobrý test ověřuje jen vnější chování lokalizátoru: co vrátí pro daný vstup, ne jak to spočítal. Všechny testy jdou přes jedinou hranici (lokalizátor).
- **Přehrání videa** z 2026-12-11 v pořadí snímků: podíl snímků do 5 mm a 1° od reference, počet falešných poloh, počet detekcí, čas na snímek.
- **Série:** každá ze 13 poloh samostatně novým lokalizátorem (bez paměti), tedy jen detekce.
- **Bez bloku:** snímky z 2026-12-11 bez bloku (ověřit, jestli existují), případně uměle odebrané body bloku → musí vrátit „blok tu není“.
- **Vizuální kontrola** obrázků vybraných snímků (začátek, střed, konec videa, nejhorší snímky).
- Jednotkové testy v projektu nejsou; prior art je ověřování na nahraných datech: kontroly fitu od nuly ve videu a porovnání série s deskou a video se sérií v nástroji pro otáčení bloku.

## Out of Scope

- Hustá hloubka (stereo pro každý pixel nebo hloubka z kamery); připomínka v TASKS.md.
- Detekce a fit z jediné kamery; připomínka v TASKS.md, agent má připomenout po spolehlivé detekci z obou kamer.
- Výkon, nižší fps, Jetson.
- Neuronové sítě a 2D detekce v obraze (rešerše `docs/RESERSE_DETEKCE.md`).
- Scéna výrobního pásu a pražec W49.
- Běh na živých kamerách na notebooku (až na pokyn uživatele).
- Rozlišení čel bloku (souměrnost o 180° se přijímá).
- Data z dřívějších dnů než 2026-12-11.

## Further Notes

- Ruční anotace existuje jen na 2 snímcích (0° a −62°), proto je referencí dosavadní fit; fit sám je od anotace ~3 mm.
- Ve videu z 2026-12-11 je blok vidět stále, scénář „blok tu není“ se na videu neověří.
- Stolička se mezi sérií a videem posunula o ~60 mm, detekce proto nesmí počítat s polohou ze série.
- Výsledek zapsat do `docs/LOG.md` s odkazy na data, aktualizovat `docs/TASKS.md`.
