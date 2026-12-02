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

## Pravidla
- Surová data se nemažou ani nepřepisují.
- Odkaz na složku patří do záznamu v [LOG.md](LOG.md).
- `captures/` se neverzuje (velká data). Důležitá měření zálohovat jinam.
