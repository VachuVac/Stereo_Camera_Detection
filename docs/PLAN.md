# Plán experimentu: určení polohy pražce fitem 3D modelu na IR stereo data

Verze 2 (2026-11-11). Živý dokument: změny zapisovat sem, průběh a výsledky do [LOG.md](LOG.md), aktuální úkoly v [TASKS.md](TASKS.md).

## 1. Účel

Na lince pro vystrojování pražců PKK13 W49 mají čtyři roboti (dva na každé straně) korigovat polohu montážních otvorů (hmoždinek). Otvory se nehledají přímo. Jejich poloha se počítá z polohy pražce určené fitem známého 3D modelu na data z IR stereo kamer s projekcí náhodného vzoru.

Experiment s dvěma D457 a testovacím objektem ověřuje **metodu**, ne hardware linky. Musí být nastavený tak, aby se jeho závěry daly přenést na průmyslové kamery a na lince je stačilo jen doověřit.

**Cíl:** ověřit, že z IR stereo snímků s projekcí náhodného vzoru lze fitem známého 3D modelu **rychle a spolehlivě** určit polohu objektu v 6 DOF a z ní vypočítat polohu referenčních prvků, které se pro fit nepoužijí. Zjistit, jak chyba vypočtených poloh závisí na:
- velikosti pixelu na objektu,
- úhlu triangulace,
- projekci vzoru,
- počtu snímků, tedy na rychlosti,
- uspořádání kamer,
- zakrytí a sousedních objektech.

**Hlavní výstup:** ověřený model chyb (šum hloubky → chyba polohy prvků). Z něj se simulací s modelem W49 v geometrii linky predikuje přesnost a rychlost konkrétní sestavy průmyslových kamer.

## 2. Požadavky a rozpočet chyb

**Tolerance robota na hmoždince: ±5 mm v poloze a ±3° v úhlu, čím menší chyba, tím lépe.**

| Zdroj chyby | Odhad |
|---|---|
| Výroba pražce (hmoždinka vůči tvaru) | ±0,5 mm |
| Absolutní přesnost robota | ±0,5–1 mm |
| Kalibrace kamery vůči robotům | ±0,5–1 mm |
| Posun pražce po měření | ~0 (pražec stojí, průběžně se hlídá) |
| **Měření (fit)** | **zbytek** |

Na měření teoreticky zbývá kolem ±4,5 mm. **Návrh cíle pro měření:** 3σ ≤ 2 mm v poloze hmoždinky a ≤ 0,5° v úhlu. Rezerva kryje neznámé vlivy na lince (vibrace, teplota, zakrytí). Výsledek se vždy uvádí jako dosažená hodnota, ne jen jako splněno/nesplněno.

**Aktualizace 2026-12-02:** na měření je ~30 s, rychlost tedy není omezení (viz 2a). Prioritou je spolehlivost a přesnost středu díry (~5 mm).

**Původní důsledek (do 2026-12-02):** prioritou je rychlost (ideálně jeden snímek) a spolehlivost (zakrytí, sousedé, žádné chybné fity), ne desetiny milimetru. Reference s přesností ~0,5 mm stačí.

**Latence od zastavení k poloze:** zatím neurčena. Experiment změří závislost chyby na počtu snímků a době výpočtu, hodnota se stanoví později.

## 2a. Směr od 2026-12-02 (dohodnuto s uživatelem)

1. **Zmenšená maketa rámu se 2 kamerami proti sobě.** Každá D457 vidí objekt z jedné strany (bok, čelo, horní plocha), mračna obou se spojí do jednoho fitu. Rozměry makety podle rámu (`media/ram.png`, ~1,46 m nad objektem), zmenšené na laboratoř.
2. **Ruší se vzor projektorů dvou kamer?** Když svítí obě, každá vidí i tečky té druhé. Ověřit:
   - obě svítí současně,
   - svítí jen jedna, druhá snímá bez vlastního projektoru,
   - střídání snímek po snímku (emitor jedné zapnout, druhé vypnout).
   Jestli současné svícení vadí, svítí jen jedna, nebo se kamery střídají.
