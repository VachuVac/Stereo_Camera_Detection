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
| vodorovná vzdálenost kamery od středu objektu | X (odměřit v modelu rámu) | 0,30 · X |
| natočení kamer, úhel mezi nimi | – | **stejné jako na rámu** |

**Plánek:** `F:eton_snimaniystupy\maketa\plan_makety.png` (a `.pdf`): půdorys, bokorys, kóty, zorná pole. Vytváří ho `tools/experimental/maketa_plan.py`. Vodorovná poloha kamer na rámu je předpoklad (1500 mm od středu pražce → 447 mm na maketě, sklon 25°). Po odměření skutečné hodnoty: `python tools/experimental/maketa_plan.py --x-ram <mm>`.

Uspořádání: dvě kamery **proti sobě**, každá na jedné straně objektu, skloněná k objektu. Každá vidí horní plochu a svou stranu (bok nebo čelo). Na desku ChArUco položenou naplocho uprostřed musí vidět obě: z ní se spočítá jejich vzájemná poloha.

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
