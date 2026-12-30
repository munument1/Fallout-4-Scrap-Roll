# Scrap Roll • GPT ImageGen (built-in), 2026-12-28

## roll_d.png

Use case: photorealistic-natural. Asset type: 3D game PBR diffuse albedo atlas for a playful recovered 1950s magnetic sweeper and its pilot's suit. Square 1:1 full bleed, flat orthographic, exact 2 x 2 equal quadrants touching at the midpoint with zero margin, seams or borders between samples, no illumination or shadows, just the material color. Upper left quadrant: saturated golden tangerine safety orange vintage stove enamel on steel, tiny chips and scattered hairline scratches. Upper right: warm buttermilk ivory appliance enamel, sparse tiny specks where the steel is exposed, very gently aged. Lower left: dark petrol blue reflective helmet visor with subtle fine abrasion, very low contrast uniform blue-black base, no reflections or highlights baked in. Lower right: saturated bright vermilion red lacquered paint on aged steel, tiny black flecks and nicks. Each individual quadrant is its own uninterrupted, evenly worn seamless tiling swatch about 45cm square. High-frequency detail, rich but restrained weathering. No labels, text, stripes, seams, rivets, inset plates, borders, frames, diagrams, scene, objects, spheres, patterns or extra elements.

## roll_n.png — reference: roll_d.png

Use case: precise-object-edit. Input is the edit target, a square four-material albedo atlas. Convert the entire reference to a matching tangent space DirectX NORMAL MAP for a game. Maintain exact pixel registration of every single tiny chip and abrasion, scratch paths, exact quadrant dimensions and crop. Flat neutral RGB 128,128,255 periwinkle blue for undamaged enamel or visor in all quadrants, very fine shallow blue-violet dents on chipped edges, restrained tiny cyan/pink directional normal contrast on scratches only. The four quadrants are physically level, no seam relief, no lettering, no albedo or shading or added shapes. Entire image must be tangent normals. No divider lines.

## roll_s.png — reference: roll_d.png

Use case: precise-object-edit. Input is the edit target, a square four-material game albedo atlas. Deliver just its corresponding Fallout-style two channel material response texture for a PBR game, one image, no legends. Keep exactly registered coordinates of all the tiny wear, nicks and scratches in reference. RED channel = specular level, GREEN channel = smoothness, blue always zero. Target flat olive/chartreuse for the smooth enamel in the top left (R 94 G 169), top right (R 85 G 152), bottom right (R 93 G 165), with tiny warmer lighter yellow areas on chipped exposed steel and darker thin grooves on the same scratches. The bottom left glossy visor should be lime yellow-green (R 125 G 205). Worn areas less smooth. No contour lighting, no lines between quadrants, no text, no new marks. It should look like four edge-to-edge swatches of different olive yellow greens, no blue whatsoever.

## Reused teal, steel and rubber tiles from commonwealth-gym/art/source

# 재질 원화

2026-12-27 · 내장 GPT ImageGen. 색상 원화를 먼저 제작하고 같은 원화를 입력으로 각 맵을 별도 생성했다. 네 구역은 청록 법랑, 적갈색 비닐, 고무 발판, 브러시드 스틸 순서다. 제작 단계는 원본 보존, 경계 정렬, 반복 경계 처리, 채널 분리, DDS 압축과 밉맵 생성이다.

## 색상 · gym_d.png

A square high-resolution 2 by 2 game PBR texture atlas, four equal squares cut precisely at the horizontal and vertical center, full bleed with NO seams/dividers at the quadrants. Each quadrant fills all its edges with just its own seamless material sample. Render only a flat orthographic diffuse albedo sheet, zero shadows, no vignetting or ambient occlusion, no scene, no lettering. These are authentic post-war salvage gym materials, lovingly maintained but well used. Realistic restrained fine surface detail. TOP LEFT: a continuous field of dark muted 1950s swimming-pool teal blue-green enamel on steel with scattered tiny paint chips of dark umber, a few thin dry scratches, diffuse field, no grooves. TOP RIGHT: an uninterrupted deep oxblood red upholstered vinyl pad fabric with slightly worn reddish edges of the fine alligator grain and a few thin short scuffs, no edges, no piping, no buttons. BOTTOM LEFT: charcoal black gym mat rubber sheet with very fine staggered molded small diamond grip repeat, some tiny grey dust flecks and faint tread wear, straight edges of the raised diamonds. BOTTOM RIGHT: medium pewter silvery brushed steel with fine parallel horizontal scratches, partly dark oxidized, no strong markings. Each square shows an area about 50 cm by 50 cm. Each texture needs a consistent brightness with its own opposite edges matching seamlessly for repeated UV tiling, no directional lighting, no borders or frames, no graphics, no lettering.