3. **Co se měří:** poloha a natočení objektu ve všech osách. Z nich se počítá **střed díry pro šroub**. Požadovaná přesnost středu díry **~5 mm** (výchozí bod), robot si zbytek dohledá sám. Natočení stačí v míře, kterou 5 mm v poloze díry vyžaduje (pro díru 400 mm od středu objektu odpovídá 0,1° přibližně 0,7 mm).
4. **Přesný model objektu:** testovací objekt se změří 3D skenerem. Fituje se tento sken, ne ideální STL z návrhu.
5. **Cíl:** fitnout přesně změřený model na aktuální odlitek, určit jeho polohu a natočení a zjistit, jak skutečně vypadá (odchylky tvaru), aby robot navrtal šroub správně. **Na měření je ~30 s**, počet snímků ani fps nejsou omezení. Lze tedy průměrovat víc snímků a střídat projektory.

Dosavadní stav (LOG 2026-12-02): jedna kamera, jeden snímek, opakovatelnost středu 0,19 mm a natočení 0,08° (1σ). Opakovatelnost je tedy hluboko pod 5 mm. Rozhodne **přesnost** (kalibrace, spojení dvou kamer, model), kterou ověří fáze 0 se známými posuny a referenčními značkami.

## 3. Výchozí stav

### Linka (cílové nasazení)
- **Pražec PKK13 W49:** délka 2600 mm, dole 230–300 mm, nahoře 150–185 mm, výška 185–249 mm. Boky mají sklon 11°, horní zkosení 20°. Model: [test_object/w49_0.stl](../test_object/w49_0.stl), výkres: [test_object/001_49_BET_Vykres_tvaru_PKK_13_W49_20260303.pdf](../test_object/001_49_BET_Vykres_tvaru_PKK_13_W49_20260303.pdf).
- **Hmoždinky Sdü 25:** 4 kusy v ose pražce, x = ±671 a ±840 mm od středu, ústí R ≈ 18–19 mm (podle STL).
- **Řada pražců:** pražce leží na sraz, dotýkají se dole. Nahoře mezi nimi zůstává mezera ~115–150 mm, boky se zakrývají jen částečně.
- **Takt:** pražec ~28 s stojí, pak se řada posune o šířku jednoho pražce. Roboti začínají hned po zastavení, takže **měření musí být co nejrychlejší**. Během práce se má poloha průběžně ověřovat, přičemž roboti část pražce zakrývají.
- **Kamery:** na rámu nad pracovním prostorem robotů, ~1,5–1,7 m nad pražcem. Zorné pole ~3,0 m napříč (pražec + 2× 0,2 m) × 3,0 m podél linky, tedy objektivy ~90°.
- **Uvažovaná uspořádání:** tři kamery napříč linkou (krajní a prostřední, páry L–M a M–R), nebo dva nezávislé páry, jeden na každou stranu. Fit může být celkový nebo zvlášť pro každou stranu.

### Experiment
- **Kamery:** 2× D457 v USB režimu (hlásí se jako D455), tj. 4 IR snímače 1280 × 800 s globální závěrkou a 2 vestavěné projektory náhodného vzoru. Upevněné na **tuhém profilu** s posuvnými úchyty.
- **Testovací objekt:** **betonový**, model [test_object/test_object_model.stl](../test_object/test_object_model.stl). Tvar „rybí kosti“ 775 × 157 × 103 mm, rovná horní plocha, svislé stěny, bez otvorů. Půdorys je symetrický při otočení o 180°.
- **Referenční prvky:** **nalepené značky**, otvory se nevrtají (viz fáze 0).
- **Měřidla:** posuvka, ocelové pravítko / metr, úhelník.
- **Kalibrace:** ChArUco vytištěný na rovné tuhé desce.
- **Prostředí:** kancelář / laboratoř.
- **Reálný pražec W49:** zatím nedostupný, přenos na pražec jen simulací.
- **Software:** Python + OpenCV + pyrealsense2. Existující nástroje jsou v [tools/](../tools/).

