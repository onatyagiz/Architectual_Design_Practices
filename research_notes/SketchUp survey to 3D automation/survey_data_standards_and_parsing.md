# Survey data standards, conventions and parsing toolchain for 2D topographic / landscape surveys as input to automated 3D modelling

Research date: 2026-12-19. Scope: UK and US conventions at minimum (no jurisdiction specified), with Australian and German pointers.

Reading notes for the report writer:

- "Verified in primary text" means I downloaded the document and read the extracted text myself. Everything else is from an official web page, vendor documentation, or a search-result summary, and is labelled as such where it matters.
- Several standards are paywalled (BS 5837, ISO 13567, BS 1192, the current US National CAD Standard). Where I could only see secondary sources, I say so. No clause numbers or tolerance values have been invented.
- Forum evidence is practitioner experience, not authoritative guidance.

---

## 1. Deliverable standards: what do the main survey specifications require for content, layering, level information and accuracy?

### Takeaway
No standard fixes a single file structure for a topographic survey. RICS (UK/global) gives accuracy bands and a tick-list of features, ALTA/NSPS (US) is a boundary/title standard in which topography is an optional, negotiated item, and both leave layer naming, 2D-vs-3D delivery and level presentation to the client brief or the surveyor's house style. A "valid input survey" therefore has to be defined by the pipeline itself, using these documents as the vocabulary for what to ask for.

### Cited Findings

**RICS "Measured surveys of land, buildings and utilities", 3rd edition (verified in primary text)**

- Edition and status: 3rd edition, November 2014, effective 8 December 2014; "originally published in November 2014 as an RICS guidance note and was reissued in December 2023 as an RICS professional standard" (global). It supersedes "Surveys of land, buildings and utility services at scales of 1:500 and larger", 2nd edition. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf). A search summary gave the reissue date as April 2024; the PDF itself says December 2023, so sources conflict slightly on the reissue month. — [RICS landing page](https://www.rics.org/profession-standards/rics-standards-and-guidance/sector-standards/land-standards/measured-surveys-of-land-buildings-and-utilities)
- The main change from the 2nd edition is that accuracy is no longer tied to plot scale but to "survey detail accuracy bands" (section 2.2), intended to suit BIM and digital data. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- Survey accuracy band table (section 2.3). Plan values are 1 sigma / 2 sigma; height values are 1 sigma (footnote: multiply by 2 for 2 sigma). "Legacy scale" is the historical plot scale; "min size" is the smallest feature shown true to shape rather than symbolised. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)

  | Band | Plan X,Y 1σ / 2σ | Height hard detail (1σ) | Height soft detail (1σ) | Legacy scale | Min true-to-scale size | Example uses given |
  |---|---|---|---|---|---|---|
  | A | ±2 mm / ±4 mm | ±2 mm | N/A | 1:5 | 4 mm | Monitoring, high-accuracy setting out, fabrication |
  | B | ±4 mm / ±8 mm | ±4 mm | ±8 mm | 1:10 | 5 mm | Monitoring, high-accuracy engineering and measured building surveys |
  | C | ±5 mm / ±10 mm | ±5 mm | N/A | 1:20 | 10 mm | Engineering surveying, high-accuracy measured building survey, heritage recording |
  | D | ±10 mm / ±20 mm | ±10 mm | ±25 mm | 1:50 | 20 mm | Engineering surveying, measured building surveys, high-accuracy topographic surveys, determined boundaries |
  | E | ±25 mm / ±50 mm | ±10 mm | ±50 mm | 1:100 | 50 mm | Measured building surveys, topographic surveys, net area surveys, utility verification (PAS 128 QL-A) |
  | F | ±50 mm / ±100 mm | ±50 mm | ±100 mm | 1:200 | 100 mm | Low-accuracy measured building surveys, topographic surveys, high-accuracy utility tracing |
  | G | ±100 mm / ±200 mm | ±50 mm | ±100 mm | 1:500 | 200 mm | Topographic surveys, utility tracing, boundary mapping (PAS 128 QL-B1) |
  | H | ±250 mm / ±500 mm | ±125 mm | ±250 mm | 1:1000 | 500 mm | Low-accuracy topographic surveys, national urban mapping, tree surveys |
  | I | ±500 mm / (2σ not legible in extracted text) | ±500 mm | ±1000 mm | 1:2500 | 1000 mm | Low-accuracy topographic mapping, general boundary mapping, asset mapping |
  | J | (plan values not legible in extracted text) | ±1000 mm | ±2000 mm | 1:5000 | 2000 mm | Route/corridor planning, large-area GIS asset mapping |

- Accuracies in the table are of individual survey points relative to survey control. Relative accuracy between two detail points is the root-sum-square of their band values plus control PPM over the distance beyond 100 m; the worked example gives 13 mm between a band B and a band D point 200 m apart with 20 PPM control. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- The band table "does not determine the level of detail shown for each feature". Features are surveyed by "the minimum number of points required to show their geometric position or extents"; the example given is that "a tree can be described by a centre point with trunk diameter, spread diameter and a ground and crown level or height". — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- The default band for a topographic survey is a blank the client fills in (section 3.1). The standard does not prescribe a default band. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- Topographic survey outputs are a tick-list (section 3.2) that separates "2D topographic survey", "3D topographic survey", "3D/digital terrain model (grid)", "3D/digital terrain model (TIN)", "3D contours" (with client-entered minor and major intervals), registered point clouds, GIS, cross sections, long sections, ASCII data and a survey report. Contour interval is therefore client-specified, not fixed. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- Default topographic features (section 3.3, pre-ticked, "should be surveyed ... irrespective of the accuracy band"): buildings/structures detailed at plinth line; building corner spot heights; overhead features, canopies and porches; ramps; generalised steps; road channel line, centre line, carriageway edge, drop kerbs, top of kerb; back edge of footway; changes of surface material; fences and walls "with type, with height (if required)"; gates; hedges and ditches; street furniture (lamp posts, poles, signs, bollards); visible utility covers including "inspection covers/manholes with level"; woodland perimeter/tree canopy, individual trees, edge of vegetation. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- Optional (unticked) items include floor/threshold levels, damp-proof-course levels, individual steps, road markings, tree numbers, tree heights (estimated or measured), tree spread (canopy diameter), tree trunk girth at 1 m above ground and tree species. So tree attributes beyond position are not guaranteed in a standard RICS-specified survey. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- Height presentation is explicitly open: the recurring footnote reads "Height detail could include spot heights, annotations, 3D graphics or other", and a default road item is "Road centreline, channel, kerb, pavement levels shown as text on drawings", surveyed at a client-entered interval. Levels as text is therefore a sanctioned deliverable, not a defect in the standard's terms. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- DTM density rule (section 3.4): point spacing must be such that "any point interpolated on the DTM is correct to within twice the specified accuracy band of the surveyed features"; a maximum point spacing is an optional client entry. No fixed spot-level grid is given. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- Coordinate reference (section 2.4): the client picks a local grid with unitary scale factor (existing, site-based or arbitrary), the national grid, or other. Heights are orthometric, in metres, above the national height datum, a client datum or a surveyor datum; RICS recommends relating all surveys to the national height datum. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- Deliverables (section 8): "Due to a lack of convention in relation to digital formatting and standards this section does not incorporate a default specification for formats". Suggested exchange formats are `*.dxf` for CAD, `*.dxf` for TIN/string DTM, `*.csv` for grid DTM, LAS/E57 for point clouds, `*.csv`/`*.txt` for textual data and DXF/GML for GIS. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- CAD presentation (section 8.1.1) is a choice between client standards, surveyor standards, "Other (i.e. BS 1192 – BIM execution plan)" or a table whose examples include a layer prefix "SU (i.e. survey discipline)", an originator code, and a suffix "G-E (i.e. graphics-existing, from BS 1192)", plus detail segregation by entity type ("3D surfaces, strings, points"). No layer list is mandated. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- For utilities, where the client prescribes nothing, layers and colours follow TSA's "The essential guide to utility surveys"; PAS 128:2014 is referenced for detection quality levels. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)

**TSA (The Survey Association, UK)**