원본 생성 파일 `exec-1952b4c9-6e03-4151-b9b5-627f1378174c.png`

## 노말 · gym_n.png

Edit this exact square diffuse atlas into its pixel-registered TANGENT SPACE NORMAL TEXTURE. Use the original image as the only source of surface information. This is technical texture data. Replace albedo with a standard predominantly flat periwinkle blue normal map (neutral flat RGB 128,128,255). DirectX convention X red and Y negative green. Preserve every original position, all four original quadrant boundaries exactly, and each scratch, chip, leather pore, steel grain line, tread, spacing and scale exactly, sharpen very fine relief. Top left subtle peeled paint depressions on flat enamel, top right fine leather creases, bottom left regular slightly raised diamond tread with distinct directional pink and cyan slopes, bottom right very fine horizontal brushed steel grain. NO diffuse color, NO lighting, NO lettering, NO borders, NO extra details, NO changes to geometry or cropping or shifting. Square image, same framing as input.

원본 생성 파일 `exec-ae2a5488-9b22-4757-be59-fbe2ef92223a.png`

## 스페큘러 · gym_s.png

Convert this exact four-quadrant square albedo texture atlas to a pixel-aligned two-channel packed PBR specular texture for game use. Keep all quadrant edges, every fleck, pore, steel grain, scratch and diamond in its original position and at its exact scale. Color output must encode specular intensity in red, glossiness in green, always zero blue. It should look like an olive / yellow / yellow-green and black specular map. Top left painted enamel medium specular with higher gloss in yellow-green (approx 88,143,0), dark matte rust pits at each chip, top right worn vinyl semi matte dark olive (approx 58,88,0) with slightly brighter spots from worn grain; bottom left matte black rubber (approx 25,37,0), slightly brighter raised diamond ridges, bottom right brighter more reflective shiny steel yellow (approx 168,172,0) with dark dulled scratches. Preserve exact surface features, no colors of the original, no lighting, gradients, highlights, no letters, no borders, no captions, no added shapes. Output only one square specular map in the composition of the source.

원본 생성 파일 `exec-5595a380-5a7e-4844-b1f0-e05e7b57324e.png`


## junk_d.png

Use case: photorealistic-natural. Asset type: wide rectangular game PBR diffuse albedo map, 2:1 equirectangular tiling surface skin for a GIANT salvage ball, NOT a picture of a ball. Fill the ENTIRE image right up to all four edges with tightly compressed overlapping vintage 1950s junkyard objects, seen orthographically straight down into an industrial car crusher full to the brim. Dense irresistible visual detail with large clearly recognizable silhouettes approximately ten to twelve items across. Include old electric desk fans, retro turquoise and orange painted toy trucks, crushed tin cans, white enamel coffee cups, steel springs, cream rotary telephones, red toolboxes, dog-eared toasters, old radios, chair bottoms, gears, wooden crates, steering wheels, coils and rusty wheels tightly interlocked. Several small surprising objects between them. A playful disordered riot of stuff, readable mid-century industrial shapes, pocket shadows in the crevices, a few bright scarlet, ivory, petrol teal and burnt orange accents among rusty iron and silver. Even diffuse illumination, no directional light, no floor or sky or scene, no bare patches. Make a horizontally seamless repeat. No perspective receding in space, no frame or border, no rim or horizon, no center subject, no sphere, no humans, no animals, no logos, no writing, no brand or numbers. Just a seamless edge-to-edge realistic texture ready to wrap a ball.


## junk_n.png

Use case: precise-object-edit. Input is the exact edit target, a densely packed vintage scrap heap game albedo atlas. Change to a real DIRECTX tangent space NORMAL MAP for the same surface. Preserve the exact 2:1 wide aspect ratio and all object positions, scale, projections, cropping, count, edges, seams and small details down to the fan grilles, jar rims, teeth, wheels and telephone dials. Render compressed junk as a deeply embossed bas-relief in periwinkle blue normals, (128,128,255) on flat areas, cyan and pink normal gradients along curved objects indicating height and dents, no albedo, no base color leakage, no purple-tinted photograph, no lighting or black occlusion shadows. No new objects or text. Output solely corresponding game-ready normal map with crisp accurate edges.