## 4. Jak experiment přiblížit lince

Chyba v milimetrech závisí hlavně na velikosti pixelu na objektu (GSD) a úhlu triangulace. Na D457 je proto nastavíme do rozsahu linky. Kvůli volnější toleranci je rozsah GSD rozšířený i na hrubší pixely, které umožní levnější kamery.

| Parametr | Linka | D457 v experimentu |
|---|---|---|
| GSD | ~1–3 mm/px podle kamery (2/3" ≈ 1,5; 1,1" ≈ 1,0) | Z ≈ 0,65 / 1,0 / 1,5 m → ~1,0 / 1,5 / 2,3 mm/px (fx ≈ 640–675 px, ověřit) |
| Úhel triangulace | ~19–30° (pár na stranu), ~40° (L–M při 3 kamerách) | 15° / 30° / 45° sbíhavě. Na Z = 1 m: B ≈ 0,26 / 0,54 / 0,83 m, na Z = 1,5 m pro 30°: B ≈ 0,8 m |
| Poloha v zorném poli | až ~45° od osy | HFOV 87°, tj. až ~43° od osy, testovat střed i okraj |
| Stereo | vlastní párování, nebo hotová 3D stereo kamera | **vlastní párování nad IR snímky D457** a vestavěná hloubka D457 jako zástupce hotové 3D kamery |
| Projekce | externí projektor(y) náhodného vzoru | vestavěné emitory D457: vypnuto / A / B / A+B |
| Rychlost | poloha co nejdříve po zastavení | chyba v závislosti na počtu snímků (1, 2, 5, 10) a čas výpočtu |
| Povrch | beton | beton |

**Co se nepřenese a ověří se až na lince:**
- šum a vlastnosti snímačů,
- širokoúhlé objektivy a jejich zkreslení,
- výkon externích projektorů na denním světle,
- tepelná stabilita a vibrace rámu při pohybu robotů,
- doznívání pohybu linky po zastavení,
- prach.

**Tvarové rozdíly:** testovací objekt má svislé stěny a rovnou horní plochu. X, Y a Rz tedy určují hlavně hrany, což je horší případ než u pražce, jehož skloněné boky a zkosení polohu váží plochami. Přenos na W49 se proto udělá simulací (fáze 3a a 6).

## 5. Fáze

Každá fáze má cíl, kroky, výstup a kritérium pro pokračování. Kritéria jsou návrhy a před začátkem fáze se potvrdí.

### Fáze 0 – Testovací objekt a reference
**Cíl:** mít objekt s referenčními značkami a jednoduchý způsob, jak ho stavět do známých poloh.
1. Změřit hlavní rozměry objektu posuvkou a pravítkem a porovnat se STL (délka, šířky konců a zúžení, výška). Odchylka od STL je analogie výrobní tolerance pražce.
2. **Referenční značky:** 2 na každém širokém konci, nesymetricky, aby značky určily i orientaci.
   - Kruhový terč ~Ø 20–30 mm (černý kruh nebo mezikruží na bílém).
   - Tisknout **laserovou tiskárnou**. Uhlíkový toner je černý i v IR, kdežto inkoustové barvivo bývá v IR průhledné. Kontrast ověřit snímkem z D457.
   - Tenký papír nebo fólie, aby značky neměnily tvar povrchu.
   - Polohu středů změřit posuvkou od čel a boků.
   - Značky se nepoužijí pro fit, ve fitu se oblast kolem nich zamaskuje.
3. **Referenční polohy:** podložka (stůl nebo podlaha) se dvěma dorazy v úhlu 90°, nastavenými úhelníkem.
   - Známé posuny: odměřit posuvkou nebo pravítkem od dorazu (5, 10, 50, 100 mm), případně distančními bloky změřenými posuvkou.
   - Známé natočení Rz: blok známé tloušťky Δ mezi doraz a jeden konec, Rz = atan(Δ/L).
   - Známý náklon: podložka známé tloušťky pod jedním koncem.
