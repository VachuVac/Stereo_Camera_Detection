# Slovník

Pojmy projektu (poloha betonového bloku / pražce z kamer). Jen význam, ne implementace.

## Poloha bloku

**Detekce**:
Nalezení bloku a jeho hrubé polohy ve snímku bez jakékoli předchozí znalosti (bez předchozího snímku, desky nebo zadané polohy). Může skončit výsledkem „blok tu není“.
_Avoid_: hledání, inicializace

**Sledování**:
Hrubá poloha bloku odvozená z polohy v předchozím snímku. Když selže, nastupuje znovu detekce.
_Avoid_: tracking (v textu), predikce

**Fit**:
Zpřesnění polohy přesného modelu bloku na 3D body z kamer. Potřebuje start z detekce nebo sledování. Model se nemění, hledá se jen poloha (3 posuny, 3 natočení).
_Avoid_: registrace, zarovnání

**Souměrná poloha**:
Poloha otočená o 180°, kterou geometrie bloku nerozliší od původní. Obě se považují za správné.

**Falešná poloha**:
Výsledek, který tvrdí, že blok je nalezen, ale leží mimo toleranci od skutečné polohy. Horší než „blok tu není“.

**Ruční anotace**:
Poloha modelu určená z rohů bloku, které uživatel naklikal v obraze obou kamer. Reference nezávislá na 3D bodech.

## Vztahy

- **Detekce** nebo **Sledování** dá start, **Fit** z něj dá výslednou polohu.
- **Falešná poloha** se posuzuje modulo **Souměrná poloha**.