## junk_s.png

Use case: precise-object-edit. Input is the edit target, the exact wide game texture of dense vintage scrap objects. Output only the registered game PBR texture for specularity and smoothness, exact same 2:1 wide aspect ratio and exactly matching positions and dimensions of every object, angle and detail. True two channel map with black blue channel. RED is specular intensity, GREEN is smoothness. Brushed steel and rusty steel are yellow ochre and olive, shiny enamel is light chartreuse green, ceramic and glass green, wood dark dull brown, space in crevices almost black. No blue, no whites or original colors or directional lighting. Respect materials. No invented shapes or labels, no legends, no margins, unchanged framing.


## yard_d.png

Use case: photorealistic-natural. Asset type: wide 2:1 rectangular game PBR diffuse albedo texture map of a densely crushed mass of old retro objects. Fill every pixel edge to edge, exact direct orthographic overhead view straight down at a flat mass of interlocked found objects wedged tightly into a chaotic jumble, all rotated in wildly different directions and lying on their sides, as if crushed and densely stuck together into a textured surface. About 9 distinct large items across, many smaller pieces in cracks. Clear silhouettes, gritty worn 1950s American postwar industrial style. Horizontal seamless tile. Uniform diffuse lighting, no directional illumination. Strong small crevice shadows. NO text, writing, logos, labels, numbers, people, recognizable characters, margins, ground background, wall in background, sky, horizon, perspective, globe or ball. This is flat FULL-BLEED texture artwork to wrap a 3D shape. Main subject: recognizable street and household furniture pile including retro cream fridges, orange lounge chairs, teal parking meters, bent public mailboxes, rickety wooden benches, grubby trash cans, a turquoise bicycle on its side, boxes, a cracked porcelain tub, battered filing cabinets, old red metal vending machines, folded lawn chairs, small tools and broken legs sticking between. About 65 percent bright colored objects with charcoal blue, worn cyan, muted mint, cream and lipstick red among rusty wood and faded steel. Every last gap is filled with objects.


## yard_n.png

Use case: precise-object-edit. Input is the exact edit target, a densely packed vintage scrap heap game albedo atlas. Change to a real DIRECTX tangent space NORMAL MAP for the same surface. Preserve the exact 2:1 wide aspect ratio and all object positions, scale, projections, cropping, count, edges, seams and small details down to the chair legs, bicycle spokes, refrigerator doors, vents and locker drawers. Render compressed junk as a deeply embossed bas-relief in periwinkle blue normals, (128,128,255) on flat areas, cyan and pink normal gradients along curved objects indicating height and dents, no albedo, no base color leakage, no purple-tinted photograph, no lighting or black occlusion shadows. No new objects or text. Output solely corresponding game-ready normal map with crisp accurate edges.


## yard_s.png

Use case: precise-object-edit. Input is the edit target, the exact wide game texture of dense vintage scrap objects. Output only the registered game PBR texture for specularity and smoothness, exact same 2:1 wide aspect ratio and exactly matching positions and dimensions of every object, angle and detail. True two channel map with black blue channel. RED is specular intensity, GREEN is smoothness. Brushed steel and rusty steel are yellow ochre and olive, shiny enamel is light chartreuse green, ceramic and glass green, wood dark dull brown, space in crevices almost black. No blue, no whites or original colors or directional lighting. Respect materials. No invented shapes or labels, no legends, no margins, unchanged framing.


## block_d.png