4. **Sousední tělesa:** dva hranoly (třeba trámky nebo tvárnice) zhruba stejné výšky jako „sousední pražce“ na sraz.
5. **Atrapa ruky robota** pro test zakrytí, třeba trubka nebo profil na stojanu.

**Výstup:** protokol rozměrů objektu, poloh značek a postup stavění do referenčních poloh.
**Kritérium:** reference posunů s přesností ≤ 0,5 mm a natočení ≤ 0,1°.

### Fáze 1 – Akvizice
**Cíl:** spolehlivě získat IR snímky ze 4 snímačů s plně řízeným nastavením.
1. Obě D457 podle sériového čísla, každá na vlastním USB 3 řadiči (ověřit přes [tools/usb_diagnose.py](../tools/usb_diagnose.py)).
2. Formáty IR: Y8 (rektifikovaný továrně?) vs. Y16 (nerektifikovaný?). Ověřit, co D457 nabízí, v jakých rozlišeních a FPS. Z toho plyne, jestli kalibrovat vlastní intrinsiky.
3. Ruční expozice a zesílení, ovládání emitoru každé kamery zvlášť (vyp./zap./výkon, případně střídání po snímcích).
4. Časové značky, ztracené snímky, teplota. Test 10 min stability a ohřev: drift hloubky a polohy po zapnutí.
5. Nástroj pro sběr: na povel nasnímat N snímků ze všech snímačů a uložit surová data a metadata (sériová čísla, formát, expozice, stav emitorů, časové značky, teplota) do `captures/<session>/`.
6. Kontrast IR snímků na betonu a na značkách s emitorem i bez něj.

**Výstup:** skript pro sběr, protokol dostupných režimů, doba ohřevu před měřením.
**Kritérium:** 0 ztracených snímků v 10 min ve zvoleném režimu a známá doba ustálení.

### Fáze 2 – Kalibrace a geometrie stanoviště
**Cíl:** kalibrace externích stereo párů, jejíž chyba neomezuje fit.
1. ChArUco vytištěný na rovné tuhé desce (sklo, hliník, silné MDF), delší strana ~40–60 cm pro Z ≈ 1 m, větší pro 1,5 m. Tisknout s pigmentem nebo tonerem, který je kontrastní v IR. Kontrast ověřit snímkem D457. Rozměr čtverce změřit posuvkou.
2. Intrinsiky 4 snímačů (pokud se nepoužijí tovární) a extrinsiky mezi D457 pro každou konfiguraci (Z × úhel) na tuhém profilu.
3. Validace na nezávislých snímcích: reprojekční chyba, epipolární chyba, měření známé délky (tabule, objekt).
4. Opakovatelnost: 3× rekalibrace stejné sestavy, rozptyl základny a natočení. Stabilita v čase (ohřev) a po lehkém poklepu na profil.
5. Mapa: GSD a překryv zorných polí pro každou konfiguraci.

**Výstup:** kalibrační soubory, validační protokol, mapa měřicího objemu.
**Kritérium (návrh):** reprojekční RMS < 0,3 px a chyba známé délky na validaci < 0,5 mm.

### Fáze 3a – Simulace (bez hardwaru, může běžet souběžně s fázemi 0–2)
**Cíl:** odladit fit na datech se známou pravdou a zjistit, které DOF jsou slabé.
1. Ze STL testovacího objektu i W49 vygenerovat syntetická mračna bodů z dané geometrie kamer, s nastavitelným šumem hloubky, výpadky, rozmazáním hran, zakrytím a sousedy.
2. Fit (hrubá poloha z předchozí známé polohy, pak robustní ICP point-to-plane proti STL) a výpočet poloh referenčních prvků a hmoždinek.
3. Citlivost chyby polohy prvků na šum, hustotu bodů, zakrytí a variantu fitu (celý objekt vs. jedna strana).
4. Výpočetní čas fitu podle počtu bodů. Zjistit, jak moc lze mračno zředit bez ztráty přesnosti.

**Výstup:** fitovací knihovna ověřená na syntetice a první predikce pro W49 v geometrii linky.
**Kritérium:** na bezšumové syntetice chyba < 0,01 mm, tj. kód je správný.

