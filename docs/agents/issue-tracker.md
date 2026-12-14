# Issue tracker: lokální Markdown

Issues a specifikace jsou soubory v `.scratch/` (v gitu, je to dokumentace).

## Konvence

- Jedna funkce = jedna složka: `.scratch/<feature-slug>/`
- Specifikace: `.scratch/<feature-slug>/spec.md`
- Úkoly: jeden soubor na úkol `.scratch/<feature-slug>/issues/<NN>-<slug>.md`, číslováno od `01`, nikdy jeden společný soubor
- Stav: řádek `Status:` nahoře v souboru (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`)
- Komentáře a historie se připisují na konec pod nadpis `## Comments`

## Když skill říká „publikovat do issue trackeru“

Vytvořit nový soubor v `.scratch/<feature-slug>/` (složku podle potřeby založit).

## Když skill říká „načíst úkol“

Přečíst soubor na zadané cestě. Uživatel obvykle dá cestu nebo číslo úkolu.

## Wayfinding (`/wayfinder`)

- **Mapa**: `.scratch/<effort>/map.md` (Notes / Decisions-so-far / Fog).
- **Úkol**: `.scratch/<effort>/issues/NN-<slug>.md`, řádek `Type:` (`research`/`prototype`/`grilling`/`task`), řádek `Status:` (`claimed`/`resolved`).
- **Blokování**: řádek `Blocked by: NN, NN`; úkol je odblokovaný, když jsou všechny uvedené `resolved`.
- **Claim**: nastavit `Status: claimed` a uložit před prací. **Resolve**: odpověď pod `## Answer`, `Status: resolved`, odkaz do Decisions-so-far v `map.md`.