Use case: photorealistic-natural. Asset type: wide 2:1 rectangular game PBR diffuse albedo texture map of a densely crushed mass of old retro objects. Fill every pixel edge to edge, exact direct orthographic overhead view straight down at a flat mass of interlocked found objects wedged tightly into a chaotic jumble, all rotated in wildly different directions and lying on their sides, as if crushed and densely stuck together into a textured surface. About 9 distinct large items across, many smaller pieces in cracks. Clear silhouettes, gritty worn 1950s American postwar industrial style. Horizontal seamless tile. Uniform diffuse lighting, no directional illumination. Strong small crevice shadows. NO text, writing, logos, labels, numbers, people, recognizable characters, margins, ground background, wall in background, sky, horizon, perspective, globe or ball. This is flat FULL-BLEED texture artwork to wrap a 3D shape. Main subject: tightly interwoven ripped-up pieces of ROAD AND URBAN LAND. Irregular islands of cracked dark gray asphalt with yellow double lines, broken concrete sidewalks, crumbled red brick and earth with patches of dried olive grass, manhole covers, shattered curb stones with exposed bent rebar, guard rails, toppled power poles, street lamps and bent utility pipes. Include unmistakable half-buried 1950s orange and mint green wreck cars and two small collapsed red-roof house fragments for scale. Each tile points in different directions, a densely packed debris field full of interesting micro details between the large objects, building rubble, colorful car doors and crushed signs with absolutely no letters. Rich varied muted sepia brown, oxide reds, blue grey, white, yellow, green. NO aerial map, just wreckage.


## block_n.png

Use case: precise-object-edit. Input is the exact edit target, a densely packed vintage scrap heap game albedo atlas. Change to a real DIRECTX tangent space NORMAL MAP for the same surface. Preserve the exact 2:1 wide aspect ratio and all object positions, scale, projections, cropping, count, edges, seams and small details down to the car fragments, collapsed roofs, cracked asphalt, brick edges and exposed pipes. Render compressed junk as a deeply embossed bas-relief in periwinkle blue normals, (128,128,255) on flat areas, cyan and pink normal gradients along curved objects indicating height and dents, no albedo, no base color leakage, no purple-tinted photograph, no lighting or black occlusion shadows. No new objects or text. Output solely corresponding game-ready normal map with crisp accurate edges.


## block_s.png

Use case: precise-object-edit. Input is the edit target, the exact wide game texture of dense vintage scrap objects. Output only the registered game PBR texture for specularity and smoothness, exact same 2:1 wide aspect ratio and exactly matching positions and dimensions of every object, angle and detail. True two channel map with black blue channel. RED is specular intensity, GREEN is smoothness. Brushed steel and rusty steel are yellow ochre and olive, shiny enamel is light chartreuse green, ceramic and glass green, wood dark dull brown, space in crevices almost black. No blue, no whites or original colors or directional lighting. Respect materials. No invented shapes or labels, no legends, no margins, unchanged framing.

## green_d.png

Use case: photorealistic-natural. Asset type: square 1:1 seamless game albedo material for a handmade 1950s salvage-worker hat. The full image is one continuous, bright, fresh apple LEAF GREEN lacquered enamel paint on sheet steel, a slightly warm celery-green hue around #79BE3E. Consistent saturated green across the field. Even neutral orthographic scan of a 45 cm square sample. A few tiny chips and very fine hairline abrasions revealing dark grey steel on less than one percent of the image, subtly speckled surface, slightly aged but cheerful. Flat unlit color with no shadows, no highlights or specular reflections. Texture only, edge to edge, no frames, object silhouette, seams, no plates, no lines, no edges, no text, no image insets, no rivets, no gradients, no patterns, no light source. Single uniform game diffuse/albedo map.

## green_s.png — reference green_d.png

Use case: precise-object-edit. Convert the target albedo game texture into its registered PBR specular/smoothness map only. Every abrasion and tiny chip stays precisely in place. Two-channel RED specular + GREEN smoothness, BLUE zero. The whole field should be a flat consistent muted olive-yellow green (RGB 120,165,0) for the intact lacquered steel, with tiny brighter orange-red chips where enamel was nicked and the rougher metal is exposed. Zero geometry, shading, overlays, lettering, panels or illustrations. One square 1:1 full bleed game response map matching the original albedo framing.

## green_n.png — reference green_d.png

Use case: precise-object-edit. Input image is the edit target. Convert this single green apple lacquered steel enamel albedo game texture to a precisely corresponding tangent-space DirectX NORMAL MAP only, maintaining full-image UV registration of existing scratches and flakes. Entire result neutral lavender periwinkle blue RGB 128 128 255 everywhere except for shallow tiny chips and hairline abrasions faithfully taken from source. Very shallow highly restrained blue-pink and cyan rims on fine dents. No green albedo, text, overlays, relief ridges or new shapes. Square 1:1 full bleed texture, precisely the same framing as input.