### Fáze 3b – Stereo a fit na reálných datech
**Cíl:** celý řetězec nad daty z D457.
1. Rektifikace externích párů, husté párování (SGBM a alternativy), filtrace, mračno bodů. Paralelně stejný fit nad vestavěnou hloubkou D457.
2. Segmentace objektu od podložky a sousedů, fit podle fáze 3a.
3. Výstup každého měření: poloha v 6 DOF, mapa residuí, vypočtené polohy značek, čas každého kroku.
4. Kontrola nezávislá na fitu: značky detekované přímo v IR obraze (elipsy, triangulace) vs. vypočtené z fitu. Rozdíl odhalí systematiku. Na lince jde totéž s ústím hmoždinek.

**Výstup:** zpracovací řetězec spustitelný nad uloženými daty.
**Kritérium:** fit konverguje na všech základních snímcích a residua nemají zjevnou systematiku.

### Fáze 4 – Hlavní měření přesnosti, rychlosti a spolehlivosti
**Cíl:** změřit chybu vypočtených poloh značek, její závislost na parametrech a spolehlivost fitu.

**Metriky:**
- **Přesnost:** |Δ vypočtené polohy značky − Δ reference| pro dvojice referenčních poloh (posuny, Rz, náklon).
- **Opakovatelnost:** σ bez přeložení objektu a σ s přeložením na stejný doraz.
- **Spolehlivost:** podíl úspěšných fitů a podíl chybných fitů, které se nepoznaly. Chybný fit, který se nepozná, je na lince nejhorší případ.
- **Rychlost:** čas od snímku k poloze a chyba podle počtu snímků.
- Hodnotí se zvlášť X, Y, Z, úhly a 3D vzdálenost, a zvlášť značky blízko a daleko od středu (vliv ramene).

**Postup:** základní konfigurace (Z ≈ 1 m, úhel 30°, oba emitory, 1 snímek), pak měnit vždy jeden parametr:
1. GSD: Z = 0,65 / 1,0 / 1,5 m.
2. Úhel triangulace: 15° / 30° / 45°.
3. Projekce: vypnuto / A / B / A+B.
4. Počet snímků: 1 / 2 / 5 / 10, případně střídání vzorů.
5. Poloha v zorném poli: střed / okraj.
6. Zdroj hloubky: vlastní stereo z externího páru vs. vestavěná hloubka jedné D457.
7. Varianta fitu: celý objekt vs. jen jedna polovina (odpovídá straně pražce pro jednu dvojici robotů).
8. Uspořádání: jeden pár vs. „tři kamery“ (jedna D457 uprostřed, druhá postupně vlevo a vpravo na statickém objektu).

Nakonec potvrzovací měření nejlepší kombinace s plným počtem opakování.

**Doplňkové testy blízké lince:**
- **Sousedé na sraz:** oddělení objektu a vliv na X.
- **Částečné zakrytí atrapou robota:** chyba značek v zakryté i viditelné části a od jakého zakrytí fit selže nebo dá chybný výsledek.
- **Detekce posunu:** nejmenší spolehlivě zjistitelný posun (0,5 / 1 / 2 / 5 mm) pro průběžné hlídání během práce robotů.
- **Posun o „takt“:** objekt posunout o definovaný krok mezi dorazy a ověřit konzistenci polohy před a po posunu.

**Výstup:** tabulky a grafy chyb, spolehlivosti a času podle parametrů a doporučená konfigurace.
**Kritérium (návrh):** v doporučené konfiguraci 3σ ≤ 2 mm a ≤ 0,5° na značkách, žádný nepoznaný chybný fit a čas od posledního snímku k poloze změřený.

### Fáze 5 – Ověřený model chyb
**Cíl:** spojit simulaci (3a) s měřením (4).
1. Kalibrovat šumový model simulace podle naměřeného šumu hloubky a residuí.
2. Ověřit, že simulace predikuje naměřené chyby fáze 4 (např. v rámci ±30 %).
3. Pokud ne, najít chybějící zdroj chyby (kalibrace, hrany, systematika párování).

