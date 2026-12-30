# From a tabletop to Boston

## How to finish a run

For the full climb, choose **Free Play → 0.18 m Tiny → Here** at the orange ball outside Vault 111. For a busier start, choose **2.90 m People → Goodneighbor**. The seven starting sizes stop at People.

The upper-left display shows your diameter and item count. Through **12 m**, the ball uses the same scale as the course. Above 12 m the **MAP** ratio shows how much distance one meter on the course represents. At 1,000 m the display switches to kilometers.

The Commonwealth route has three stages. Keep rolling after each transfer. The direction cue points toward a remaining target and the count shows how much of the board you have cleared.

- **24 m · Boston Streets.** Collect all **963** lots. Aim for the center of a building or a grouping of smaller objects. Streets and ground stay in place.
- **650 m · Greater Boston.** Clear the entire city first. Now collect all **160** areas, including 13 downtown districts. Touching any marked part of a region removes its terrain, buildings and roads together.
- **16 km · Earth.** Complete the Greater Boston count to open Earth. Collect city centers, then look for the gold ring marked **BOSTON** on the northeast coast of the United States.

At **28.12 km**, follow the directions beside **BOSTON Ready** and roll over the city outline inside the ring. If you pass it, turn back. The target stays in the same place. On a DLC visit, choose **F8 → Commonwealth** to return to the main route.

Boston adds one last increment, so the result may exceed the threshold. It ends Free Play and Scavenge. Time Attack counts Boston once and keeps offering city centers until the 180 seconds expire.

Press **Enter** to finish Free Play or Scavenge early. Dismiss the result and press **Enter** again to set up your next round. During a round, **F6** asks whether to return to the main menu. Decline to continue or confirm to see your final result and return to the menu. While idle, **F6** summons a missing starting ball. Quit Fallout 4 completely before leaving the [Scrap Roll profile](../travel/SAFETY.md).

## Reading the growth display

The tier names describe your progress. You can collect a landmark on Boston Streets before reaching the Landmarks tier. The [travel guide](LOCATIONS.md) lists the starting points for each map.

| Displayed diameter | Growth tier | Approximate course diameter |
| --- | --- | ---: |
| 9 m | Buildings | 9.00 m |
| 12 m | Giants | 12.00 m |
| 24 m | Rows | 12.65 m |
| 55 m | Blocks | 13.31 m |
| 110 m | Railways | 13.79 m |
| 200 m | Landmarks | 14.15 m |
| 370 m | Airships | 14.48 m |
| 650 m | Towns | 14.75 m |
| 1.20 km | Waterfront | 15.01 m |
| 2.10 km | Downtown | 15.22 m |
| 3.80 km | Peninsula | 15.42 m |
| 6.50 km | Boroughs | 15.58 m |
| 10 km | Skyline | 15.70 m |
| 16 km | City | 15.81 m |
| **28.12 km** | **Boston** | **15.94 m** |

## What changes at map scale

The small-scale conversion in Scrap Roll is 69.99125 game units per meter. For a logical diameter `D` in meters, the course diameter is `D` up to 12 m, then `12 + 5 × (1 − (12 / D)^0.20)`. Both expressions give 12 at the handoff. The course diameter grows toward 17 m. Actual collision checks, camera distance, movement, jumps and visible props use course units. Scoring, progression, route permissions, results and the city threshold use the logical diameter.

The scale denominator is the logical diameter divided by the course diameter. At the Boston threshold, one course meter represents about 1.76 km. The labels and intermediate thresholds are gameplay choices. They do not measure the sizes of particular neighborhoods.

Each city and regional map keeps its own tally. A lot can include a group of buildings, a landmark or a whole district. Each scores once per round. Cleared lots stay gone during F8 trips. The last lot reaches that stage's diameter goal. If a larger ball arrives from another world, its size stays intact and the count still matters.

| Destination | Buildings | Regions | Finish |
|---|---|---|---|
| Commonwealth | 963 | 160 | Earth and Boston |
| Far Harbor | 239 | 51 | Choose F8 → Commonwealth |
| Nuka-World | 267 | 34 | Choose F8 → Commonwealth |

In full-size outdoor worlds, up to eight extra pieces of stock clutter help you reach 92 cm. These clear as you move away. At 92 cm the extras stop. Look for loose items and creatures in the world, or visit the optional Scrap Yard for up to 16 practice targets at a time. The ball displays up to 20 actual recent pickups. Older pieces sink in stages, with extra priority for long or large objects. At 9 m, a visual cover of smaller objects starts to fill in between them. The collision surface stays round underneath. At any one time the game draws a single combined cover, with 116 modeled details and a displacement surface sampled from the matching height sheet. As the ball grows it switches among 41 versions.

From **4.21 km**, the surface carries pieces of coast and later whole regions. Their tops follow uneven ridges, gullies and inlets. The broken ledge and tapered rock underneath form one closed piece. These are original models in two size ranges. The stage still uses the region boundaries and contacts described below to decide what you collect.

