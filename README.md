Určení polohy objektu fitem 3D modelu na data z IR stereo kamer s projekcí náhodného vzoru. Experiment běží na dvou Intel RealSense D457.

## Kde co je

| Cesta | Obsah | Git |
|---|---|---|
| [docs/TASKS.md](docs/TASKS.md) | **Začni tady.** Aktuální úkoly. | ano |
| [docs/HANDOFF.md](docs/HANDOFF.md) | Předání mezi sezeními: stav, další krok, nástroje, data, pasti. | ano |
| [docs/SHRNUTI.md](docs/SHRNUTI.md) | Co zatím víme: závěry všech dosavadních měření. | ano |
| [docs/PLAN.md](docs/PLAN.md) | Celý plán experimentu (fáze 0–6, požadavky, rozpočet chyb). | ano |
| [docs/LOG.md](docs/LOG.md) | Deník: každé měření a rozhodnutí, nejnovější nahoře. | ano |
| [docs/DATA.md](docs/DATA.md) | Jak se ukládají snímky a metadata do `captures/`. | ano |
| [CONTEXT.md](CONTEXT.md) | Slovník pojmů projektu. | ano |
| [CLAUDE.md](CLAUDE.md) | Pravidla pro AI agenta. | ano |
| `environment.yml` | Conda prostředí, stejné na všech zařízeních. | ano |
| `tools/` | Spustitelné skripty: diagnostika kamer, živý náhled, sběr. | ano |
| `tools/experimental/` | Rozpracované zpracování: fit STL modelu, kontrast teček. | ano |
| `tools/legacy/` | Starší pokusy mimo plán (YOLO detekce, nahrávání .db3). | ano, bez modelů |
| `captures/` | Naměřená data, jedna složka na měření. | **ne** |
| `calib/` | Kalibrační soubory. | **ne** |
| `test_object/` | STL testovacího objektu a pražce W49, výkres W49. | **ne** |
| `media/` | Podklady: `ram.png` (model rámu nad linkou), video. | **ne** |