**Výstup:** simulační model se známou platností.

### Fáze 6 – Přenos na linku
**Cíl:** podklad pro návrh průmyslové sestavy a seznam toho, co doověřit.
- **6a:** simulace W49 v geometrii linky (1,5–1,7 m, ~90°, 3 kamery vs. 2 páry, řada pražců na sraz, zakrytí roboty) pro kandidátní kamery a objektivy. Zvážit i hotové průmyslové 3D stereo kamery, pokud je tolerance dovolí. Výsledek: predikce chyby na hmoždinkách a doba měření.
- **6b (odloženo):** měření reálného pražce W49 s D457, až bude pražec k dispozici. Ústí hmoždinek slouží jako přímá kontrola vypočtených poloh.
- **6c:** seznam doověření na průmyslovém hardwaru: zkreslení širokoúhlých objektivů, výkon projektorů na denním světle (K2a: okolní světlo v laboratoři ubírá kontrast vzoru ~2×; v hale má být podle uživatele spíš méně světla než v laboratoři, ověřit měřením na místě; kdyby ne, zvážit úzkopásmový filtr a pulzní projektor s krátkou expozicí), vibrace rámu, teplota, prach, hardwarový trigger kamer, doznívání posunu.

**Výstup:** doporučené uspořádání, kamery, objektivy, projekce a odhad přesnosti a rychlosti s nejistotou.

## 6. Role agenta

- **Před každým měřením** navrhne konkrétní test: co nastavit, kolik opakování, co se očekává podle simulace.
- **Kód** píše a spouští (sběr, kalibrace, fit, vyhodnocení). Fyzické změny sestavy dělá uživatel.
- **Po každém měření** výsledek vyhodnotí proti očekávání a kritériu fáze, zapíše ho do [LOG.md](LOG.md) a navrhne další krok.
- **Na nesrovnalosti** (výsledek mimo očekávání, podezření na systematiku, slabou referenci) upozorní dřív, než se na nich začne stavět.
- **Přechod do další fáze** a změny plánu schvaluje uživatel.
- **Data:** každé měření má vlastní složku `captures/<datum>_<test>/` s metadaty. Žádný výsledek bez dohledatelných dat.

## 7. Otevřené otázky

1. Latence od zastavení k poloze: určí se podle výsledků fáze 4 a podle toho, jak dlouho robot přejíždí k pražci.
2. Rozpočet chyb: ověřit u dodavatele robotů absolutní přesnost a způsob kalibrace robotů vůči kamerám.
3. Reálný pražec W49 pro fázi 6b: až bude k dispozici.

## 8. Rozhodnutí

