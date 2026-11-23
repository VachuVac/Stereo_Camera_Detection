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
