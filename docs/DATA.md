# Ukládání dat

## Složka měření

```
captures/<YYYYMMDD_HHMMSS>_<test>/
  meta.json                 nastavení a kontext celého měření
  <serial>_ir1_000.png      levý IR, 8 bit (Y8) nebo 16 bit (Y16)
  <serial>_ir2_000.png      pravý IR
  <serial>_depth_000.png    vestavěná hloubka, 16 bit, jednotky = depth_scale
  ...                       index snímku 000, 001, ...
  results/                  čísla ze zpracování (json, npz, ply, csv), nikdy surová data
```

Obrázky a 3D pohledy k prohlížení: `vystupy/<YYYYMMDD_HHMMSS>_<test>/` v kořeni projektu (mimo git), obrázky k jednotlivým snímkům v podsložce `detail/`.

`<test>` krátce a bez mezer, např. `emitor_zap_vyp`, `rovina_z1000`.

## meta.json (minimum)

```json
{
  "test": "emitor_zap_vyp",
  "datetime": "2026-11-23T15:30:00",
  "note": "betonovy objekt na stole, Z ~ 1 m",
  "cameras": {
    "<serial>": {
      "firmware": "...",
      "usb": "3.2",
      "format": "Y8", "width": 1280, "height": 800, "fps": 30,
      "exposure_us": 8500, "gain": 16,
      "emitter": 1, "laser_power": 150,
      "temperature_c": 41.0,
      "intrinsics": {"ir1": {}, "ir2": {}},
      "extrinsics_ir1_to_ir2": {}
    }
  },
  "frames": [
    {"index": 0, "timestamps_ms": {"<serial>": 0.0}, "frame_numbers": {"<serial>": 0}}
  ]
}
```

Kalibrace se ukládá do meta.json každého měření, i když je tovární. Data se tak dají zpracovat bez kamery.

## Živý běh lokalizátoru

Každé spuštění živého běhu = jedno měření `captures/<YYYYMMDD_HHMMSS>_live_<název>/`. Zapisuje se jen přes `ZapisBehu` v [tools/okamziky.py](../tools/okamziky.py) a čte jen přes `okamziky.prehrani(slozka)` (zdroj okamžiků z přehrání), tvar je tedy definovaný na jednom místě. Každý okamžik jde na disk hned, takže data zůstanou i při přerušení běhu.

```
captures/<YYYYMMDD_HHMMSS>_live_<název>/
  meta.json                 zapsaný jednou na začátku, pak se nemění
  <serial>_ir1_000.png      levý IR okamžiku 0 (index = pořadí okamžiku, stejný pro A i B)
  <serial>_ir2_000.png      pravý IR
  tecky_000.npz             3D tečky okamžiku: A (N×3, v souřadnicích A), B (M×3, v B), float32, mm
  okamziky.jsonl            jeden řádek JSON na okamžik (viz níže); neúplný poslední řádek = přerušení
  konec.json                souhrn po řádném ukončení (počty, důvod konce); při přerušení chybí
  results/                  zpracování (stejně jako u ostatních měření)
```

`meta.json`: jako u měření se 2 kamerami (`test`, `datetime`, `note`, `pyrealsense2`, `cameras` v pořadí A, B s `role`, `fps`, nastavením IR, intrinsikami a extrinsikami) a navíc:
- `sync`: výsledek nastavení posunu kamer po spuštění, klíče přímo v `sync` (záznam z `capture_2cam.nastav_posun`): `nastaveno: true`, `pasmo_ms`, `posun_ms`, `v_pasmu`, `pokusu`, `trvalo_s`, `posuny_ms`, `domena_casu`. Při `--sync-pasmo vyp` se posun nenastavuje, jen jednou změří: `nastaveno: false`, `pasmo_ms: null`, `posun_ms`, `domena_casu`; pásmo pak neplatí (`zivy_beh.pasmo_ms` = null, okamžiky se neoznačují `posun_mimo_pasmo`, `konec.json` má `posun_mimo_pasmo: null`),
- `kalibrace`: kalibrace A–B, kterou dostal lokalizátor: `R_B_do_A`, `t_B_do_A_mm` (x_A = R · x_B + t, mm) a `zdroj` (cesta k výsledku p2),
- `lokalizator`: `model` (cesta k `mesh_v2026_osy.stl`), parametry `DET` a `SLED`,
- `zivy_beh`: parametry běhu (pásmo posunu, expozice, gain, výkon laseru, …).

