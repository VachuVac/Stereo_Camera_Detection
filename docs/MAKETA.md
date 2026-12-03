# Zmenšená maketa rámu se dvěma kamerami

Stav 2026-12-02. Směr a rozhodnutí v [PLAN.md](PLAN.md) (oddíl 2a), úkoly v [TASKS.md](TASKS.md).

## 1. Měřítko

**Měřítko s = 0,30** = délka testovacího objektu / délka pražce = 775 / 2600 mm. Všechny vzdálenosti rámu se vynásobí 0,30, úhly zůstanou stejné.

| | linka (W49) | maketa (testovací objekt) |
|---|---|---|
| délka objektu | 2600 mm | 775 mm |
| výška kamer nad horní plochou objektu | 1460 mm (`media/ram.png`) | **~440 mm** |
| díry pro šroub od středu objektu | ±671 a ±840 mm | ±200 a ±250 mm (odpovídající místa na objektu) |
| zorné pole napříč | ~3000 mm | ~900 mm |
| kamera od středu objektu podél délky | X (odměřit na rámu) | 0,30 · X, plánek: 447 mm |
| boční posun kamery (A na jednu stranu, B na druhou) | Y (odměřit na rámu) | 0,30 · Y, plánek: 200 mm |
| natočení kamer, úhel mezi nimi | – | **stejné jako na rámu** |

**Plánek:** `vystupy/maketa/plan_makety.png` (a `.pdf`): půdorys, bokorys, kóty, zorná pole. Vytváří ho `tools/experimental/maketa_plan.py`. Polohy kamer na rámu jsou předpoklad (1500 mm podél délky, 670 mm bočně → maketa 447 a 200 mm, sklon 33° od svislé, natočení 44° k ose objektu). Po odměření: `python tools/experimental/maketa_plan.py --x-ram <mm> --y-ram <mm>`. Varianta s kamerami v ose objektu pro srovnání: `plan_makety_v_ose.png`.

Uspořádání (2026-12-03, návrh uživatele): dvě kamery **proti sobě „do kříže“**. Kamera A je za jedním čelem a posunutá k jednomu boku, kamera B za druhým čelem a posunutá k druhému boku. Každá vidí jeden roh objektu: své čelo, jeden bok a horní plochu, tedy tři strany jako v úspěšném testu 2026-12-02. Obě dohromady pokryjí obě čela, oba boky i horní plochu. Proti kamerám v ose objektu (ty vidí boky jen šikmo):
- boky ve výhledu určí polohu napříč a natočení kolem svislé osy plochami, ne jen hranami horní plochy,
- kamery si nemíří přímo do objektivu (projektor druhé kamery by mohl oslnit),
- na lince leží pražce na sraz, boky jsou zakryté sousedy zčásti (nahoře mezera ~115–150 mm); ověřit simulací, kolik boku tam bude vidět.

Na desku ChArUco položenou naplocho uprostřed musí vidět obě kamery: z ní se spočítá jejich vzájemná poloha.

Na co dát pozor:
- **Kamery jsou blíž, takže měří přesněji než na lince.** Na 0,44 m připadá na pixel ~0,7 mm, na lince 1–3 mm. Chyba hloubky roste se čtvercem vzdálenosti, stejná kamera by na 1,46 m měla šum hloubky ~11× větší. Maketa proto ověřuje postup: co je vidět, rušení projektorů, spojení dvou kamer, fit, střed díry. Čísla přesnosti se na linku přepočtou (simulace, fáze 3a).
- Zpracování teď počítá body od 0,4 m. Pro maketu se pouští s `--zmin 250` (`fit_stl.py`, `fit_jitter3d.py`) a `--zmin 0.25` (`dots3d.py`, tam v metrech).
- Kamery na tuhém profilu, během měření se jich nedotýkat. Každý posun kamery znamená novou kalibraci.

## 2. Test rušení projektorů

**Otázka:** ruší se vzory, když svítí obě kamery najednou?

Vzor kteréhokoli projektoru je pro stereo obou kamer jen textura. Kamera počítá hloubku ze svých dvou IR snímků, vlastní projektor nepotřebuje. Stačí tedy porovnat stejnou scénu ve stavech:
- **AB:** svítí obě,
- **A:** jen kamera A,
- **B:** jen kamera B.

| | |
|---|---|
| Nastavení | objekt v maketě, 12 ms, gain 16, laser 360 mW, stejná scéna, nic se nehýbe |
| Opakování | 10 párů v každém stavu (`--order series`), pak 10 × střídání A, B snímek po snímku (`--order interleave`) |
| Měřítka (pro každou kameru zvlášť) | počet teček na objektu, podíl skokanů a σ mezi snímky (`fit_jitter3d.py`), opakovatelnost fitu (`fit_compare.py`) |
| Očekávání | AB: víc teček, ale překryté tečky dvou projektorů můžou splývat → víc chybných spárování a skokanů. A nebo B: každá kamera vidí vzor jedné strany, plochy odvrácené od svítící kamery jsou slabší. Pokud AB nebude horší než A/B o víc než šum (σ, skokani do ~5 %), svítí obě; jinak střídání A/B. |

## 3. Návod u sestavy (notebook)

1. Na notebook zkopírovat ze serveru (nebo `git pull`, push je na GitHubu):
   - `tools/common.py`
   - `tools/capture_2cam.py`
   - `tools/capture_ir.py` (používá nové funkce z `common.py`)