| Datum | Rozhodnutí |
|---|---|
| 2026-11-11 | Tolerance robota ±5 mm a ±3°, čím menší chyba, tím lépe. Priorita: rychlost a spolehlivost. |
| 2026-11-11 | Testovací objekt je betonový. Referenční prvky jsou nalepené značky, nevrtá se. |
| 2026-11-11 | Reference: posuvka, ocelové pravítko / metr, úhelník a dorazy. Bez koncových měrek. |
| 2026-11-11 | Kalibrace na vytištěném ChArUco na tuhé desce. Kamery na tuhém profilu. Experiment v laboratoři. |
| 2026-11-11 | Reálný pražec zatím není k dispozici, přenos na W49 se udělá simulací. |
| 2026-12-02 | Další krok: zmenšená maketa rámu, 2 kamery proti sobě, mračna spojená do jednoho fitu (oddíl 2a). |
| 2026-12-02 | Ověřit vzájemné rušení projektorů dvou kamer; při rušení svítí jen jedna, nebo se střídají snímek po snímku. |
| 2026-12-02 | Výstup pro robota: střed díry pro šroub z polohy a natočení objektu, přesnost ~5 mm jako výchozí bod; zbytek dohledá robot. |
| 2026-12-02 | Testovací objekt se změří 3D skenerem, fituje se změřený model. Cíl: poloha, natočení i skutečný tvar odlitku. |
| 2026-12-02 | Čas na měření ~30 s: počet snímků a fps nejsou omezení (průměrování, střídání projektorů povoleno). |
| 2026-12-11 | Pracuje se jen na notebooku (snímání i zpracování), server se dál nepoužívá. |
| 2026-12-14 | Dál se používají jen data z 2026-12-11 (série a video otáčení) a přesný model `mesh_v2026`. Blok je souměrný při otočení o 180° (potvrdil uživatel), čela se geometrií nerozlišují. Další cíl: detekce a fit bloku v živém obrazu (přesnost před rychlostí). |
| 2026-12-14 | Detekce v živém obrazu: teď jen scéna z 2026-12-11 (ostré nasazení: pražec na výrobním pásu, zatím neřešit). Deska ChArUco je pro detekci a fit zakázaná (jen kalibrace A–B). Živý obraz se nejdřív simuluje přehráním záznamu, na kamerách až na pokyn uživatele. Detekce musí umět říct „blok tu není“. Zatím jen z obou kamer. Úspěch: do 5 mm a 1° od dosavadního fitu (modulo 180°) na ≥ 99 % snímků, žádná falešná poloha. Ze dvou souměrných poloh: při sledování bližší k předchozímu snímku, při detekci ta s osou +y modelu víc doprava v obraze A (baseline, upraví se podle výsledků). |
| 2026-12-14 | Detekce zatím jen z IR teček (bez husté hloubky); hustá hloubka a nižší fps jako pozdější možnosti (TASKS.md). |
| 2026-12-14 | Detekce na sérii z 2026-12-11: úspěch se počítá proti fitu bez desky spuštěnému z referenční polohy série (fit bez desky se od reference s deskou liší až o 1,4° a 1,7 mm, tolerance 1° by na sérii nebyla splnitelná). Rozdíl od reference série se vypisuje vedle. Video zůstává proti dosavadnímu fitu videa (*neplatí, nahrazeno rozhodnutím o videu níže*). |
| 2026-12-14 | Video z 2026-12-11: úspěch a falešné polohy se počítají proti fitu bez desky spuštěnému z dosavadní polohy videa (stejně jako série). Rozdíl od dosavadního fitu videa se vypisuje vedle; snímky 176, 180 a 288 (fit s deskou tam má špičku natočení > 1°) jsou výkyv reference. |
| 2026-12-14 | Reference pro přesnost fitu je ruční anotace rohů uživatelem (`anotace.py`). Poloha z hran v obraze se nepoužívá (vizuálně nepřesná). |
| 2026-12-14 | Synchronizace kamer nejdřív softwarově (měření a nastavení časového posunu A–B, `emitter_always_on`). Hardwarová synchronizace kabelem odložena (kabel není, použitelnost na lince nejasná); agent připomene po vyhodnocení softwarové cesty. |
| 2026-12-14 | `emitter_always_on` zůstává vypnutý; snímací skripty po spuštění nastaví posun kamer B−A do 0–2 ms (restart B) a u každého páru ukládají posun. Kolik snímků vidí jen jeden vzor, se vyhodnotí z dat (`sync_kamer.py vzory`). Hardwarová synchronizace dál jen jako připomínka. |
| 2026-12-14 | Další cíl: lokalizátor na živých kamerách na notebooku (spec `.scratch/zivy-beh/spec.md`), před přesností a zakrytým blokem. Před během nová kalibrace p2. Pomalý výpočet přijat (poslední současný pár). Posun kamer během běhu jen hlídat a varovat. Počítat i s měřením za pohybu. Zakrytý blok řešit podle živých dat. Dlouhé měření driftu teď ne; provoz na hodiny (drift) a `emitter_always_on` jen připomínka. |
| 2026-12-11 | Dvě pevné kamery z různých úhlů, snímané současně; varianty projektorů AB, jen A, jen B. Kalibrace deskou ChArUco A3 (11 × 8 po 32 mm, stávající tisk na nové rovné podložce); A4 jen jako záloha. |