## How the maps were made

Boston Streets and Greater Boston use the installed Commonwealth terrain, water, building placements and road survey. The original model and material paths resolve against local game archives. Far Harbor and Nuka-World use their respective installed terrain and placement records. The latter maps have original miniature structures, including the island's observatory and Nuka-World's coaster and monorail.

Regional collection uses the installed worldspace's **REGN** outlines. The 13 named **MapDistrict** polygons take priority in Boston. Other named boundaries cover locations such as Lexington, Acadia and the park zones. Larger environmental regions are divided along the game's exterior sub-blocks of eight by eight cells. Where no named outline applies, the exterior sub-block supplies the boundary. Land triangles and road sections follow the boundary at their centers. The result approximates the game boundaries at the resolution of the terrain mesh. Compass suffixes distinguish subdivisions of the same area. Multiple points on the actual ground or structures lead to the same one-time score.

Some buildings use a simpler model in the distance and switch to a more detailed one as you approach. Both levels of detail (LOD) belong to the same pickup. The maps refer to building models and landscape textures in your installed game. Those files stay in the game archives. Scrap Roll supplies its own terrain artwork and miniature models for collected lots.

### Reading the pavement

The Boston maps use the Commonwealth's horizontal units. Boston Streets multiplies both axes by 71/256. Greater Boston uses 26/256. The surface pattern starts from the same Commonwealth coordinates even when an adjoining lot is collected. Hill heights are compressed separately, so the table measures horizontal distances.

| Reference | Commonwealth | Boston Streets | Greater Boston |
| --- | ---: | ---: | ---: |
| Single paving square | 64 | 17.75 | 6.50 |
| Herringbone repeat | 96 | 26.625 | 9.75 |
| Six-square pavement repeat | 384 | 106.50 | 39.00 |
| Sedan length from placement bounds | 539 | 149.488 | 54.742 |
| Patched asphalt repeat | 640 | 177.50 | 65.00 |
| Rural road panel width | 742 | 205.789 | 75.359 |
| Exposed foundation repeat | 768 | 213.00 | 78.00 |

The 539-unit sedan spans 8.42 paving squares on either map. Its visible silhouette spans about 8.38 squares. The road panel is about 3.79 times the sedan's 196-unit width. These are map measurements. The diameter on the HUD follows the growth scale above.

Along a natural boundary, new points lie on the original slope inside a triangle. Opaque vertex colors bring the adjoining materials closer in brightness. The waterline, lot perimeter and the pavement's repeat distances stay fixed. On ridges you can see wider bands of exposed stone interspersed with smaller outcrops. The large rock sheet spans 6,144 native units, or 1,704 units in Boston Streets and 624 in Greater Boston, before gentle variations in the direction of the grain. Only natural ground receives that UV variation. At the estuary, the shallows darken near the edge of deeper water.

### Earth

Earth uses public-domain [Natural Earth land and lake outlines](https://www.naturalearthdata.com/downloads/110m-physical-vectors/). The world map, globe, satellites and target are original models. The final Boston pickup uses a separate real-world municipal boundary.

## Where the 28.12 km threshold comes from

**Source credit**

MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS

The [MassGIS Municipalities dataset](https://www.mass.gov/info-details/massgis-data-municipalities) provides the May 2024 municipal boundaries. The project uses the coastline of the City of Boston including its islands. It excludes the wider metropolitan region. The game's threshold is our measurement of that outline.

1. Select Boston in `TOWNSSURVEY_POLY`. Follow the source's land query, keeping `COASTAL_POLY = 'NO'`. The DBF shortens the name to `COASTAL_PO`. This drops one water polygon and retains 26 polygons, of which 16 carry the island flag.
2. Work in NAD83 Massachusetts Mainland State Plane meters. Compute the convex hull of the 17,971 boundary vertices before simplification. The hull contains 22 points.
3. The two farthest points are 28,115.233844 m apart. Their midpoint is at approximately (238732.5525, 897154.8546) in the projected coordinates. The circle with that diameter contains every original vertex. No smaller circle can contain those two points. Round up to the next 10 m for the game.
4. Keep both endpoints while simplifying the display coastline to 850 points. Extrude all 26 shapes into the final model. The streets, parks, buildings and vertical relief are original illustrations. Only the boundary controls the measurement.

Projection, source accuracy and the coastline definition affect the result. The decimal places above help reproduce the calculation. They do not imply a survey accurate to a fraction of a meter.

## Verify the source data

The [MassGIS survey archive](https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/shapefiles/state/townssurvey_shp.zip) provides the original municipal boundaries. The Full download contains the finished model. No separate data download is needed to play.

The archive used here has SHA-256 `fa28c827471a88698ec0bfc7ce11b6957cfbf93f4e1e15c980e8d04410a9537d`. A future data release may change the archive. Compare its schema, projection and coastlines before updating the expected digest.

[Back to the player guide](../README.md) · [Size limits and exits](LOCATIONS.md)
