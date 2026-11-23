# Deník experimentu

Plán: [PLAN.md](PLAN.md). Nejnovější záznam nahoře.

Šablona záznamu:

```
## YYYY-MM-DD – <fáze> – <název testu>
- Sestava: Z, úhel/základna, emitory, formát, expozice, počet snímků
- Data: captures/<složka>
- Očekávání: (z plánu nebo simulace)
- Výsledek: (čísla)
- Hodnocení: (splněno / nesplněno / nejasné, proč)
- Další krok:
- Rozhodnutí uživatele:
```

---

## 2026-11-23 – K0 – git a prostředí
- Git: v repozitáři jen kód a dokumentace, data (`captures/`, `calib/`, `test_object/`, `media/`, modely) vyloučená v `.gitignore`.
- `environment.yml` (conda `beton`): Python 3.12, pyrealsense2 2.59.1, numpy 2.5.4, opencv 5.0.0. Na serveru vytvořeno a ověřeno (importy OK). `requirements.txt` zrušen.
- Nový `tools/ir_stream_test.py` pro K1. Na serveru bez kamery ověřeno jen chování „kamera nenalezena“.
- Další krok: na notebooku klon, prostředí, `ir_stream_test.py` s jednou D457.

## 2026-11-23 – Organizace – struktura repozitáře a první krok
- Úkoly: měřicí setup (fáze 0), kamery, zachycení vzoru a jednoduchá 3D rekonstrukce z obou IR jedné D457 (fáze 1 + začátek 3b). Detail v [TASKS.md](TASKS.md).
- Struktura: `experiment/` → `docs/`, přidány README.md, CLAUDE.md, docs/TASKS.md, docs/DATA.md, .gitignore. Smazány duplicitní kopie PLAN.md a test_object_model.stl v kořeni (byly bajtově shodné). YOLO skripty a record.py přesunuty do `tools/legacy/`, podklady do `media/`.
- Zjištěno: systémový Python nemá pyrealsense2, je třeba `.venv`.
- Další krok: K1 v TASKS.md (otevřít obě kamery, výpis profilů).

## 2026-11-11 – Plán – verze 2
- Doplněna tolerance robota (±5 mm, ±3°) a rozpočet chyb. Návrh cíle měření: 3σ ≤ 2 mm a ≤ 0,5°.
- Upravená reference (posuvka, pravítko, úhelník, dorazy), nalepené značky místo otvorů, betonový objekt, laboratoř, tuhý profil, tištěný ChArUco.
- Přidány metriky spolehlivosti (nepoznané chybné fity) a srovnání s vestavěnou hloubkou D457 jako zástupcem hotové 3D kamery.
- Další krok: fáze 0 (značky, dorazy, rozměry objektu), fáze 1 (akvizice) a fáze 3a (simulace) mohou běžet souběžně.

## 2026-11-11 – Plán – verze 1
- Sepsán plán experimentu. Testovací objekt a pražec W49 analyzovány ze STL.
- Další krok: odpovědi na otevřené otázky v PLAN.md, oddíl 6. Fáze 0 (objekt, reference) a 3a (simulace) mohou začít souběžně.