Řádek `okamziky.jsonl`:

```json
{"index": 0, "cas_ms": {"A": 1797005188609.1, "B": 1797005188610.2}, "posun_ms": 1.1,
 "tecek": {"A": 7997, "B": 8382}, "cas_lokalizace_s": 3.2, "frame_number": {"A": 2483, "B": 2471},
 "vysledek": {"nalezen": true, "druh": "detekce", "R": [[...], [...], [...]], "t": [x, y, z],
              "kvalita": {"bodu": 422, "do5mm_pct": 91.2, "rms_mm": 2.1, "bodu5": 385, "rozpor": 12}}}
```

- `cas_ms`: časové značky snímků A a B ze SDK (ms), `posun_ms` = posun kamer B − A zabalený na periodu (počítá `ZapisBehu`).
- `vysledek`: výstup lokalizátoru (`okamziky.vysledek_json`): poloha modelu v souřadnicích A (x_A = R · x_model + t, mm) nebo `nalezen: false` = „blok tu není“ (`R`, `t` = null), `druh` detekce / sledování, `kvalita` beze změny z lokalizátoru.
- Další údaje okamžiku přidává živý běh (`tools/zivy_beh.py`) jako další klíče: `cas_tecek_s` (3D tečky A i B), `cas_lokalizace_s`, `frame_number` (čísla snímků A a B), `zahozeno` (kolik snímků každé kamery se od minulého okamžiku zahodilo, chybí u prvního), `posun_mimo_pasmo: true` (|posun| mimo pásmo `zivy_beh.pasmo_ms`, jen když pásmo platí; jen varování, B se nerestartuje), `par_nesoucasny_ms` (nezabalený rozdíl časů B − A, když pár není současný; nemá se stát).
- `meta.json` živého běhu má u každé kamery navíc `nastaveni` (expozice, gain, emitor, výkon laseru, `emitter_always_on`, `global_time_enabled` po spuštění). `zivy_beh` obsahuje `nazev`, `exposure_ms`, `gain`, `laser_power_mw`, `emitory`, `sync_pasmo`, `pasmo_ms`, `fps`, `max_okamziku`, `max_s` a `nastaveni_posunu`. `kalibrace` má navíc `kamery` (sériová čísla A, B z p2) a `kontroly` (kontroly p2).
- Napodobený běh bez kamer (`zivy_beh.py --simulace <záznam>`, ověření na serveru) má stejný tvar, ale ukládá se do `vystupy/<YYYYMMDD_HHMMSS>_live_sim_<název>/` a ne do `captures/`, protože to není měření. `sync.simulace` = true.

Přehrání a vyhodnocení na serveru: `python tools/experimental/prehrani.py captures/<složka běhu>` (výstup do `vystupy/<YYYYMMDD_HHMMSS>_prehrani_<složka běhu>/`). Stejný zdroj přehraje i video z 2026-12-11 (`captures/20261211_170505_video_otaceni`, tečky z mezipaměti `results/tecky.npz`, okamžik = snímek A + snímek B nejbližším časem, kalibrace ze série `20261211_163245_otaceni_0`).

## Pravidla
- Surová data se nemažou ani nepřepisují.
- Odkaz na složku patří do záznamu v [LOG.md](LOG.md).
- `captures/` se neverzuje (velká data). Důležitá měření zálohovat jinam.
