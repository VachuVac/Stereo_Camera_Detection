# Pokyny pro agenta

Projekt: poloha betonového pražce z IR stereo snímků D457 fitem 3D modelu. Kontext a cíle jsou v [docs/PLAN.md](docs/PLAN.md), aktuální práce v [docs/TASKS.md](docs/TASKS.md).

## Na začátku sezení
1. Přečíst `docs/HANDOFF.md` (stav a další krok), `docs/SHRNUTI.md` (co víme), `docs/TASKS.md` (co se právě dělá) a horní záznamy `docs/LOG.md`.
2. `docs/PLAN.md` číst jen v části, které se úkol týká.

## Dva počítače
- **Notebook** u sestavy: kamery jsou připojené tady, jen snímání.
- **Server** (FOTOGRAM-NODE1, tento repozitář): zpracování, fit, simulace. Kamery k němu připojené nejsou.
- Kdykoli je potřeba něco udělat na notebooku nebo u sestavy, agent napíše přesný návod: co zkopírovat na notebook, co spustit, co zkopírovat zpět sem a kam.

## Role
- Kód píše a spouští agent. Fyzické změny sestavy (kamery, objekt, osvětlení) dělá uživatel; agent mu řekne přesně co nastavit.
- Před měřením navrhnout test: nastavení, počet opakování, očekávaný výsledek.
- Po měření výsledek porovnat s očekáváním, zapsat do `docs/LOG.md`, aktualizovat `docs/TASKS.md` a při změně závěru i `docs/SHRNUTI.md`.
- Nesrovnalosti hlásit hned, ne až v souhrnu.
- Změny plánu a přechod do další fáze schvaluje uživatel. Schválené rozhodnutí zapsat do tabulky v `docs/PLAN.md`, oddíl 8.

## Kód
- Python, OpenCV, pyrealsense2, numpy. Spouštět v conda prostředí `beton` ([environment.yml](environment.yml)). Nová závislost se přidává tam, ne jen `pip install`.
- Snímací skripty musí běžet i na Linuxu (možný přechod na Jetson). Jen `tools/usb_diagnose.py` je pro Windows.
- Do gitu jen kód a dokumentace, žádná data (viz `.gitignore`).
- Commity dělá agent po každé ucelené změně, zprávy česky. Push na GitHub (`main`) dělá také agent, když je na `main` něco k nasazení na notebook (uživatel 2026-12-14).
- V commitech ani v souborech žádné uvádění agenta jako autora nebo spoluautora (žádné `Co-Authored-By`, „Generated with“ apod.).
- Skripty v `tools/` jsou samostatně spustitelné, s docstringem nahoře (účel, příklady spuštění, klávesy) a `argparse`.
- Komentáře a výpisy v kódu česky **bez diakritiky** (konzole Windows), dokumentace v MD česky s diakritikou.
- Sdílená logika (načtení kalibrace, ukládání capture, triangulace) patří do jednoho modulu, ne kopírovat mezi skripty. Až vznikne, je to `tools/common.py`.
- `tools/legacy/` neupravovat, pokud o to uživatel nepožádá.

## Data
- Každé měření do `captures/<YYYYMMDD_HHMMSS>_<test>/` podle [docs/DATA.md](docs/DATA.md).
- Žádný výsledek bez dohledatelných dat: v LOG.md vždy odkaz na složku.
- Surová data se nikdy nepřepisují ani nemažou.
- Jednotky: mm a stupně ve výstupech, metry jen tam, kde je vrací SDK (a pak to napsat).

## Agent skills

### Issue tracker

Lokální Markdown v `.scratch/<feature>/`. Viz `docs/agents/issue-tracker.md`.

### Domain docs

Jeden kontext: slovník `CONTEXT.md`, rozhodnutí v `docs/PLAN.md` oddíl 8. Viz `docs/agents/domain.md`.