- TSA publishes a free "Client Guide – Topographical Surveys (2024)" on its downloads page, written to help clients understand what a topographical survey is and what a specification should include. TSA states the documents must not be redistributed elsewhere. — [TSA downloads](https://www.tsa-uk.org.uk/downloads/), [TSA client guide announcement](https://www.tsa-uk.org.uk/topographical-surveys-new-tsa-client-guide/)
- TSA also publishes a blog on specification pitfalls that points to the client guide for defining requirements. — [TSA specification article](https://www.tsa-uk.org.uk/getting-the-specification-right-for-your-topographical-survey-how-to-avoid-costly-survey-mistakes/)

**Historic England (UK heritage sector; the only UK document found with a published topographic layer list)**

- "Metric Survey Specifications for Cultural Heritage" has been revised and retitled "Geospatial Survey Specifications for Cultural Heritage"; topographic survey is Section 6 with "Appendix 6.1 CAD layer names for topographic survey". — [Historic England](https://historicengland.org.uk/images-books/publications/metric-survey-specification/)
- The values below were verified in the 2009 edition text (a university-hosted copy), not the current edition. — [2009 edition copy](https://archc3d.fa.ulisboa.pt/projects/edudighe/files/MSSCH.pdf)
  - Scale-based precision of detail: 1:10 ±5 mm; 1:20 ±6 mm; 1:50 ±15 mm; 1:100 ±30 mm; 1:200 ±60 mm; 1:500 ±150 mm, with at least 67% of a sample within tolerance and 90% within 1.65 times it.
  - Contours "shall be correct to an rmse of better than one third of the contour interval" (90% within half the interval). Spot heights correct to an rmse better than one quarter of the contour interval (90% within 0.4 of it).
  - Spot height density in flat areas: 6 m to 20 m intervals at 1:200 and 15 m to 50 m at 1:500. Maximum DTM point spacing: 5 m at 1:100, 10 m at 1:200, 10 m at 1:500. Where the DTM is the final product, level density at least 1 m on earthworks and 5 m on open ground, with the surface within 0.1 m of truth.
  - Spot heights are required at tops and bottoms of slopes, along road and watercourse centres and edges, at building cills and thresholds, and at wall bases and corners.

**US: ALTA/NSPS Land Title Survey standards (2026)**

- The 2026 Minimum Standard Detail Requirements took effect 23 February 2026 and supersede all previous versions. — [ALTA/NSPS 2026 text, third-party hosted copy](https://altalandsurvey.com/wp-content/uploads/2026/05/2026-ALTA-NSPS-Standards.pdf), [Holland & Knight summary](https://www.hklaw.com/en/insights/publications/2026/03/2026-alta-survey-standards-updates), [ALTA standards page](https://alta.org/topics/topic-land-survey-standards)
- Accuracy is expressed only for boundary corners: maximum allowable Relative Positional Precision is "2 cm (0.07 feet) plus 50 parts per million", at the 95 percent confidence level, between adjacent corner monuments. There is no positional tolerance for topographic detail. — [ALTA/NSPS 2026 text](https://altalandsurvey.com/wp-content/uploads/2026/05/2026-ALTA-NSPS-Standards.pdf)
- Mandatory fieldwork covers the location of buildings on the property, and "the character and location of all walls, buildings, fences, and other improvements within five feet of each side of the boundary lines". "Trees, bushes, shrubs, and other vegetation need not be located other than as specified in the contract". — [ALTA/NSPS 2026 text](https://altalandsurvey.com/wp-content/uploads/2026/05/2026-ALTA-NSPS-Standards.pdf)
- Topography is optional Table A item 5: "Vertical relief with the source of information (e.g., ground survey, aerial map), contour interval, datum, with originating benchmark, when appropriate." No contour interval or vertical accuracy is specified. — [ALTA/NSPS 2026 text](https://altalandsurvey.com/wp-content/uploads/2026/05/2026-ALTA-NSPS-Standards.pdf), [NSPS fillable Table A](https://cdn.ymaws.com/nsps.us.com/resource/resmgr/alta_standards/2026_ALTA-NSPS_Fillable_Tabl.pdf)
- Other relevant optional items: 7(a) exterior building dimensions at ground level, 7(c) measured building height at a client-specified location, 8 "substantial features" such as parking lots, swimming pools and landscaped areas, 11 underground utility evidence, and 15 features shown from imagery. Table A states that if "an engineering design survey is desired", it should be negotiated under item 21. — [ALTA/NSPS 2026 text](https://altalandsurvey.com/wp-content/uploads/2026/05/2026-ALTA-NSPS-Standards.pdf)
- The deliverable is a plat or map; "a digital image of the plat or map may be provided in addition to, or in lieu of, hard copies". No CAD file is required. — [ALTA/NSPS 2026 text](https://altalandsurvey.com/wp-content/uploads/2026/05/2026-ALTA-NSPS-Standards.pdf)

**US: typical topographic accuracy practice**

- Legacy ASPRS (1990) Class 1 map accuracy: limiting RMSE in elevation of one-third of the contour interval for well-defined points, and one-sixth of the contour interval for spot heights. — [ASPRS 1990 standards](https://asprs.org/wp-content/uploads/2015/01/1990_jul_1068-1070.pdf)
- A current municipal code (Flagstaff, AZ) still uses these: photogrammetric mapping at ASPRS Class 1; other methods to NMAS-style values with "ninety percent of spot elevations within one-quarter of the contour interval and ninety percent of the contours within one-half of the contour interval". — [Flagstaff City Code 13-03-003](https://www.codepublishing.com/AZ/Flagstaff/html/Flagstaff13/Flagstaff1303003.html)
- The current ASPRS Positional Accuracy Standards (Edition 1, 2014 was the version found) define accuracy thresholds as RMSE values independent of map scale or contour interval. — [ASPRS 2014](https://asprs.org/wp-content/uploads/2019/07/ASPRS_Positional_Accuracy_Standards_Edition1_Version100_November2014.pdf), [Penn State GEOG 892](https://courses.ems.psu.edu/geog892/book/export/html/707)
- USACE EM 1110-1-1005 "Control and Topographic Surveying" is the federal reference used by USACE districts for scale and contour interval. — [USACE Louisville District survey chapter](https://media.defense.gov/2024/Jul/12/2003502719/-1/-1/0/CHAPTER%2013%20-%20SURVEY_20151201.PDF)

**Australia**

- ICSM SP1 "Standard for the Australian Survey Control Network" v2.2 (December 2020) governs control surveys, not detail surveys. — [ICSM SP1 v2.2](https://www.icsm.gov.au/sites/default/files/2020-12/Standard-for-Australian-Survey-Control-Network_v2.2.pdf), [ICSM introduction](https://icsm.gov.au/node/224)
- Detail survey requirements are set by agencies. Main Roads Western Australia "Digital Ground Survey" standard 67-08-43, Revision 113, May 2026 (verified in primary text) defines feature accuracy classes: A 15 mm horizontal / 10 mm vertical; B 20 / 15 mm; C 50 / 20 mm; D 150 / 40 mm; E 250 / 50 mm. DTM vertical tolerance: sealed road 25 mm, formed surface 80 mm, natural surface 250 mm, with non-conformance if more than 5% of audit points fall outside. Maximum DTM triangle side length is 25 m on sealed or formed surfaces and 50 m elsewhere. — [MRWA Digital Ground Survey standard](https://www.mainroads.wa.gov.au/globalassets/technical-commercial/technical-library/surveying-and-geospatial-services/engineering-surveys-guidelines/digital-ground-survey-standard.pdf)
- The same standard requires a string-based MX GENIO survey model plus a "3D DXF of TIN terrain model (ground surface)", states that "crossing ground feature strings must have identical height/z-value at the crossing", and marks each feature code as "Tinable" or not. — [MRWA Digital Ground Survey standard](https://www.mainroads.wa.gov.au/globalassets/technical-commercial/technical-library/surveying-and-geospatial-services/engineering-surveys-guidelines/digital-ground-survey-standard.pdf)
- A commercial Australian surveyor lists typical contour intervals of 0.25 m, 0.5 m or 1.0 m (vendor practice, not a standard). — [Orbital](https://orbital.com.au/topographic-contour-survey/)

**Germany**

- Official geodata uses the joint AFIS-ALKIS-ATKIS (AAA) model documented in the GeoInfoDok; exchange is via NAS (Normbasierte Austauschschnittstelle), not DWG/DXF. The ATKIS Basis-DLM is the topographic product; ALKIS is the cadastral one. — [BKG Basis-DLM documentation](https://sg.geodatenzentrum.de/web_public/gdz/dokumentation/deu/basis-dlm.pdf)
- States are migrating from GeoInfoDok 6.0.1 to AAA application schema 7.1.2. — [Berlin Geoportal](https://www.berlin.de/sen/sbw/stadtdaten/geoportal/liegenschaftskataster/geobasisdaten-online/neues), [Schleswig-Holstein GeoInfoDok](https://www.schleswig-holstein.de/DE/landesregierung/ministerien-behoerden/LVERMGEOSH/Themen/themaGeoinfoDok/themaGeoinfodok7.html)

### Inferences
- A RICS band and a legacy plot scale can be mapped to each other for user-facing language: a typical UK site topographic survey at 1:200 corresponds to band F (±50 mm plan 1σ, ±50 mm hard / ±100 mm soft height), and 1:500 to band G. This is my reading of the "legacy plot scale" column, not a RICS default.
- The cross-jurisdiction norm for vertical quality is "contours within one-third to one-half of the contour interval, spot heights within one-sixth to one-quarter". A pipeline can use this to set a reconstruction tolerance: a terrain mesh rebuilt from 0.25 m contours cannot honestly claim better than roughly ±0.08 m to ±0.125 m.
- An ALTA/NSPS survey on its own is usually a poor input for 3D modelling: topography, tree positions and building heights are all optional, and the required deliverable can be an image. A US "valid input" should be described as a topographic or design survey, with ALTA Table A items 5, 7(c), 8 and 11 as the minimum if an ALTA survey is the only source.
- Because RICS leaves 2D/3D, contour interval, level presentation and layers to the client, the pipeline's intake form should mirror the RICS section 3.2/3.3 tick-lists (3D topographic survey, 3D contours with stated intervals, tree attributes, wall and fence heights) so a user can commission a compliant survey.
- Working definition of a "valid input survey" (my synthesis across all sections of these notes; not taken from any standard). A file is acceptable for fully automatic processing when all of the following hold:
  1. **Format**: DXF (any version ezdxf reads) or DWG that converts cleanly; model space contains the survey; units are known or inferable.
  2. **Levels recoverable**: at least one of 3D polylines/points with non-zero Z, 2D contours with an elevation property, level blocks with a numeric attribute, or numeric level text that can be associated with a point. RICS terms: "3D topographic survey" or "3D contours" ticked, or levels as text.
  3. **Datum and grid stated**: height datum and grid (national or local) declared in the drawing or intake form, as RICS section 2.4 expects.
  4. **Feature separation**: features separated by layer or block name well enough that the classifier maps a high share of entities to a known class; the remainder go to "unclassified" for the user.
  5. **Minimum content**: the RICS default feature set relevant to 3D output (buildings at plinth line, walls and fences with type, kerb and channel lines, trees with position and spread, surface changes, covers with level).
  6. **Stated accuracy**: an accuracy band or scale declared, so output tolerances are not over-claimed (band F/G or 1:200/1:500 being typical site-survey territory).
- Degraded modes (accepted with warnings): 2D-only drawing plus a separate CSV of levels; PDF vector input; ALTA/NSPS plat with Table A item 5 contours only.

### Gaps
- TSA client guide content (features, accuracy, layers): the TSA site returned HTTP 503 and an expired TLS certificate during research, so I could not read the guide. I found no evidence either way on whether it contains a layer list.
- EM 1110-1-1005 tolerance tables: the official USACE PDF returned HTTP 403; only unofficial Scribd/SlideShare copies were found. No values recorded.
- Current edition of the Historic England specification: the official page returned HTTP 403; values above are from the 2009 edition and may have changed.
- Typical US state/municipal topographic survey norms such as "1-foot contours, 50-foot grid": no authoritative source found; not recorded.
- AS 5488 (Australia) was described in search summaries as the classification of subsurface utility information rather than a topographic standard; I did not verify this against a specific source page.
- New Zealand: no detail-survey standard reviewed (an NZTA coding/symbols document exists but returned HTTP 403).
- German positional accuracy figures for Basis-DLM and ALKIS: not confirmed in the sources retrieved.
- ISO: I found no ISO standard that specifies topographic survey deliverable content. ISO 13567 (layers) is covered in section 2.
- RICS bands I and J plan values were partly illegible in the extracted table text and should be read from the PDF before being quoted.

---

## 2. CAD layer and code conventions, and how consistent real-world drawings are

### Takeaway
There are two families of layer naming: the US NCS/AIA `Discipline-Major-Minor-Status` pattern (e.g. `V-TOPO-MAJR`), which has a published survey layer list, and the UK/ISO 13567 / BS 1192 family, which defines field structure but no survey-specific list. In practice layer names are generated by the surveyor's processing software from a field feature-code table that every firm customises, so a classifier must be table-driven and tolerant rather than standard-bound.

### Cited Findings

**US National CAD Standard / AIA CAD Layer Guidelines**

- Layer name format (verified in the NCS v3.1 text): "four defined layer name data fields: Discipline Designator, Major Group, two Minor Groups, and Status. The Discipline Designator and Major Group fields are mandatory. The Minor Group and Status fields are optional", separated by dashes, e.g. `A-WALL-FULL-DIMS-N`. Status codes include N new work, E existing to remain, D existing to demolish, F future, T temporary, M items to be moved, X not in contract. — [AIA CAD Layer Guidelines, NCS v3.1 (2005), third-party hosted copy](https://land8.com/wp-content/uploads/ning-data/discussions/1-1000/310-AIALayerStandards.pdf)
- Discipline `V` is Survey/Mapping; the Survey/Mapping layer list was new in version 3.1. User-defined four-character minor groups are permitted, which is why agency variants proliferate. — [NCS v3.1 copy](https://land8.com/wp-content/uploads/ning-data/discussions/1-1000/310-AIALayerStandards.pdf)
- Edition status: NCS Version 6 was published in September 2014 by NIBS, AIA and CSI; I found no evidence of a later version. — [BD+C](https://www.bdcnetwork.com/codes-and-standards/news/55158788/aia-csi-and-nibs-publish-updated-national-cad-standard-includes-new-bim-module)
- NCS layer names verified in the v3.1 text — [NCS v3.1 copy](https://land8.com/wp-content/uploads/ning-data/discussions/1-1000/310-AIALayerStandards.pdf):

  | Feature | NCS layer names (v3.1) |
  |---|---|
  | Contours | `V-TOPO-MAJR` (major topographical contours), `V-TOPO-MINR` (minor); Civil equivalents `C-TOPO-MAJR`, `C-TOPO-MINR`, `C-TOPO-DEPR` (depression contours) |
  | Spot levels | `V-TOPO-SPOT`, `C-TOPO-SPOT`; survey points `V-NODE-GRND` (ground points indicating elevations), `V-NODE-EASP` (elevation attributes for survey points), `V-NODE-DASP` (description attributes), `V-NODE-PASP` (point number attributes) |
  | Buildings | `V-BLDG`, `V-BLDG-OTLN` (outline), `V-BLDG-OVHD`, `V-BLDG-DECK`, `V-BLDG-PRCH`; `V-NODE-BLDG` |
  | Walls | `V-SITE-RTWL` (retaining wall); Civil `C-WALL`, `C-WALL-RTWL`, `C-WALL-NSBR` (noise barrier) |
  | Fences | `V-SITE-FENC`; Civil `C-FENC`, `C-FENC-WOOD`, `C-FENC-STEL`, `C-FENC-GRAL`; Landscape `L-SITE-FENC`, `L-SITE-FENC-LINK`, `L-SITE-FENC-WOOD` |
  | Trees and vegetation | `V-SITE-VEGE` (trees, shrubs and other vegetation), `V-NODE-TREE`, `V-NODE-TROW` (tree row), `V-NODE-BRSH`; Landscape `L-PLNT-TREE`, `L-PLNT-SHRB`, `L-PLNT-BUSH`, `L-PLNT-TURF` |
  | Roads | `V-ROAD-CNTR`, `V-ROAD-CURB`, `V-ROAD-ASPH`, `V-ROAD-CONC`, `V-ROAD-GRVL`; Civil `C-ROAD-CNTR`, `C-ROAD-CURB`, `C-ROAD-CURB-FACE`, `C-ROAD-CURB-BACK` |
  | Paving, parking, paths | `V-PRKG`, `V-PRKG-CURB`, `V-DRIV-CNTR`, `V-DRIV-CURB`, `V-SWLK`, `V-SWLK-ASPH`; Landscape `L-SITE-PVMT-ASPH`, `L-SITE-PVMT-CONC`, `L-SITE-PVMT-PAVR` |
  | Water | `V-SITE-EWAT`, `V-TOPO-EWAT` (edge of water), `V-RIVR-EDGE`, `V-RIVR-CNTR`, `V-RIVR-TOPB`; Civil `C-POND-EDGE` |
  | Manholes and services | `V-SSWR-MHOL`, `V-STRM-MHOL`, `V-WATR-MHOL`, `V-POWR-MHOL`, `V-POWR-POLE`, `V-SSWR-UNDR`, `V-STRM-UNDR`, `V-WATR-UNDR`; `V-NODE-MHOL` |
  | Boundaries | `V-PROP-LINE` (property lines, survey benchmarks, property corners), `V-PROP-SBCK` (setback lines), `V-RWAY-CNTR`, `V-ESMT-*` easements |
  | TIN | `C-TINN`, `C-TINN-BNDY`, `C-TINN-VIEW` (triangulation), `C-TINN-VOID` |

- A real agency adaptation shows the drift: Broward College's land-survey addendum (rev. January 2020), based on the "USNCS Version 4.0 Survey/Mapping Layer List", uses `V-BNDY-LINE` and `V-BNDY-LOT` instead of `V-PROP-LINE`; moves fences to a major group (`V-FENC-CLF`, `V-FENC-WOOD`, `V-FENC-MTAL`); moves kerbs to `V-CURB-BACK`, `V-CURB-FACE`, `V-CURB-FLOW`; adds `V-BRKL-TOPB`, `V-BRKL-BOTB`, `V-BRKL-FLOW` breaklines, `V-POND-EDGE`, `V-PVMT-ASPH`, `V-SITE-VEGE-LINE`, `V-NODE-TREE`; and instructs consultants to invent new layers "following the logic of the USNCS naming system". — [Broward College land surveys addendum](https://www.broward.edu/about/community/facilities/_docs/land-surveys-addendum-rev-jan-2020-1.pdf)

**ISO 13567 / BS 1192 / Uniclass (UK and international)**

- BS EN ISO 13567-1:2017 (general principles) and 13567-2:2017 ("organisation and allocation of layers for CAD on construction projects") are the current editions. — [NBS publication index](https://www.thenbs.com/PublicationIndex/documents/details?DocId=320206&Pub=BSI)
- ISO 13567 layer names are "a series of mandatory and optional fixed length fields" in one alphanumeric string, including an agent-responsible field and an element field that follows a classification system such as Uniclass or CI/SfB, with further fields for things like view and scale (secondary source; the standard is paywalled). — [Wikipedia: ISO 13567](https://en.wikipedia.org/wiki/ISO_13567)
- Autodesk's built-in "BS1192 – Descriptive" layer standard has fields Discipline, Element, Graphics (required) and Level (optional) (vendor implementation of the BS 1192 convention). — [Autodesk AutoCAD Architecture help](https://help.autodesk.com/cloudhelp/2024/CHT/AutoCAD-Architecture/files/GUID-80C5FD0A-9824-42F5-A5E4-CCDD34C3ACE3.htm)
- RICS's own example of a BS 1192-style survey layer uses prefix `SU` (survey discipline), an originator code, a feature description and suffix `G-E` (graphics, existing). — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- Uniclass 2015 has a dedicated `Zz_` table to support "clear and consistent layer naming" for CAD content; `EF_` (elements/functions) and `Ss_` (systems) are classification codes for objects, e.g. `EF_25_10 Walls`. — [NBS: how to use the Uniclass tables](https://www.thenbs.com/knowledge/how-to-use-the-uniclass-tables), [NBS: Uniclass tables explained](https://new.thenbs.com/knowledge/uniclass-tables-explained)
- The AEC (UK) CAD Standard is a practice guide built on BS 1192 naming with Uniclass element codes. — [AEC (UK) CAD Standard, Scribd copy](https://www.scribd.com/document/386325624/AEC-UK-CAD-Standard-pdf)

**Historic England topographic layer list (UK; verified in the 2009 edition)** — [2009 edition copy](https://archc3d.fa.ulisboa.pt/projects/edudighe/files/MSSCH.pdf)

- Prefix `0T-`; "This is not an exhaustive list. New layers may be created so long as they are prefixed with 0T-."
- `0T-contour` (contours), `0T-contour-index` (index contours, "to be broken to accept text; text to be positioned so that the top of the text faces up slope").
- `0T-ht` ("Spot levels to two decimal places with associated text"), `0T-level` (level point descriptor), `0T-lvltxt` (text for levels), `0T-htg` (ground line at base of batter).
- `0T-tree` (tree bole hatched solid), `0T-treetxt` (descriptive text), `0T-treeM` (tree less than 5 m in height), `0T-treeA` (canopy spread by individual tree), `0T-treeB` (canopy spread trimmed to envelope).
- `0T-hdge` (hedge line at ground level), `0T-hgdeOL` (outline limit of hedge spread; spelled this way in the source), `0T-veg1` (limit of vegetation).
- `0T-services-elec`, `-fire`, `-gas`, `-water`, `-drain-foul`, `-drain-rw`, `-tele`.
- `0T-cntl`, `0T-cntltxt`, `0T-trav` (control), `0T-grid`, `0T-gridtxt`, `0T-txt`.
- Buildings and walls are not on feature layers at all: they go on line-weight layers `0T-035` (line of cut), `0T-025`, `0T-dashed` (overhead or hidden detail), `0T-corhl` (wall tops).

**Surveyor feature-code libraries**

- Trimble: a feature library is an `.fxl` file containing "feature codes, attributes, linework and symbology, and control codes"; Trimble ships an example `GlobalFeatures.fxl`. Points sharing a line feature code are joined, and control codes start/end lines and draw arcs, rectangles and circles. Attributes and symbols are defined in Trimble Business Center's Feature Definition Manager. — [Trimble Access feature library](https://help.fieldsystems.trimble.com/trimble-access/latest/en/feature-libraries.htm), [Trimble control codes](https://help.fieldsystems.trimble.com/trimble-access/latest/en/feature-libraries-control-codes.htm)
- Leica Infinity: layers and blocks can be taken from a DXF/DWG template, the Layer Manager chooses which survey layers go to CAD, and export is DWG or DXF. — [Leica Infinity feature coding](https://leica-geosystems.com/products/gnss-systems/software/leica-infinity/feature-coding)
- n4ce: point codes consist of a prefix (defines the feature), a string number (separates features sharing a prefix) and optional comma codes; a "Default" prefix catches unmatched codes (older manual copy). — [n4ce point coding, Scribd copy](https://www.scribd.com/document/312093693/Applications-in-CADD-n4ce-Point-Coding-and-Code-Table)
- Key TERRA-FIRMA style tools use a customisable code look-up table mapping codes to point or linear features and layers. — [Bricsys blog](https://bricsys.com/en-us/blog/land-surveyors-total-station-site-survey-to-accurate-cad-deliverable)
- Civil 3D: description keys match point codes (wildcards such as `EP*`) to set layer, point style and label style; the figure prefix database sets "the layer that a figure is drawn on, how a figure is stylized, and whether figures are created as breaklines and lot lines". — [Civil 3D description keys](https://help.autodesk.com/cloudhelp/2024/ENU/Civil3D-UserGuide/files/GUID-2DC2AA57-057B-41AC-BA2E-C893FF01A300.htm), [Civil 3D figure prefix database](https://help.autodesk.com/cloudhelp/2023/ENU/Civil3D-DevGuide/files/GUID-75549086-4C7B-49A2-BE9C-4D893AB31BE7.htm)
- Carlson SurvPC stores code libraries as `.fcl` files; US state DOTs publish their own code lists. — [Carlson feature code list](https://help.carlsonsw.com/en/survpc/main-menu/file/feature-code-list/feature-code-list.html), [NHDOT OpenRoads survey feature codes](https://dot.nh.gov/doing-business-nhdot/engineers-consultants/cadd/openroads-survey-feature-codes)
- MRWA requires point codes to start with `P` and line/string codes to be a two-character alpha code, and publishes a code list with accuracy class and "Tinable?" per code. — [MRWA Digital Ground Survey standard](https://www.mainroads.wa.gov.au/globalassets/technical-commercial/technical-library/surveying-and-geospatial-services/engineering-surveys-guidelines/digital-ground-survey-standard.pdf)

**Consistency in practice**

- RICS states there is "a lack of convention in relation to digital formatting and standards" and declines to set a default. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)

### Inferences
- Layer names in a delivered survey are an output of (field code → processing-software code table → CAD template). Two surveys from the same firm are likely consistent; two firms are not. A per-surveyor mapping profile that is learned once and reused is the practical design.
- A US-style name can be parsed structurally (`^[A-Z]{1,2}-[A-Z0-9]{4}(-[A-Z0-9]{4}){0,2}(-[NEDFTMX])?$`) and classified by major group even when minor groups are agency-specific (`FENC`, `CURB`, `TOPO`, `BLDG`, `VEGE`, `PLNT`, `ROAD`, `PVMT`, `WATR`). UK names need keyword matching instead (`contour`, `level`/`lvl`/`ht`, `tree`, `hdge`/`hedge`, `kerb`, `fence`, `wall`, `bldg`/`building`).
- The Historic England scheme shows that some layer systems encode line weight rather than feature type for buildings and walls, so layer-only classification will fail there and geometric rules are needed as a second stage.
- NCS `V-NODE-EASP` / `DASP` / `PASP` layers indicate the common US pattern of survey points as blocks carrying point number, elevation and description attributes, each on its own layer.

### Gaps
- No public, citable list of default layer names from commercial UK processing packages (n4ce, LSS, Key TERRA-FIRMA) was found. Typical UK names are therefore not evidenced beyond the Historic England list.
- Leica Captivate code-list format and default codes: not found.
- The current NCS v6 Survey/Mapping layer list could not be read (paywalled; the Autodesk-forum-hosted v5 PDF requires login). The v3.1 names are assumed, not verified, to persist.
- BS 1192:2007 layer field order and ISO 13567 field lengths: paywalled; the Wikipedia article is internally inconsistent on field lengths.
- No quantitative study of real-world layer-name consistency in survey drawings was found.

---

## 3. How elevation is encoded in practice, and common defects

### Takeaway
Elevation arrives in at least four forms (true 3D geometry, 2D geometry with an elevation property, block attributes, or plain text beside a cross), and standards explicitly permit the text form. The most frequently reported failures are drawings where everything sits at Z=0, level text that has been exploded, wrong units, and coordinates far from the origin.

### Cited Findings
- RICS separates "2D topographic survey", "3D topographic survey" and "3D contours" as distinct outputs, and allows height detail as "spot heights, annotations, 3D graphics or other". — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- Historic England puts spot levels on a text layer ("Spot levels to two decimal places with associated text"), with a separate "level point descriptor" layer, and requires index contours "to be broken to accept text". Contour polylines can therefore be split at labels. — [2009 edition copy](https://archc3d.fa.ulisboa.pt/projects/edudighe/files/MSSCH.pdf)
- NCS provides separate layers for the elevation, description and point-number attributes of survey points (`V-NODE-EASP`, `V-NODE-DASP`, `V-NODE-PASP`). — [NCS v3.1 copy](https://land8.com/wp-content/uploads/ning-data/discussions/1-1000/310-AIALayerStandards.pdf)
- Contours at zero elevation: a user reports that contours "will convert but everything is assigned a 0 elevation"; the reply is that if the elevation attribute values are 0 there is no way to recover elevations from the geometry. — [Safe community](https://community.safe.com/data-7/how-to-get-shape-files-to-convert-to-dwg-with-elevations-131)
- Exploded level text: an Autodesk forum expert notes that when contour elevation text has been exploded it "precludes any method of converting text to elevations". — [Autodesk Map 3D forum](https://forums.autodesk.com/t5/autocad-map-3d-forum/making-contours-from-spot-elevations/td-p/9860853)
- Spot heights as 2D text: a SketchUp-community workflow uses an AutoLISP routine that reads the numeric value of each text entity and creates a point at the text insertion point with that Z, then triangulates the points. — [SketchUcation: 3D terrain from 2D spot heights](https://community.sketchucation.com/post/1203558)
- Other design tools hit the same problem: "import dwg file but no elev data". — [ChiefTalk forum](https://chieftalk.chiefarchitect.com/topic/11127-import-dwg-file-but-no-elev-data)
- Revit builds a toposurface from a DWG by letting the user select the layers that hold elevation points or contours, a layer-selection approach to the same task. — [Autodesk Revit help](https://help.autodesk.com/cloudhelp/2023/ENU/Revit-Model/files/GUID-765E839D-BFD9-4A39-9648-3EC0E27B5C96.htm)
- Far-from-origin coordinates in SketchUp: with "Preserve drawing origin" checked, survey geometry lands far from the SketchUp origin (one report of about 451 miles); SketchUp can store large coordinates but display shows jitter and artefacts; stray distant geometry and blocks with far insertion points trigger the "extremely far from the model origin" warning. — [SketchUp forum: preserving drawing origin](https://forums.sketchup.com/t/autocad-to-su-import-preserving-drawing-origin/116228), [SketchUp forum: coordinates too far from the origin](https://forums.sketchup.com/t/coordinates-too-far-from-the-origin/345525), [SketchUp forum: real world coordinates](https://forums.sketchup.com/t/real-world-coordinates/340782)
- Unit mismatch: a survey DWG imported with the wrong unit (inches assumed as feet) lands far from the origin and at the wrong size; advice is to match the import unit to the unit the DWG was drawn in. — [SketchUp forum: trouble importing DWG site plan](https://forums.sketchup.com/t/having-trouble-importing-dwg-site-plan/100455)
- Large survey DWGs can crash SketchUp on import. — [SketchUp forum: crash importing DWG site survey](https://forums.sketchup.com/t/su-pro-crashed-when-importing-dwg-site-survey/276986)
- Parser-side behaviour that shapes how defects surface (GDAL DXF driver): closed polylines are read as LINESTRING unless `DXF_CLOSED_LINE_AS_POLYGON` is set (GDAL 3.10+); splines, arcs and ellipses are tessellated to linestrings; block INSERTs are exploded by default (`DXF_INLINE_BLOCKS=TRUE`); ATTRIB is treated as TEXT; text inside blocks is returned as separate features; default text encoding is ANSI_1252 unless `$DWGCODEPAGE` is recognised; "DXF files are considered to have no georeferencing information". — [GDAL DXF driver](https://gdal.org/en/stable/drivers/vector/dxf.html)
- ezdxf's documentation recommends Shapely to detect invalid HATCH polygons, since ezdxf does not detect every problem (for example overlapping polygons). — [ezdxf geo add-on](https://ezdxf.readthedocs.io/en/stable/addons/geo.html)
- British National Grid: the official OSGB36/ETRS89 transformation is OSTN15 (about 0.03 m level), whereas a simple Helmert transformation can be in error by up to about 3.5 m. — [OS guide: OSTN15](https://docs.os.uk/more-than-maps/deep-dive/a-guide-to-coordinate-systems-in-great-britain/from-one-coordinate-system-to-another-geodetic-transformations/national-grid-transformation-ostn15-etrs89-osgb36), [epsg.io EPSG:27700](https://epsg.io/27700)

### Inferences
- An ingestion stage should detect the elevation encoding per file before doing anything else. A workable test order: (1) fraction of polylines/points with non-zero Z or non-zero `elevation`; (2) presence of INSERTs with numeric attributes; (3) numeric TEXT/MTEXT matching a level pattern (for example `^\d{1,4}\.\d{2,3}$`) near POINT entities, crosses or block insertions; (4) none of these, in which case the file is "2D only, no recoverable levels" and should be rejected or routed to manual input.
- Typical UK easting/northing magnitudes (hundreds of thousands of metres) are a strong signal of national-grid coordinates; the pipeline should translate to a local origin, store the offset, and never rely on SketchUp to hold national-grid coordinates.
- Units cannot be trusted from `$INSUNITS` alone; plausibility checks (building footprints of 20 to 2,000 m², level values in a plausible range, kerb widths) are a sensible cross-check. This is design reasoning, not a sourced fact.
- Contours broken for labels mean contour polylines must be re-joined by endpoint proximity and matching elevation before use.
- Text-to-point association needs a nearest-neighbour search with a distance cap scaled to text height, and a tie-break by layer, because the text insertion point is offset from the surveyed point.

### Gaps
- No source quantifies how often surveys are delivered 2D-only, with Z=0, or with text-only levels.
- Duplicated linework, unclosed building polylines, splines used for contours, and proxy/Civil 3D AEC objects as defects in survey DWGs: I found no citable discussion specific to surveys; these are widely assumed but unevidenced here.
- How DWG stores coordinate system metadata (GEODATA object) and how often surveyors populate it: not found.
- Whether SketchUp's DWG importer honours 2D polyline `elevation` values consistently: not verified.

---

## 4. Tree survey conventions (BS 5837 and equivalents)

### Takeaway
BS 5837:2012 remains the current UK standard (a revision has been in consultation since August 2024 and I found no evidence it has been published). It yields per-tree stem diameter, four cardinal crown radii, height, category and a root protection area, but these usually arrive as a separate schedule or a separate arboricultural drawing, not as attributes inside the topographic DWG.

### Cited Findings
- BSI lists "BS 5837:2012 Trees in relation to design, demolition and construction. Recommendations" as current and under review, published 30 April 2012. — [BSI Knowledge](https://knowledge.bsigroup.com/products/trees-in-relation-to-design-demolition-and-construction-recommendations)
- A draft for public comment was published on 16 August 2024, with consultation to 16 October 2024; an April 2025 publication was a stated target at that time. — [Arboricultural Association BS 5837 workshop paper](https://trees.org.uk/Trees.org.uk/media/Trees-org.uk/Documents/Conference24/BS-5837-Workshop-Content.pdf), [BSI standards development project](https://standardsdevelopment.bsigroup.com/projects/9022-07743)
- A council supplementary planning document dated February 2026 still cites BS 5837:2012. — [Bassetlaw Trees and Development SPD](https://www.bassetlaw.gov.uk/media/cqylikrp/trees-and-development-spd.pdf)
- Survey data recorded per tree in a BS 5837 survey: stem diameter at breast height, crown spread "given as a radial measurement of cardinal points from the stem", age class, condition comments and BS 5837 category; categories are A, B, C and U, each of A to C with sub-categories. — [gov.uk hosted tree survey explanatory notes, June 2024](https://assets.publishing.service.gov.uk/media/66b20e18ab418ab055593375/Tree_Survey_and_Impact_Assessment_June_2024_Appendix_2_-_Explanatory_Notes.pdf)
- Stem diameter is measured at 1.5 m above ground and the root protection area uses a 12 times multiplier (as summarised by the Arboricultural Association). — [Arboricultural Association BS 5837 workshop paper](https://trees.org.uk/Trees.org.uk/media/Trees-org.uk/Documents/Conference24/BS-5837-Workshop-Content.pdf)
- RICS notes that a BS 5837:2012 survey "requires additional survey work including survey of all individual trees with trunk girth greater than 74mm, when measured at 1m above ground level", and that if BS 5837 is selected it overrides the RICS tree table. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf). This wording (girth, 1 m) conflicts with the arboricultural summaries above (diameter, 1.5 m); treat the RICS sentence as a loose paraphrase.
- RICS offers two presentation options for trees: details "annotated on drawing" or trees "numbered with details provided in a schedule". — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)
- How BS 5837 data appears in CAD, from one arboricultural tool's documented DXF export (OTISS), by layer: `Tree_Location` (small circle for the trunk), `Tree_CrownSpread` (asymmetric shape from N, E, S, W radii; polygon for groups and hedges), `Tree_Reference` (tree number text), `Tree_Text` (multi-line text built from chosen fields), `Tree_RPA_Outline` (circle), `Tree_RPA_Hatch`, `Tree_RPA_Polygon` (12-sided adjustable polygon), plus shadow arcs sized by tree height. Colour follows the retention category. Drawing unit is selectable as metres or millimetres. The export is DXF only and is merged into the base drawing at 0,0 on a shared coordinate system. — [OTISS BS5837 CAD DXF help](https://www.otiss.co.uk/support/help/caddxf-bs5837/)
- Other routes named by the same source: KeyTREE (AutoCAD add-on, imports KML with measured data, tree points and group/hedge polygons), Qarb (CSV) and PT-Mapper (DXF or CSV). — [OTISS BS5837 CAD DXF help](https://www.otiss.co.uk/support/help/caddxf-bs5837/)
- Heritage convention: trees plotted as up to four components (base, bole, canopy/spread and envelope), bole plotted at 1.5 m above ground and hatched solid, trees under 5 m layered separately, canopy per tree on one layer and group envelope on another. — [Historic England 2009 edition copy](https://archc3d.fa.ulisboa.pt/projects/edudighe/files/MSSCH.pdf)
- US: ALTA/NSPS does not require trees to be located unless the contract says so. — [ALTA/NSPS 2026 text](https://altalandsurvey.com/wp-content/uploads/2026/05/2026-ALTA-NSPS-Standards.pdf)

### Inferences
- A tree in a UK topographic DWG is most often a symbol block or circle (trunk) plus a larger circle or cloud (canopy), with a nearby text label; height, species and stem diameter are only present if the client ticked those RICS options or a BS 5837 survey was commissioned.
- The pipeline should accept an optional tree schedule (CSV/XLSX keyed by tree number) and join it to tree references in the drawing by number, falling back to geometric defaults (canopy radius from the drawn circle; height from a default ratio) when the schedule is absent.
- Four cardinal radii imply an asymmetric canopy; a 3D proxy can be generated from N/E/S/W radii plus height and first-branch height, while a single canopy circle only supports a symmetric proxy.
- Layers containing `RPA` are constraint graphics, not physical objects, and should be excluded from 3D geometry or shown as a ground overlay.

### Gaps
- BS 5837:2012 itself is paywalled; exact clause wording, the multi-stem formula and any RPA cap were not verified from the standard.
- Whether the BS 5837 revision was published in 2025 or 2026: no confirming BSI page found. Verify before the report states the current edition as fact.
- KeyTREE and ArborCAD block attribute tag names: not found.
- US and Australian equivalents for tree survey data (for example AS 4970 "Protection of trees on development sites", ISA/ANSI A300 practice): not researched; no sources retrieved.

---

## 5. Parsing toolchain: capabilities, licensing and limits

### Takeaway
For an automated pipeline outside a CAD package, the dependable pattern is DWG → DXF via the ODA File Converter (or LibreDWG where GPL and incomplete coverage are acceptable), then DXF parsing with ezdxf, which gives full access to layers, blocks, attributes and elevations under an MIT licence. GDAL is a useful secondary reader but flattens CAD semantics, and Autodesk's cloud APIs are the only route that uses the genuine AutoCAD engine.

### Cited Findings

**ezdxf (Python)**

- MIT licence; requires Python 3.11 or later; read/write for DXF R12, R2000, R2004, R2007, R2010, R2013 and R2018; read-only for R13/R14 and pre-R12; ASCII and binary DXF; retains third-party content. — [ezdxf README](https://github.com/mozman/ezdxf)
- It does not read or write DWG itself and "is not a CAD kernel"; the documentation points to the ODA File Converter for DWG. — [ezdxf introduction](https://ezdxf.readthedocs.io/en/stable/introduction.html)
- `ezdxf.addons.odafc` wraps an installed ODA File Converter: `readfile()` converts DWG to a temporary DXF and loads it, `export_dwg()` writes DWG, `convert()` converts between files. On Linux the converter GUI may need `xvfb` to stay headless; on Windows the GUI is suppressed; no macOS solution is documented. — [ezdxf odafc add-on](https://ezdxf.readthedocs.io/en/stable/addons/odafc.html)
- `ezdxf.recover.readfile()` loads structurally damaged ASCII DXF files, repairs what it can and returns an auditor; `ezdxf audit` is the command-line equivalent. — [ezdxf recover](https://ezdxf.readthedocs.io/en/stable/drawing/recover.html)
- Entity queries filter by type and attribute, e.g. `msp.query('LINE CIRCLE[layer=="construction"]')`, with a case-insensitive option; layer is read from `e.dxf.layer`. — [ezdxf query](https://ezdxf.readthedocs.io/en/stable/tasks/query.html)
- The `geo` add-on exposes entities through `__geo_interface__` (`geo.proxy(entity)`), so they can be passed to Shapely's `shape()`. Other add-ons: `iterdxf` for files too large for memory, `r12writer` for fast R12 output, `meshex` for STL/OFF/OBJ mesh exchange, `MTextExplode`, `text2path`. — [ezdxf geo add-on](https://ezdxf.readthedocs.io/en/stable/addons/geo.html), [ezdxf README](https://github.com/mozman/ezdxf)
- Version 1.4.3 was the latest packaged version seen. — [Debian sources: ezdxf 1.4.3](https://sources.debian.org/src/ezdxf/1.4.3-1/docs/source/tutorials/geo.rst)

**ODA File Converter and ODA SDKs**

- A free-to-download tool "for converting between different versions of .dwg and .dxf", with GUI and command-line interfaces; inputs are source directory, target directory, input filter, output version/type, a recurse flag and an audit flag (audit/repair applied to each file as it loads). Builds exist for Linux x64 (GLIBC 2.28+), macOS 13+ and Windows 10+ x64. — [ODA File Converter](https://www.opendesign.com/guestfiles/oda_file_converter)
- Licensing: the ODA Community User Agreement (09-2025) grants a limited, non-exclusive licence for community applications and does not permit reselling or distributing them as part of a commercial application. ODA membership tiers differ on redistribution, and web/SaaS use is not allowed under the Commercial tier but is under Sustaining (search-summary reading of ODA's pricing page). — [ODA Community User Agreement](https://www.opendesign.com/agreements/2025/en/ODA%20Community%20User%20Agreement%2009-2025.pdf), [ODA pricing](https://www.opendesign.com/pricing.md)
- GDAL can read "most versions of AutoCAD DWG" and DGN v8 only when built against the proprietary ODA Platform (formerly Teigha); this is not in default builds. — [GDAL DWG driver](https://gdal.org/en/stable/drivers/vector/dwg.html), [GDAL ODA build notes](https://gdal.org/en/stable/drivers/vector/oda.html)

**LibreDWG (GNU)**

- Licensed GPL version 3 or later. The README states the reader "can read all DWG versions, just some very advanced R2010+ objects with missing plugins fail to read and are skipped over", and that the writer can write all versions. Tools include DXF and JSON converters, SVG and PostScript conversion, `dwggrep` and `dwglayer`. — [LibreDWG README](https://raw.githubusercontent.com/LibreDWG/libredwg/master/README)
- Releases are labelled beta; the NEWS file lists 0.15 dated 2026-11-28 and 0.14 dated 2026-06-27, with many object types still moving between "debugging", "unstable" and "stable". — [LibreDWG NEWS](https://raw.githubusercontent.com/LibreDWG/libredwg/master/NEWS)
- `dwg2dxf` 0.14 can write DXF as r12, r14, r2000, r2004, r2007, r2010, r2013 or r2018. — [openSUSE man page: dwg2dxf](https://manpages.opensuse.org/Tumbleweed/libredwg-tools/dwg2dxf.1.en.html)
- LibreDWG's own build notes list ODAFileConverter "for doing cross-checks", i.e. the project validates against ODA output. — [LibreDWG README](https://raw.githubusercontent.com/LibreDWG/libredwg/master/README)

**GDAL/OGR**

- DXF driver: reads files from all recent AutoCAD versions and writes AutoCAD 2004 format; binary DXF reading was added in GDAL 3.12. All entities are exposed as one "entities" layer with fields `Layer`, `PaperSpace`, `SubClasses`, `Linetype`, `EntityHandle`, `Text`; with `DXF_INLINE_BLOCKS=FALSE`, INSERTs become points with `BlockName`, `BlockScale`, `BlockAngle` and `BlockAttributes`. HATCH becomes POLYGON, 3DFACE becomes POLYGON, polyface meshes become POLYHEDRALSURFACE, and 3DSOLID/REGION/SURFACE are skipped by default. — [GDAL DXF driver](https://gdal.org/en/stable/drivers/vector/dxf.html)
- The built-in open-source CAD (DWG) driver is read-only and based on libopencad, whose README shows read support only for DWG R15 (AutoCAD 2000) with basic geometry and layers, and no support for R13/R14 or R17+. — [GDAL CAD driver](https://gdal.org/en/stable/drivers/vector/cad.html), [libopencad README](https://github.com/sandyre/libopencad)

**Autodesk Platform Services**

- Model Derivative's supported-translations table lists DWG and DXF as inputs that translate to viewer formats (SVF/SVF2, thumbnails), not as a DWG-to-DXF path. — [APS Model Derivative supported translations](https://aps.autodesk.com/en/docs/model-derivative/v2/supported-translations)
- Design Automation for AutoCAD runs scripts against the AutoCAD core engine in the cloud; a community example shows an activity running `accoreconsole.exe` with a script containing `DXFOUT` to convert DWG to DXF (unconfirmed as an official pattern). — [APS Design Automation docs](https://aps.autodesk.com/en/docs/design-automation/v3), [Stack Overflow mirror](https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/questions/62523572/convert-dwg-to-dxf-using-api-v3-and-net)
- APS announced in December 2025 that pricing for the Model Derivative and Automation APIs would increase and that some previously free activities would be billed. — [APS blog: business model evolution](https://aps.autodesk.com/blog/aps-business-model-evolution)

**JavaScript and Ruby**

- `dxf-parser` (npm) reads DXF into a JavaScript object; supports header, most 2D entities, layers, block table and inserts, text and some MTEXT, and some XData; does not support 3DSolids, leaders and less common entities. — [dxf-parser](https://github.com/gdsestimating/dxf-parser)
- Ruby gems exist but are old and small: `dxf` 0.3.1 (last release March 2015), `dxf_io` 0.1.1 (MIT, tested against AutoCAD 2008 DXF), `dxf-in-ruby` and `aurora-dxf` (2014). — [rubygems: dxf](https://rubygems.org/gems/dxf), [rubygems: dxf_io](https://rubygems.org/gems/dxf_io), [ruby-dxf](https://github.com/bfoz/ruby-dxf)

**LandXML**

- LandXML 1.2 (2008-07-29) is the latest released version; 2.0 has existed as a 2014 working draft and had not been finalised as of 2025. — [Wikipedia: LandXML](https://en.wikipedia.org/wiki/LandXML)
- Civil 3D documents its supported LandXML import/export data (including CgPoint elements), and Trimble Business Center documents LandXML import. — [Civil 3D LandXML support](https://help.autodesk.com/cloudhelp/2024/ENG/Civil3D-UserGuide/files/GUID-4D10ABA5-5EA0-41A8-BB61-C3F446CE7C6B.htm), [Trimble Business Center LandXML import](https://help.fieldsystems.trimble.com/tbc/1009.htm)

**PDF vector extraction**

- PyMuPDF `Page.get_drawings()` returns a page's vector graphics as a list of path dictionaries; it ignores optional-content (layer) visibility and "always returns all paths"; the documentation concedes that "interpreting vector graphics can be challenging". — [PyMuPDF drawing recipes](https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html)
- pdfplumber exposes `.lines`, `.rects` and `.curves` objects (built on pdfminer.six), is read-only and has no OCR. — [pdfplumber](https://github.com/jsvine/pdfplumber)
- Autodesk's own PDF import guidance shows the losses to expect from CAD-generated PDFs: circles and ellipses may arrive as many short segments and must be inferred; B-splines are inferred from Bézier curves; dashed lines may be separate segments needing reconstruction. — [Autodesk: PDF import guidance](https://www.autodesk.com/blogs/autocad/pdf-import-guidance-working-with-pdf-and-autocad-dwg-data/)

**CRS handling**

- PROJ/pyproj define EPSG:27700 (OSGB36 / British National Grid) with the OSTN15 NTv2 grid; if the grid file is not installed PROJ can fall back to a low-accuracy "ballpark" transformation. — [epsg.io EPSG:27700](https://epsg.io/27700), [OS guide: OSTN15](https://docs.os.uk/more-than-maps/deep-dive/a-guide-to-coordinate-systems-in-great-britain/from-one-coordinate-system-to-another-geodetic-transformations/national-grid-transformation-ostn15-etrs89-osgb36), [QGIS user list, May 2026](https://lists.osgeo.org/pipermail/qgis-user/2026-May/056266.html)

### Inferences
- Recommended conversion ranking for an automated pipeline, on the evidence above: (1) ODA File Converter, headless via `xvfb`, called through `ezdxf.addons.odafc`, because it is what both ezdxf and LibreDWG themselves rely on for DWG; (2) Autodesk Design Automation with a `DXFOUT` script where genuine-AutoCAD fidelity is needed (Civil 3D objects, proxies) and per-job cost is acceptable; (3) LibreDWG `dwg2dxf` as an open-source fallback, accepting beta status and GPLv3; (4) GDAL's libopencad driver only for AutoCAD 2000-format files. Asking the user to supply DXF directly is the zero-dependency fallback and matches RICS's suggested exchange format.
- The ODA File Converter's licence terms are a product risk for a hosted or redistributed tool; the Community agreement language suggests it cannot be bundled into a commercial product, so a commercial deployment likely needs ODA membership or the Autodesk route. This needs a legal read, not an engineering one.
- ezdxf should be the primary parser, and it can also write the hand-off DXF (to my knowledge it writes 3DFACE and MESH entities, but I did not verify that in its documentation during this research). Classification needs things GDAL discards or flattens: block names with attributes, polyline `elevation` versus vertex Z, text height and insertion points, layer table properties, and model space versus paper space separation.
- PDF input should be a degraded mode: geometry only (no layers unless optional content groups are present, no Z, no blocks), scale derived from the title block or a known dimension, and text recovered separately. A scanned raster PDF should be treated as tracing input for a human, not as an automated source.
- GPLv3 (LibreDWG) and GPL (CGAL, section 6) components are fine as separate command-line processes in a pipeline but constrain linking into a proprietary SketchUp extension.

### Gaps
- No independent benchmark comparing DWG-to-DXF fidelity across ODA File Converter, LibreDWG and AutoCAD was found; the ranking above is inference.
- ODA File Converter's own EULA text (as distinct from the Community User Agreement) and an explicit statement on server-side or automated use were not found.
- Exact DWG versions supported by the ODA File Converter were not stated on the page read.
- Current APS pricing for Design Automation: not found (console sign-in required).
- A maintained Python LandXML parser, and whether GDAL has any LandXML driver: not found in this research. LandXML 1.2 is plain XML against a public schema, so a custom reader is feasible (inference).
- Inkscape command-line PDF-to-SVG/DXF conversion and raster vectorisation tools (potrace, AutoTrace, OpenCV-based line detection): not researched; no sources retrieved.
- Whether a SketchUp Ruby extension can use SketchUp's native DWG importer programmatically with options, and the availability of a usable Ruby DXF reader inside SketchUp's embedded Ruby: not verified.

---

## 6. Geometry processing libraries downstream, and export to formats SketchUp reads

### Takeaway
A permissively licensed stack exists for every step: Shapely/GEOS for 2D cleaning and polygon triangulation, startinpy or SciPy for terrain TINs, and trimesh for writing COLLADA, OBJ or glTF. The two classic constrained-triangulation engines carry licence constraints (CGAL is largely GPL; Shewchuk's Triangle is not free for commercial use). SketchUp imports DWG/DXF, COLLADA, STL, 3DS and DEM on paid tiers, so COLLADA or a 3D DXF is the natural hand-off unless geometry is built directly through the Ruby API.

### Cited Findings
- SketchUp's official format table: CAD (`.dwg`, `.dxf`) import and export on Go, Pro and Studio; COLLADA (`.dae`) import and export on Go, Pro and Studio; STL import and export on all tiers including Free; 3DS import and export and DEM (`.dem`, `.ddf`) import on Go, Pro and Studio; OBJ, FBX, KMZ, XSI and VRML are listed as export; IFC is Pro and Studio; glTF and USDZ are Pro and Studio. — [SketchUp help: using SketchUp data with other modeling programs](https://help.sketchup.com/en/sketchup/using-sketchup-data-other-modeling-programs-or-tools)
- startinpy (TU Delft, Hugo Ledoux): "a library for modelling and processing 2.5D terrains using a (2D) Delaunay triangulation"; Rust core with robust arithmetic; incremental insertion and deletion of points; interpolation by TIN, natural neighbour, IDW and Laplace; output to OBJ, PLY, GeoJSON and CityJSON; works with laspy, rasterio and meshio. — [startinpy](https://github.com/hugoledoux/startinpy)
- Shapely 2.1.0 added `shapely.constrained_delaunay_triangles(geometry)`, which triangulates polygons while keeping polygon edges as triangle edges; it returns triangles only for polygonal input (a MultiPoint returns an empty collection). — [Shapely docs](https://shapely.readthedocs.io/en/stable/reference/shapely.constrained_delaunay_triangles.html)
- CGAL: since release 4.0 it is dual GPL/LGPL v3+; "the Kernel and Support libraries are under the LGPL, and most geometric algorithms and data structures are under the GPL"; commercial licences are sold by GeometryFactory. — [CGAL licence](https://www.cgal.org/license.html)
- Triangle (Shewchuk): free for private, research and institutional use but "may not be sold or included in commercial products without a license". — [Triangle home page](https://www.cs.cmu.edu/~quake/triangle.html)
- trimesh exports GLB/glTF, binary STL, binary PLY, ASCII OFF, OBJ and COLLADA. — [trimesh](https://github.com/mikedh/trimesh)
- PyVista `PolyData.save` selects format by extension; extensions listed include `.ply`, `.vtp`, `.stl`, `.vtk`, `.obj`. — [PyVista PolyData.save](https://docs.pyvista.org/api/core/_autosummary/pyvista.PolyData.save.html)
- ezdxf has a `meshex` add-on "for exchanging meshes with other tools as STL, OFF or OBJ files" and an `r12writer` add-on for writing basic DXF entities quickly. — [ezdxf README](https://github.com/mozman/ezdxf)
- GDAL's DXF writer emits POLYLINE when elevation varies and LWPOLYLINE otherwise, writes one OGR layer but many DXF layers, and writes AutoCAD 2004 format. — [GDAL DXF driver](https://gdal.org/en/stable/drivers/vector/dxf.html)
- MRWA's deliverable set is direct precedent for a TIN in DXF: a "3D DXF of TIN terrain model (ground surface)" built from strings and breaklines, with a maximum triangle side length. — [MRWA Digital Ground Survey standard](https://www.mainroads.wa.gov.au/globalassets/technical-commercial/technical-library/surveying-and-geospatial-services/engineering-surveys-guidelines/digital-ground-survey-standard.pdf)

### Inferences
- Terrain from a survey needs a constrained triangulation in which contours, kerb lines, tops and bottoms of banks and wall bases are breaklines. startinpy as documented is an unconstrained 2.5D Delaunay; Shapely's constrained function works on polygons, not on point sets with internal breaklines. A truly constrained TIN therefore needs CGAL (GPL), Triangle (non-commercial) or a workaround such as densifying breaklines before an unconstrained Delaunay. This is a real design decision for the pipeline, driven by licensing.
- Two integration shapes are possible: (a) an external Python stage that emits DAE or 3D DXF for SketchUp to import, or (b) a neutral intermediate (JSON of classified features with 3D coordinates) consumed by a SketchUp Ruby extension that creates groups, tags and components natively. Option (b) preserves semantics (tags per feature class, tree components, editable faces) that mesh formats lose. This is my assessment, not a sourced finding.
- COLLADA is the safest mesh import across SketchUp Go/Pro/Studio; OBJ appears in the official table as export, so OBJ import should not be assumed.
- GDAL grid interpolation and scipy.spatial (Delaunay, cKDTree for text-to-point association) are obvious supporting tools but were not specifically researched.

### Gaps
- Open3D write formats, GDAL grid interpolation methods and scipy.spatial capabilities: not verified from documentation in this research.
- Whether startinpy supports constrained edges/breaklines in current releases: not confirmed; the README describes only Delaunay triangulation.
- GEOS version required for Shapely's constrained triangulation, and its Z-coordinate handling: not stated on the page read.
- SketchUp importer behaviour for COLLADA at survey scale (face counts, smoothing, unit handling) and current import limits: not researched.
- IFC as a hand-off into SketchUp (IfcSite/IfcGeographicElement) and Python IFC writers: not researched.

---

## 7. Classification strategies for messy layers

### Takeaway
Every documented approach is a rule table keyed on layer name or feature code, with the user confirming the mapping; large-scale academic work uses the same trick (layer and block metadata from standardised drawings) to generate training labels. I found no open-source project that classifies topographic survey DWGs into terrain, building, wall, tree and road classes.

### Cited Findings
- Survey software classifies by code table: Civil 3D description keys match codes with wildcards (a point coded `EP1` matches key `EP*`) to assign layer and style, and the figure prefix database decides layer and whether a line is a breakline. — [Civil 3D description keys](https://help.autodesk.com/cloudhelp/2024/ENU/Civil3D-UserGuide/files/GUID-2DC2AA57-057B-41AC-BA2E-C893FF01A300.htm), [Civil 3D figure prefix database](https://help.autodesk.com/cloudhelp/2023/ENU/Civil3D-DevGuide/files/GUID-75549086-4C7B-49A2-BE9C-4D893AB31BE7.htm)
- MRWA's code list carries a per-code "Tinable?" flag, i.e. a rule table stating which features participate in the ground surface. — [MRWA Digital Ground Survey standard](https://www.mainroads.wa.gov.au/globalassets/technical-commercial/technical-library/surveying-and-geospatial-services/engineering-surveys-guidelines/digital-ground-survey-standard.pdf)
- Revit's toposurface-from-import asks the user to select which DWG layers supply elevation points. — [Autodesk Revit help](https://help.autodesk.com/cloudhelp/2023/ENU/Revit-Model/files/GUID-765E839D-BFD9-4A39-9648-3EC0E27B5C96.htm)
- Tygron (3D urban planning platform) documents matching DXF features to building functions using the `LAYER` attribute. — [Tygron wiki](https://support.tygron.com/wiki/How_to_automatically_match_AutoCAD_Layers_to_Buildings)
- ArchCAD-400K (Luo, Liu et al., arXiv 2503.22346, 2025): 413,062 chunks from 5,538 standardised architectural CAD drawings, annotated by an engine that uses "intrinsic attributes" of systematically archived drawings to generate labels automatically; a search summary of the paper body describes regex matching of layer names to semantic classes. It covers architectural drawings, not surveys. — [arXiv abstract](https://arxiv.org/abs/2503.22346), [arXiv PDF](https://arxiv.org/pdf/2503.22346)
- An ISPRS 2018 paper classifies spaces from DXF floor plans using geometry and topology rather than layer names (primitive extraction, then space generation, then semantic classification). — [ISPRS Archives XLII-4, 2018](https://isprs-archives.copernicus.org/articles/XLII-4/591/2018/isprs-archives-XLII-4-591-2018.pdf)
- A US patent on indoor map creation assigns each CAD entity by default to a "miscellaneous" or "unclassified" layer pending processor or user classification. — [US 11,520,948](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11520948)
- Geometric conventions that standards themselves supply as classification cues: a tree is "a centre point with trunk diameter, spread diameter"; buildings are "detailed at plinth line"; kerbs have "top of kerb" and "channel line" strings. — [RICS PDF](https://www.rics.org/content/dam/ricsglobal/documents/standards/measured_surveys_of_land_buildings_and_utilities_3rd_edition_rics.pdf)

### Inferences
- A layered classifier is the defensible design: (1) exact match against known standards (the NCS and Historic England lists in section 2); (2) regex/keyword match on normalised layer names; (3) block-name match (for example names containing `TREE`, `MH`, `IC`, `LP`, `GULLY`); (4) geometric heuristics (closed polyline with plausible area and near-orthogonal corners = building candidate; small circle concentric with larger circle = trunk plus canopy; long parallel offset pairs about 100 to 150 mm apart = kerb); (5) text proximity for levels and labels; (6) an explicit "unclassified" bucket surfaced to the user. Every stage should record its rule and a confidence so an evaluator can audit it.
- Because most evidence shows human confirmation of layer mapping (Revit, Tygron, Civil 3D templates), the minimum-steps goal is best served by an auto-proposed mapping that the user confirms once, saved as a reusable profile per surveyor.
- Ground truth for evaluating classification can be produced the ArchCAD-400K way: take drawings that follow a known layer standard, derive labels from layers, then scramble or strip layer names to test the geometric fallback.

### Gaps
- No published accuracy figures for rule-based layer classification on survey drawings.
- No open-source repository converting topographic survey DXF to classified 3D features was found; the search was limited and not exhaustive.
- The claim that ArchCAD-400K uses regex on layer names comes from a search summary of the PDF, not from the abstract; verify in the paper before citing it as fact.
- Machine-learning approaches specific to site plans or survey drawings (symbol spotting for trees or manholes): not found.

---

## 8. Open data sources for test fixtures

### Takeaway
Openly licensed terrain ground truth is easy to obtain (Environment Agency 1 m LiDAR in England, USGS 3DEP in the US, OS Terrain 50 in Great Britain), but genuinely open-licensed surveyor-produced topographic DWG files are scarce. Realistic fixtures will mostly have to be synthesised or obtained with permission.

### Cited Findings
- OS Terrain 50 is an OS OpenData product, free to view, download and use for commercial, educational and personal purposes; it is supplied as grid (ASC) and contour data (Shapefile, GML). — [OS Terrain 50 product page](https://www.ordnancesurvey.co.uk/products/os-terrain-50), [OS Terrain 50 documentation](https://docs.os.uk/os-downloads/height-and-imagery/os-terrain-50)
- OS OpenMap Local is available in Shapefile and GML under the OS OpenData licence (Open Government Licence); no DWG option is listed. — [EDINA Digimap OS products](https://digimap.edina.ac.uk/help/our-maps-and-data/os_products/)
- OS MasterMap Topography Layer is licensed, not open; free sample data in GML 3.2 covers three areas (Exeter, Newport, Inverness) under OS's Data Exploration licence. Academic users can obtain it in DWG via Digimap under the Digimap licence. — [OS MasterMap Topography Layer documentation](https://docs.os.uk/os-downloads/topography/os-mastermap-topography-layer), [OS sample data](https://os.uk/customers/businesses/sample-data), [EDINA Digimap OS products](https://digimap.edina.ac.uk/help/our-maps-and-data/os_products/)
- Environment Agency National LIDAR Programme: 1 m resolution elevation data for England; the composite DTM is published under the Open Government Licence with attribution, via Defra Data Services. The 2020 composite record has been retired in favour of a newer composite covering more than 88% of England at 1 m. — [data.gov.uk LIDAR Composite DTM 1m](https://www.data.gov.uk/dataset/lidar-composite-dtm-2020-1m), [Defra Data Services Platform](https://environment.data.gov.uk/dataset/9ba4d5ac-d596-445a-9056-dae3ddec0178)
- USGS 3DEP 1-metre DEMs are public domain; coverage is partial and expanding where QL2 or better lidar exists. — [data.gov: USGS 3DEP 1 meter DEM](https://catalog.data.gov/dataset/1-meter-digital-elevation-models-dems-usgs-national-map-3dep-downloadable-data-collection)
- OpenStreetMap data is licensed under the Open Data Commons Open Database License (ODbL). — [OpenStreetMap copyright](https://www.openstreetmap.org/copyright)
- Coventry City Council publishes a "Topographical Survey (DWG file - 3D)" download; its licence was not confirmed. — [Coventry City Council](https://www.coventry.gov.uk/downloads/download/7906/topographical-survey-dwg-file-3d-)
- CAD-library sites host free-to-download topographic survey DWGs (titles include a survey with 0.25 m contour detail and one with data points, elevations and tree markers); no open licence was shown in the listings. — [DesignsCAD: 0.25 m contour survey](https://designscad.com/downloads/918sqm-topographic-survey-with-0-25m-contour-details/), [DesignsCAD: data points with elevations and tree markers](https://designscad.com/downloads/topographical-survey-data-points-with-elevations-and-tree-markers/)
- Tree survey reports and drawings submitted with UK planning and infrastructure applications are published as PDF. — [example: Planning Inspectorate tree survey PDF](https://infrastructure.planninginspectorate.gov.uk/wp-content/ipc/uploads/projects/EN070005/EN070005-001456-8.97%20Turf%20Hill%20Tree%20Survey.pdf)

### Inferences
- A synthetic fixture generator is the most controllable test source: sample real terrain from open LiDAR, derive contours and spot levels, add OSM or OS OpenMap building footprints and roads, then write DXF variants with ezdxf that reproduce each defect class from section 3 (Z=0, text-only levels, exploded blocks, broken contours, national-grid coordinates, millimetre units, NCS versus UK layer names). The LiDAR DTM then serves as ground truth for terrain error, and the source footprints as ground truth for classification.
- Planning-portal PDFs are a realistic test set for the PDF-degraded mode, subject to copyright on the drawings themselves.
- ODbL share-alike obligations apply to databases derived from OSM; fixtures built from OSM should be kept and licensed separately from proprietary code.

### Gaps
- No repository of openly licensed (for example CC-BY or OGL) surveyor-produced topographic survey DWG/DXF files was found.
- Licence terms of the Coventry DWG and the CAD-library files: not verified; do not redistribute without checking.
- Autodesk Civil 3D tutorial datasets and vendor sample survey jobs (Trimble, Leica) as possible fixtures: not researched.
- LandXML sample surfaces and CSV point-file samples with field codes: not researched.
