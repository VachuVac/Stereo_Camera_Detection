# Beton snímání

Určení polohy betonového pražce fitem 3D modelu na data z IR stereo kamer s projekcí náhodného vzoru.

## Language

**Vzor projektoru**:
Náhodné IR tečky promítané emitorem (projektorem), které dávají texturu pro stereo párování.
_Avoid_: pattern, textura, tečky

**Kalibrační deska**:
Tuhá deska s natištěným ChArUco vzorem pro kalibraci kamer.
_Avoid_: pattern, šachovnice, tabule

**Referenční značka**:
Kruhový terč nalepený na testovacím objektu, jehož poloha se počítá z fitu a slouží ke kontrole přesnosti. Do fitu se nepoužívá.
_Avoid_: marker, terč, pattern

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

**Okamžik**:
Jeden současný pár snímků kamer A a B a 3D tečky z nich (každá kamera ve svých souřadnicích), s časy a posunem kamer. Lokalizátor zpracuje jeden okamžik na jedno volání.
_Avoid_: frame, snímek (když jde o obě kamery)

**Posun kamer**:
Časový rozdíl expozice kamery B proti A v ms, zabalený na periodu snímkování (±16,7 ms při 30 FPS). Kamery nejsou hardwarově synchronizované; posun se po spuštění nastaví restartem kamery B a pomalu ujíždí.
_Avoid_: offset, zpoždění, sync

## Relationships

- **Detekce** nebo **Sledování** dá start, **Fit** z něj dá výslednou polohu.
- **Falešná poloha** se posuzuje modulo **Souměrná poloha**.