2. **ChArUco:** vytisknout `F:\beton_snimani\vystupy\kalibrace\charuco_11x8_32mm_A3.pdf` na A3 na **100 %** (ne „přizpůsobit stránce“). Pravítkem změřit kontrolní úsečku (100 mm) a šířku desky (352 mm), hodnoty napsat agentovi. Nalepit na tuhou rovnou desku (sklo, hliník, dibond), bez bublin.
3. Obě D457 do **různých USB 3 portů**. Spustit náhled:
   `python tools/capture_2cam.py --preview`
   - Okno ukazuje levý IR kamery A | kamery B, v textu sériové číslo.
   - Klávesy: `a` / `b` emitor A / B, `+` / `-` expozice, `s` uložit, `q` konec.
   - Namířit tak, aby obě kamery viděly celý objekt a desku ChArUco uprostřed.
   - Když jedna kamera nenaběhne: `--fps 15`.
4. **Test rušení** (objekt v maketě, nehýbat):
   - `python tools/capture_2cam.py --test ruseni --emitters AB,A,B -n 10 --note "maketa, vyska kamer ... mm, ..."`
   - `python tools/capture_2cam.py --test stridani --emitters A,B --order interleave -n 10 --note "..."`
5. **Kalibrace kamer vůči sobě** (objekt pryč, deska místo něj):
   - `python tools/capture_2cam.py --test charuco --preview --note "..."`
   - V náhledu vypnout oba emitory (`a`, `b`), aby tečky nerušily značky.
   - Uložit ~15 poloh desky (`s`): naplocho uprostřed, posunutá, natočená, nakloněná do ~30°. Vždy ji musí vidět obě kamery celou.
6. Složky `captures\<datum_čas>_ruseni`, `_stridani`, `_charuco` zkopírovat na server do `F:\beton_snimani\captures\`.

Složky se dvěma kamerami zpracování čte, kameru volí `--serial` (bez něj kamera A). Kalibrační skript pro ChArUco a spojení mračen do jednoho fitu se napíšou, až budou data.

## 4. Jen jeden kabel USB 3.2: kamery postupně (2026-12-03)

Kamery stojí proti sobě a snímají se jedna po druhé, kabel se přepojuje. Dokud se nic nepohne (kamery, objekt, deska), je to pro statickou scénu totéž jako snímat současně. **Postupně jde všechno kromě testu rušení projektorů**: druhá kamera bez připojení nesvítí, takže každý snímek je stav „svítí jen ta, která snímá“.

Kamera A = 341522302751, kamera B = 342622302764 (podle toho, kterou postavíš na kterou stranu, v poznámce uvést). Snímá se starším ověřeným `tools/capture_ir.py` (jedna kamera).

Zásady:
- Při přepojování kameru přidržet, aby se kabelem nepohnula. Kabel vést tak, aby za kameru netahal.
- Mezi snímky kamer A a B na scéně nic neměnit.

### Postup
1. Sestavit podle plánku (`vystupy/maketa/plan_makety.png`): kamery ~440 mm nad horní plochou, ~450 mm za středem bloku podél délky a ~200 mm bočně (A k jednomu boku, B k druhému), sklon ~33° od svislé, natočené k bližšímu konci bloku. Každá musí vidět své čelo, svůj bok a horní plochu. Blok leží na velké ploše, nenakloněný.
2. **Namířit:** připojit A, `python tools/capture_ir.py --serial 341522302751 --preview --exposure 12000`. Celý blok v záběru, tečky na bloku zřetelné, bez saturace (červené pixely). Totéž pro B (`--serial 342622302764`).
3. **Blok z obou stran** (kabel na A):
   `python tools/capture_ir.py --serial 341522302751 --test maketa_A --emitter on --exposure 12000 -n 10 --note "maketa, kamera A strana ..., vyska ... mm"`
   Přepojit na B:
   `python tools/capture_ir.py --serial 342622302764 --test maketa_B --emitter on --exposure 12000 -n 10 --note "..."`
4. **ChArUco** (blok pryč, deska naplocho uprostřed, kamera B je zrovna připojená). Emitor vypnutý, expozici nastavit v náhledu tak, aby byla deska v pokojovém světle dobře vidět (klávesy `+` / `-`, `e` emitor):
   - poloha 1: `python tools/capture_ir.py --serial 342622302764 --preview --emitter off --exposure 20000 --test charuco_p1_B`, uložit `s`, `q`. Přepojit na A, totéž se `--serial 341522302751 --test charuco_p1_A`.
   - poloha 2: desku posunout a natočit, **začít kamerou, která je zrovna připojená** (A), pak B. Tak stačí jedno přepojení na polohu.
   - Celkem 5 poloh (uprostřed, posunutá k A, posunutá k B, natočená o ~45°, podložená z jedné strany o ~3 cm). Vždy ji musí vidět obě kamery celou.
5. Složky `captures\*_maketa_A`, `*_maketa_B`, `*_charuco_p*` zkopírovat na server do `F:\beton_snimani\captures\`.

### Co se z toho spočítá a očekávání
- Fit bloku zvlášť z A a z B, každá vidí své čelo, horní plochu a boky: ≥ 93 % bodů do 5 mm, RMS pod 1 mm (blok je blíž než minule, 0,5 m proti 0,7–1,1 m), opakovatelnost středu ~0,1–0,2 mm.
- Vzájemná poloha kamer dvakrát nezávisle: z desky ChArUco a z polohy bloku viděné oběma kamerami. Shoda do ~1–2 mm a ~0,2° = kalibrace sedí.
- Spojená mračna A + B do jednoho fitu: celý blok pokrytý body, střed díry z obou stran.

Test rušení projektorů počká na druhý kabel USB 3 (USB-C, jako ten stávající). Pro samotné rušení by stačil i USB 2 kabel: druhá kamera by na něm jen svítila, případně snímala s `--fps 6`.