## bark_s.png — reference: original GPT ImageGen bark_d.png from tulou/src/art

Use case: precise-object-edit. Input is an original full-bleed square game texture of vertical fissured bark. Deliver just the corresponding Fallout-style two-channel material response texture for the supplied single seamless swatch of dry bark, one square image, no legends. Precisely registered to the supplied reference including relief, all flakes of bark, cracks and small lichen. RED channel = specular intensity, GREEN = smoothness, blue always zero. Dark dull olive yellow-green on dry rough wood, approximately R 38, G 47, B 0. Crevices lower at R 24 G 28 B 0, slightly smoother exposed ridges R 45 G 59 B 0, small lichen areas R 26 G 36 B 0. Restrained contrast, matte, almost uniform dark olive. No added marks, lights, highlights, shadows, framing or text. The entire image must be a data map, no albedo colors.

## Harbor streets, terrain and facades

The 25 PNGs in [harbor](harbor/) were generated with OpenAI ImageGen for this project. [Generation records](harbor/prompts.json) include the prompt and SHA-256 digest for every sheet. The city color atlas uses Masonry, Tower, Coast, Paving, Industry, Wharf, Enamel and Vacant. Normal and Specular cover the first six sheets. FacadesNormal and FacadesSpecular supply the two right-hand columns. Upland and Lowland match TerrainNormal and TerrainSpecular by quadrant. Estuary, EstuaryNormal and EstuarySpecular supply the two water surfaces after comparison with the game at Walden Pond.

Streetbed supplies tar repairs, concrete sidewalk slabs, herringbone brick paving and broken foundations. ImageGen produced StreetbedNormal and StreetbedSpecular from the same color sheet. All three maps use matching quadrant boundaries and crops. Road fragments, sidewalk survey markers and the dominant native landscape category select the surfaces. Both Boston maps retain their separate terrain and shoreline samples.

Outcrop covers broad bands of exposed rock on the hills and the outer ridges. ImageGen supplied its corresponding OutcropNormal and OutcropSpecular maps. The full sheet spans 6,144 native units before local UV variation. Two smooth shears break up repeated patterns on natural surfaces. Streets and open water retain their original projection. Vertex tints soften changes between neighboring materials on land and on the shallow side of the estuary.

### Ground scale

A Commonwealth yardstick stays the same in both cells. We project horizontal terrain and pavement UVs from the original east and north coordinates. City compresses each horizontal distance by 71/256 and Relief by 26/256. For example, a 539-unit coupe becomes 149.49 and 54.74 board units. The sidewalk has about six divisions in a 384-unit span. Each nominal 64-unit division takes up the same fraction of the car length in both views.

| Surface | Native units per repeat | City units | Relief units |
| --- | ---: | ---: | ---: |
| Repaired asphalt | 640 | 177.50 | 65.00 |
| Slab sidewalk | 384 | 106.50 | 39.00 |
| Herringbone paving | 96 | 26.625 | 9.75 |
| Broken foundations | 768 | 213.00 | 78.00 |

These periods are design choices based on the measured kit grid. The two board scales use the same native phase. The checks in `test/test_ground_scale.py` measure UVs from the finished model files. The heights of the hills are compressed separately for play.

The compiler crops registered swatches, resizes and packs the color and response channels, prepares tiled borders and creates mip chains. The two Boston courses also use installed material links. Their geometry generators read numeric placements, elevations, bounds and path metadata from the local Fallout 4 installation. The map plugin references installed meshes by filename. The terrain material files refer to landscape textures and terrain atlas names, with newly authored tangent-space response maps on the latter. The public source and mod archives omit game and web-viewer assets. Run the game with its original archives available.

## Accumulated objects

[Shell sources and prompts](shell/prompts.json) preserve seven OpenAI ImageGen outputs and their SHA-256 digests. The three 2:1 height sheets follow the positions of the original junk, yard and block color sheets. A fourth set of matching color, tangent normal, specular and height sheets supplies four successive scales. The quadrants depict rooftops, blocks, a harbor and the surrounding coast. Each image remains intact in the source tree.

The mesh generator samples each height sheet at the same wrapping coordinates as its surface material. It shares rim vertices across cube faces and seats original 3D objects on the raised surface. Only the moving visual model changes. Contact with the ground keeps its original radius.
