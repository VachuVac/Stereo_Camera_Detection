# Rešerše: detekce a hrubá poloha bloku jako start pro ICP

Datum: 2026-12-14. Cíl: obecný detekční krok, který v živém obrazu dá hrubou polohu bloku (cca 20–40 mm, 10–15°), ze které point-to-plane ICP proti modelu `mesh_v2026` doladí polohu na ~mm / ~0,5°. Dnes start pochází z „hacků“ (ChArUco za blokem, rovina podlahy, pevný ořez) nebo z hrubé mřížky startů ICP kolem známé polohy.

Citace jsou v hranatých závorkách a odkazují na oddíl [Zdroje](#zdroje). Co jsem v primárním zdroji neověřil, je označeno **(neověřeno)**.

## Shrnutí a doporučení

- **Nejdřív zkusit čistě 3D klasiku bez učení**: odstranění podlahy (RANSAC rovina) → shlukování (DBSCAN / euklidovské) → PCA/OBB shluku → 2–4 hypotézy orientace (znaménka os; 180° symetrie je redukuje na polovinu) → ICP z každé hypotézy → výběr podle reziduí/fitness. Blok je výrazně protáhlý (744 × 152 × 103 mm), takže hlavní osa z PCA je stabilní i při částečném pohledu; posun těžiště o polovinu tloušťky (~50–75 mm) při pohledu jen na dvě stěny je největší chyba a měl by ho pokrýt právě ICP z několika startů. Vše už máme (numpy/Open3D, ICP), nic se netrénuje.
- **Pro detekční krok zvážit hustší hloubku než jen tečky.** 300–500 bodů stačí na ICP, ale normály a deskriptory (PPF, FPFH) jsou na tak řídkém a zašuměném mraku slabé. Hustou hloubku lze získat buď přímo z kamery (D400 počítá hloubku v kameře [34]), nebo offline z našich už nahraných rektifikovaných IR párů (např. OpenCV StereoSGBM; tečky projektoru dodají texturu [34]) – bez nového měření. Detekci dělat na husté hloubce, přesné doladění dál na tečkách.
- **Druhá cesta, pokud klasika selže v nepořádku (štěrk, kolejnice u W49): 2D segmentace v IR → body uvnitř masky → PCA/OBB → ICP.** Trénovací data si můžeme **vyrobit sami z vlastních záznamů**: na ~1000 snímcích máme polohy z ICP (ruční anotací zatím ověřené jen na 2 snímcích, ~3 mm), promítnutím modelu dostaneme masky zdarma. K tomu syntetika z modelu (BlenderProc, GPL-3.0 [32]). Detektor: YOLO-seg/OBB (rychlé, Jetson dobře podporovaný [16], ale licence AGPL-3.0 nebo placená Enterprise [15]) nebo Mask R-CNN v Detectron2 (Apache-2.0 [20]).
- **SAM / SAM2 (Apache-2.0 [18][19]) jako nástroj, ne jako detektor**: hodí se na poloautomatické značkování a na sledování masky ve videu (SAM2 propaguje masku snímek po snímku [18]); prompt může dát promítnutá poloha z předchozího snímku. Sám o sobě neví, co je „pražec“ – potřebuje prompt nebo klasifikaci (to řeší CNOS [10][11]).
- **PPF (Drost 2010) v OpenCV contrib [22][24]** je nejobecnější klasická 6D detekce z mraku (v BOP 2018 nejlepší skupina metod [14]); vyzkoušet jako alternativu k PCA, ale na husté hloubce. **Pozor na patenty MVTec** (EP 2385483, US 8830229) uvedené přímo v repozitáři [23] – pro průmyslové nasazení nutno právně posoudit.
- **CAD-based 6D „foundation“ modely (FoundationPose, MegaPose, GigaPose, SAM-6D) zatím ne jako první volba**: jsou trénované na RGB(-D), na monochromatickém IR nejsou ověřené, jsou těžké (GPU) a licence jsou často problém – FoundationPose je výslovně jen nekomerční [2], SAM-6D nemá v repozitáři žádnou licenci [8]. MegaPose (Apache-2.0 [5]) a GigaPose (MIT [7]) jsou licenčně čisté a mohou posloužit jako výzkumné srovnání.
- **Konkrétní další experiment (na nahraných datech, bez měření):** (1) změřit **povodí konvergence našeho ICP** – z referenčních poloh (fit ve 13 složkách série z 2026-12-11; ruční anotace zatím jen na 0° a −62°) startovat s náhodnou poruchou 0–80 mm a 0–30° a zjistit, kde úspěšnost klesne pod 95 %; tím se zpřesní požadavek na detekci (dnešní 20–40 mm / 10–15° je odhad). (2) Na stejných datech spustit pipeline „rovina → shluk → OBB → hypotézy → ICP“ jednou na tečkovém mraku a jednou na husté hloubce ze SGBM; metrika: podíl snímků, kde výsledek leží do 5 mm a 1° od reference (modulo 180°), a čas na snímek. Očekávání: na scéně s podlahou úspěšnost > 90 % na husté hloubce; na tečkách nižší, hlavně kvůli shlukování a odhadu rotace kolem dlouhé osy.
- **Dlouhodobě** (živé video): detekci spouštět jen při startu a ztrátě; mezi snímky inicializovat ICP polohou z předchozího snímku (tracking). Tak to dělá i Isaac ROS FoundationPose (odhad + tracking + selektor, který při ztrátě vrací k odhadu) [4].

## Tabulka srovnání metod

| Metoda | Vstup | Data / trénink | Hrubá přesnost a robustnost (pro nás) | Rychlost | Licence | Vhodnost |
|---|---|---|---|---|---|---|
| Rovina + shluk + PCA/OBB + multi-start ICP | 3D mrak (tečky nebo hustá hloubka) | žádný | dobrá, pokud jde blok oddělit od pozadí; slabé v hustém nepořádku | ms–desítky ms (odhad) | vlastní kód, Open3D MIT [28] | **1. volba** |
| PPF (Drost) – OpenCV `ppf_match_3d` | mrak s normálami (Nx6) [24] | jen model | obecná 6D detekce i v nepořádku [14][26]; řídký mrak = špatné normály | desetiny s až s (neověřeno pro naše data) | BSD-like OpenCV + **patenty MVTec** [23] | 2.–3. volba, na husté hloubce |
| RANSAC + FPFH (Open3D) / FGR | mrak + FPFH | jen model | rovné stěny dávají málo rozlišující FPFH; na 300–500 bodech nejisté | ~0,1 s v ukázce Open3D [27] | MIT [28] | zkusit levně jako srovnání |
| TEASER++ | korespondence (např. z FPFH) | jen model | robustní i při > 99 % chybných korespondencí [30], ale kvalita závisí na deskriptoru | ms (podle článku) [30] | MIT [29] | jen jako náhrada RANSAC kroku |
| Super4PCS / OpenGR | dva mraky | žádný | globální registrace bez startu; Super4PCS už neudržován [31] | neověřeno | neověřeno | nízká |
| YOLO-seg / OBB (Ultralytics) | 2D IR snímek | ~stovky až tisíce označených snímků (samoznačení z ICP + syntetika) | robustní v nepořádku po dotrénování; mění se s prostředím | jednotky ms na Jetson Orin (TensorRT) [16] | AGPL-3.0 / Enterprise [15] | **2. volba** (2D → 3D hybrid) |
| Mask R-CNN (Detectron2) | 2D snímek | jako YOLO | podobně, maska přesnější, pomalejší (neověřeno) | pomalejší než YOLO (neověřeno) | Apache-2.0 [20] | alternativa k YOLO kvůli licenci |
| SAM / SAM2 | 2D + prompt (bod/box) | žádný | výborná maska, ale bez sémantiky; SAM2 sleduje masku ve videu [18] | 39–91 FPS na A100 (podle velikosti) [18]; Jetson neověřeno | Apache-2.0 [18][19] | pomocník: značkování, tracking masky |
| CNOS | RGB + CAD | žádný (templaty renderem) | 2D segmentace neznámých objektů z CAD, SOTA v BOP 2023 [11] | neuvedeno [10] | MIT [10] | výzkumně; IR neověřeno |
| LINE-2D / LINEMOD (OpenCV `linemod`) | gradienty (+ normály z hloubky) [21] | templaty renderované z modelu | rychlé, ale citlivé na slabé hrany betonu a na měřítko; mnoho templatů pro 6D | rychlé (neověřeno pro nás) | OpenCV contrib [21] | nízká až střední |
| Chamfer / hranové párování, render-and-compare | IR hrany + render modelu | žádný | hrany betonu v IR jsou slabé; náš pokus s polohou z hran byl vyřazen (viz LOG) | závisí na počtu hypotéz | vlastní kód | jen jako doplněk |
| FoundationPose | RGB-D + maska + CAD [4] | žádný (předtrénováno) | SOTA pro neznámé objekty [3]; IR neověřeno | těžké; tracking rychlejší než odhad [4]; Jetson Thor zmíněn [4] | **jen nekomerčně** [2] | jen výzkumné srovnání |
| MegaPose | RGB (+ volitelně hloubka) + bbox + CAD [5] | žádný | render-and-compare, coarse + refiner [6]; IR neověřeno | neuvedeno [5]; spíše s (neověřeno) | Apache-2.0 [5] | výzkumně, licenčně OK |
| GigaPose | RGB + CAD, detekce z CNOS [7] | žádný | neověřeno | „Fast“ v názvu, čísla neuvedena [7] | MIT [7] | výzkumně |
| SAM-6D | RGB-D + CAD [8][9] | žádný | SOTA BOP 2023 pro neznámé objekty [9] | neuvedeno [8] | **bez licence** v repozitáři [8] | ne pro průmysl |
| CosyPose | RGB + CAD, trénink na konkrétní objekt | ano (syntetika) | neověřeno | neověřeno | neověřeno | nízká (překonáno MegaPose) |

## 1. 2D detekce a segmentace v IR snímcích

**Princip pro nás:** 2D detektor nedává 6D polohu, ale dává oblast (box, maska), ze které vybereme 3D body (tečky nebo hustou hloubku). To odstraní podlahu a nepořádek bez scénových pravidel. Úloha je jednodušší než obecná 6D detekce: jeden objekt, jedna třída.

- **YOLO (Ultralytics)** – úlohy detect/segment/OBB; OBB vrací otočený obdélník `xywhr` a 4 rohy [17], což je pro protáhlý pražec přirozené (úhel hlavní osy v obraze). Export do TensorRT a podpora Jetson Orin (JetPack 5–7) je zdokumentovaná; YOLO26n na Orin Nano Super ~4,6 ms FP16 bez pre/post-processingu [16]. **Licence AGPL-3.0, pro produkci Enterprise licence** [15] – pro průmyslové nasazení zásadní. Monochromatický vstup lze řešit replikací kanálu do 3 (běžná praxe, neověřeno v dokumentaci).
- **Mask R-CNN** – dostupný v Detectron2 pod Apache-2.0 [20]; licenčně bezpečnější, v praxi pomalejší a hůř nasaditelný na Jetson (neověřeno).
- **SAM / SAM2** – promptovatelná segmentace, Apache-2.0 [18][19]. SAM2.1 tiny 38,9 M parametrů, 91 FPS na A100; large 224 M, 39,5 FPS [18]. Umí propagovat masku ve videu (`propagate_in_video`) [18]. Pro nás: (a) nástroj na rychlé značkování trénovacích dat, (b) sledování masky v živém obraze s promptem z předchozí polohy. Na Jetsonu výkon neověřen.
- **CNOS** – SAM/FastSAM návrhy + DINOv2 deskriptory porovnané s rendery CAD modelu; segmentuje neznámé objekty bez tréninku, +19,8 % AP v BOP [11], MIT [10]. Zajímavé jako „detektor bez tréninku“, ale DINOv2 je trénovaný na RGB fotkách; na bezbarvém betonu v IR s tečkami projektoru je výsledek nejistý (neověřeno). BOP 2024 uvádí, že 2D detekce neznámých objektů je stále hlavní úzké hrdlo (~35 % za metodami trénovanými na objekt) [13] – argument pro vlastní dotrénovaný detektor.
- **LINE-2D / LINEMOD** – v OpenCV contrib (`cv::linemod::getDefaultLINE` gradienty, `getDefaultLINEMOD` gradienty + normály z hloubky; výchozí parametry pro VGA) [21]. Templaty lze renderovat z modelu. Riziko: slabé hrany betonu v IR, tečky projektoru vytvářejí falešné gradienty, 6D pokrytí vyžaduje tisíce templatů.
- **Chamfer / hrany / render-and-compare** – v projektu už jsme polohu z hran v obraze zkoušeli a vyřadili (commit „poloha z hran vyrazena“); jako hlavní detekci nedoporučuji, maximálně jako skóre pro výběr mezi hypotézami.

**Data:** Reálná trénovací data máme prakticky zdarma: polohy z ICP na ~1000 snímcích, ověřené ruční anotací, promítnout model do obou kamer → masky a OBB. Riziko: všechna data z jedné scény (podlaha, osvětlení) → přeučení. Doplnit syntetikou (BlenderProc umí RGB, stereo, hloubku, segmentaci a zápis ve formátu BOP/COCO [32]; IR a vzor projektoru výslovně neuvádí – nutno simulovat vlastní texturou/šumem, neověřeno).

## 2. CAD-based 6D estimátory pro nové objekty

Stav podle BOP: v roce 2018 vedly metody založené na PPF [14]; v roce 2024 je nejlepší metoda pro neznámé objekty (FreeZeV2.1) jen 4 % za nejlepší metodou pro známé objekty, ale trvá 24,9 s/snímek; Co-op 0,8 s/snímek [13]. Úlohy BOP 2024 zahrnují 6D lokalizaci (identita objektu dána) a 6D detekci [12]. Symetrie se v BOP řeší metrikami (MSSD, MSPD) a symetriemi v `models_info` (bop_toolkit má vizualizaci symetrií [33]; formát polí v README neověřen).

- **FoundationPose** [1][3]: model-based i model-free, bez dotrénování na nový objekt. Isaac ROS verze bere hloubku, segmentační masku, rektifikovaný barevný snímek a kalibraci; odhad je výpočetně drahý, tracking výrazně rychlejší; doporučeno GPU ≥ 8 GB, FP32 kvůli ztrátě přesnosti ve FP16 [4]. Licence NVIDIA Source Code License: „only may be used … non-commercially“, tj. výzkum/evaluace [2]. Pro průmysl tedy jen po dohodě s NVIDIA.
- **MegaPose** [5][6]: RGB + intrinsika + mesh (v mm) + bbox, hloubka volitelná; coarse síť klasifikuje rendery, refiner render-and-compare; trénováno jen na syntetice [6]. Apache-2.0 [5]. Potřebuje bbox → kombinace s naším 2D detektorem. Rychlost v README neuvedena.
- **GigaPose** [7]: RGB + CAD, detekce z CNOS, MIT. Hloubku nepoužívá.
- **SAM-6D** [8][9]: RGB-D + CAD, ISM (na SAM/FastSAM) + PEM (párování bodů). Repozitář nemá soubor s licencí [8] → bez výslovného svolení nepoužitelné průmyslově.
- **CosyPose**: vyžaduje trénink na konkrétní objekty; dnes překonán metodami výše (neověřeno v primárním zdroji).

**Pro nás:** všechny jsou trénované na barevných fotkách; náš vstup je Y8 IR s tečkami projektoru (lze vypnout projektor, ale pak nemáme tečky pro hloubku). Přenos na IR je neověřený a hlavní riziko. Hmotnost modelů a GPU nároky (FoundationPose ~7 GB při FP32 [4]) jsou na hraně Jetsonu Orin. Doporučení: nanejvýš jednorázový výzkumný test (MegaPose nebo FoundationPose na serveru) na 13 statických snímcích; do produkční cesty ne.

## 3. Přístupy na 3D mračnu bodů

**Specifika našeho mraku:** 300–500 bodů na blok z jedné kamery, po sloučení obou kamer zhruba dvojnásobek; šum v hloubce roste s kvadrátem vzdálenosti (obecná vlastnost stereo triangulace, viz vztah hloubka–disparita [34]). Normály odhadnuté z tak řídkých bodů jsou nespolehlivé, což oslabuje PPF i FPFH.

- **Segmentace + PCA/OBB:** RANSAC rovina podlahy, DBSCAN, PCA. Pro kvádr s poměrem stran ~7 : 1,5 : 1 je hlavní osa jednoznačná; rotace kolem ní (poměr 152 : 103) je slabší, při pohledu jen na 2 stěny může být chybná až o desítky stupňů – proto více hypotéz (otočení kolem dlouhé osy o 0/90/180/270°, 180° symetrie z nich ponechá podstatné) a výběr po ICP. Riziko: u W49 v koleji není podlaha rovina (štěrk), shluk se slije s kolejnicemi/štěrkem → zde pomůže 2D maska (oddíl 4).
- **PPF – Drost et al. 2010** [25]: globální model ze všech párů orientovaných bodů, hlasování podobné Houghově transformaci. Hinterstoisser et al. 2016 ukázali, že PPF je citlivé na šum a nepořádek a navrhli lepší vzorkování a hlasování [26]. OpenCV `PPF3DDetector(relativeSamplingStep, relativeDistanceStep, numAngles)`, model jako Nx6 body + normály, pro velmi zašuměné scény doporučuje `numAngles` 20–25 [24]. Patentová poznámka MVTec v repozitáři [23]. Na 300–500 bodech očekávám nízkou spolehlivost (neověřeno); na husté hloubce realistické.
- **RANSAC + FPFH / FGR (Open3D)** [27]: voxelizace, normály (2× voxel), FPFH (5× voxel), RANSAC s kontrolami délky hran a normál, pak ICP; ukázka ~0,11 s (RANSAC) a ~0,13 s (FGR) [27]. Pro kvádr s rovnými stěnami jsou FPFH málo rozlišující (body na stěně vypadají stejně), rozhodují hrany a rohy, kterých je v řídkém mraku málo.
- **TEASER++** [29][30]: certifikovatelná registrace robustní i k > 99 % chybných korespondencí, běží v ms [30]; MIT [29]. Řeší jen krok „korespondence → poloha“, kvalitu korespondencí nezlepší.
- **Super4PCS** [31]: globální registrace bez startu, neudržovaná (nahrazena OpenGR); licenci jsem neověřil.

## 4. Hybrid: 2D maska → 3D body → hrubá poloha → ICP

Navržený tok pro produkční verzi:

1. IR levý snímek obou kamer → 2D detektor (YOLO-seg/OBB nebo Mask R-CNN), případně SAM2 tracking masky mezi detekcemi.
2. Tečky (případně hustá hloubka) uvnitř masky (s okrajem ~10 px) → 3D body bloku; sloučení obou kamer přes extrinsiku ChArUco.
3. Hrubá poloha: PCA/OBB na bodech v masce; u OBB z 2D lze přímo vzít úhel hlavní osy v obraze a zpětně ho promítnout jako kontrolu. Alternativně PPF jen na bodech v masce (méně nepořádku → méně falešných hlasů).
4. 2–4 hypotézy podle symetrie → ICP → výběr podle reziduí; poloha se vrací modulo 180° (symetrie přijata).
5. Kontrola: promítnutí modelu zpět do obou IR snímků a IoU s maskou; při nízké shodě znovu detekce.

IR hrany a rohy v detekované oblasti lze použít jen jako doplňkové skóre (náš dřívější pokus s polohou z hran nebyl přesný). Výhoda hybridu: obecnost (bez podlahy, ořezu, desky), robustnost k nepořádku, trénovací data získáme samoznačením.

## Rizika a otevřené otázky

- **Skutečné povodí konvergence ICP neznáme** – požadavek 20–40 mm / 10–15° je odhad. Měřit jako první (viz doporučení).
- **Doménový posun 2D detektoru**: data jen z jedné scény; při přechodu na W49 ve štěrku nutné nové snímky. Syntetika IR s tečkami projektoru není ze standardních nástrojů hotová [32].
- **Licence**: Ultralytics AGPL-3.0 / Enterprise [15], FoundationPose nekomerční [2], SAM-6D bez licence [8], PPF patenty MVTec [23] (platnost a územní rozsah neověřeny). Bezpečné: OpenCV jádro, Open3D MIT [28], TEASER++ MIT [29], Detectron2 Apache-2.0 [20], SAM2 Apache-2.0 [18], MegaPose Apache-2.0 [5], GigaPose/CNOS MIT [7][10]. BlenderProc je GPL-3.0 [32] – jen nástroj pro generování dat, do produktu se nelinkuje.
- **Řídký mrak**: zda 300–500 bodů stačí pro PCA/PPF v nepořádku; hustá hloubka (kamera nebo SGBM z nahraných párů) je pravděpodobně nutná pro detekci, ne pro přesnost.
- **Rotace kolem dlouhé osy** při pohledu jen na 2 stěny: ověřit, kolik hypotéz je potřeba.
- **Jetson**: YOLO dobře podložené [16]; SAM2, FoundationPose, MegaPose na Orinu neověřené (Isaac ROS dokumentace zmiňuje Thor a GPU ≥ 8 GB [4]).
- **Monochromatický IR s tečkami** pro sítě trénované na RGB: neověřeno u všech zmíněných předtrénovaných modelů.

## Zdroje

1. FoundationPose, repozitář: https://github.com/NVlabs/FoundationPose
2. FoundationPose, LICENSE (NVIDIA Source Code License, nekomerční): https://raw.githubusercontent.com/NVlabs/FoundationPose/main/LICENSE
3. Wen et al., FoundationPose, arXiv 2312.08344: https://arxiv.org/abs/2312.08344
4. Isaac ROS FoundationPose, dokumentace: https://nvidia-isaac-ros.github.io/repositories_and_packages/isaac_ros_pose_estimation/isaac_ros_foundationpose/index.html
5. MegaPose, repozitář: https://github.com/megapose6d/megapose6d
6. Labbé et al., MegaPose, arXiv 2212.06870: https://arxiv.org/abs/2212.06870
7. GigaPose, repozitář: https://github.com/nv-nguyen/gigapose
8. SAM-6D, repozitář: https://github.com/JiehongLin/SAM-6D
9. Lin et al., SAM-6D, arXiv 2311.15707: https://arxiv.org/abs/2311.15707
10. CNOS, repozitář: https://github.com/nv-nguyen/cnos
11. Nguyen et al., CNOS, arXiv 2307.11067: https://arxiv.org/abs/2307.11067
12. BOP Challenge 2024: https://bop.felk.cvut.cz/challenges/bop-challenge-2024/
13. Nguyen et al., BOP Challenge 2024 report, arXiv 2504.02812: https://arxiv.org/abs/2504.02812
14. Hodaň et al., BOP: Benchmark for 6D Object Pose Estimation (2018), arXiv 1808.08319: https://arxiv.org/abs/1808.08319
15. Ultralytics, repozitář a licence: https://github.com/ultralytics/ultralytics
16. Ultralytics, NVIDIA Jetson guide: https://docs.ultralytics.com/guides/nvidia-jetson/
17. Ultralytics, OBB: https://docs.ultralytics.com/tasks/obb/
18. SAM 2, repozitář: https://github.com/facebookresearch/sam2
19. Segment Anything, repozitář: https://github.com/facebookresearch/segment-anything
20. Detectron2, repozitář: https://github.com/facebookresearch/detectron2
21. OpenCV, `cv::linemod`: https://docs.opencv.org/4.x/d7/d7a/linemod_8hpp.html
22. OpenCV contrib, surface_matching: https://github.com/opencv/opencv_contrib/tree/4.x/modules/surface_matching
23. OpenCV contrib, surface_matching PATENTS.txt: https://raw.githubusercontent.com/opencv/opencv_contrib/4.x/modules/surface_matching/PATENTS.txt
24. OpenCV contrib, `ppf_match_3d.hpp`: https://raw.githubusercontent.com/opencv/opencv_contrib/4.x/modules/surface_matching/include/opencv2/surface_matching/ppf_match_3d.hpp
25. Drost et al., Model Globally, Match Locally, CVPR 2010: https://cvg.cit.tum.de/_media/teaching/ss2019/seminar_3dcv/material/drost2010cvpr.pdf
26. Hinterstoisser et al., Going Further with Point Pair Features, arXiv 1711.04061: https://arxiv.org/abs/1711.04061
27. Open3D, Global registration: https://www.open3d.org/docs/release/tutorial/pipelines/global_registration.html
28. Open3D, repozitář (MIT): https://github.com/isl-org/Open3D
29. TEASER++, repozitář: https://github.com/MIT-SPARK/TEASER-plusplus
30. Yang et al., TEASER, arXiv 2001.07715: https://arxiv.org/abs/2001.07715
31. Super4PCS, repozitář: https://github.com/nmellado/Super4PCS
32. BlenderProc, repozitář: https://github.com/DLR-RM/BlenderProc
33. BOP toolkit: https://github.com/thodan/bop_toolkit
34. Intel RealSense, Depth from Stereo: https://github.com/IntelRealSense/librealsense/blob/master/doc/depth-from-stereo.md
