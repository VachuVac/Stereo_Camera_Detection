# Beton snímání

Určení polohy betonového pražce (PKK13 W49) fitem 3D modelu na data z IR stereo kamer s projekcí náhodného vzoru. Experiment běží na dvou Intel RealSense D457 a betonovém testovacím objektu.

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

## Zařízení

| Zařízení | Úloha | Systém |
|---|---|---|
| Server FOTOGRAM-NODE1 | Zpracování, fit, simulace. Kamery připojené nejsou. Hlavní kopie dat. | Windows, `F:\beton_snimani` |
| Notebook | Snímání, kamery připojené přes USB 3. | Windows |
| Jetson Orin Nano | Případné pozdější snímací zařízení. | Linux |

## Prostředí

Na každém zařízení jednou:

```powershell
git clone <url repozitáře> beton_snimani
cd beton_snimani
conda env create -f environment.yml
conda activate beton
```

Po změně `environment.yml` (přijde s `git pull`):

```powershell
conda env update -f environment.yml --prune
```

## Synchronizace

**Kód a dokumentace přes git.** Ve VS Code: Source Control → Sync. Před prací pull, po práci commit a push. Data se do gitu nikdy necommitují, `.gitignore` je vylučuje.

**Data ručně** (zatím):
- Notebook → server: `captures/<měření>/` zkopírovat do `F:\beton_snimani\captures\`. Složky se nikdy nepřepisují, jen přidávají.
- Server → notebook: jen pokud to návod k úloze výslovně uvádí (např. kalibrační soubor).

## Rychlé příkazy (notebook s kamerou)

```powershell
conda activate beton
# dve pevne kamery, v tomto poradi (postup: docs/HANDOFF.md, oddil 4)
python tools/p1_viditelnost.py                     # 1. viditelnost vzoru a expozice
python tools/p2_kalibrace.py                       # 2. poloha kamer vuci sobe z desky ChArUco A3
python tools/p3_mereni.py                          # 3. mereni betonu: emitory AB, jen A, jen B

# jedna kamera a diagnostika
python tools/usb_diagnose.py                       # kamery viditelné a na USB 3?
python tools/check_camera.py                       # sériová čísla, FW, dostupné profily
python tools/ir_stream_test.py                     # IR L+P 60 s, ztracené snímky, kalibrace, první pár
python tools/capture_ir.py --preview               # IR náhled, ruční expozice, emitor, s = uložit
python tools/stream_usb3.py --mode dual-ir --snap  # IR levá + pravá, s = uložit
```
