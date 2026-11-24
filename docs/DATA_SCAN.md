# Space data scan (2026-11-22)

What open data exists for the Moon, Mars and their Earth counterparts beyond what the engine had, which of it is now in
the download list, and what was found and left out, with an address and size so that adding it later is one `Dataset`
line, a reader and a `Source`. Only data with values (maps, grids, catalogues, tables) is listed; pictures and imagery
are left out unless noted.

**How it was looked for.** Archive listings: the USGS planetary maps store (`mosaic/`, 18,844 files, 7.5 TB), the
Astropedia catalogue (4,866 Moon and 206 Mars entries), the 40 products of NASA Goddard's PGDA, the PDS Geosciences
Node folders, JAXA DARTS and the ESA archives. Repository searches: Zenodo (29 searches, 257 records), DataCite (65
searches, 672 datasets from Figshare, Dryad, Mendeley Data, Harvard and other Dataverses, Science Data Bank, PANGAEA,
GFZ, the Open University and university repositories) and NASA's CMR for Earth (20 searches, 95 collections). Before
a reader was written, each file was looked into with range requests (header, label, zip listing or attribute table,
a few hundred kB). Files under about 25 MB were downloaded whole.

**Status words.** *on disk*: downloaded and read by the engine. *header seen*: header, label or listing read, and the
reader tested on a made-up file in that layout. *listed*: address and size from the archive's own listing, not opened.
*found*: found in a search, with the record's address. Its files were not checked unless a size is given.

## 1. Added to the download list in this round

| Group | id | Body | What | MB | Status |
|---|---|---|---|---|---|
| Composition | `moon_minerals` | Moon | Kaguya mineral maps, 4 px/deg, 50 S–50 N: FeO, olivine, two pyroxenes, plagioclase, optical maturity, nanophase iron | 18 | on disk |
| | `moon_minerals_59m` | Moon | the same maps at 59 m | 339,750 | listed |
| | `mars_minerals` | Mars | OMEGA spectral maps, 40 px/deg: pyroxene, three olivine parameters, ferric oxides, nanophase ferric oxides, albedo | 1,452 | header seen |
| | `mars_hydrated_sites` | Mars | OMEGA and CRISM detections of minerals that form with water | 0.1 | on disk |
| | `earth_silica` | Earth | ECOSTRESS silica of bare rock and soil, 0.01° (read as silicon) | 2,472 | header seen |
| Crust and interior | `earth_gravity` | Earth | WGM2012 Bouguer and free-air anomalies, 2 arc-min | 467 | header seen |
| | `moon_gravity` | Moon | GRAIL GRGM1200A Bouguer anomaly and gravity disturbance, 16 px/deg | 133 | header seen |
| | `mars_gravity` | Mars | GMM-3 Bouguer and free-air anomalies, 16 px/deg | 265 | header seen |
| | `moon_magnetic` | Moon | Kaguya LMAG magnetic anomaly map, 1° | 0.6 | on disk |
| | `mars_magnetic` | Mars | MGS crustal field map (Connerney 2005), 1°, at 400 km | 2.1 | on disk |
| | `mars_crust_density` | Mars | crust density from gravity and topography (Goossens 2017) | 1.1 | on disk |
| Light and dust | `moon_albedo` | Moon | LOLA normal albedo at 1064 nm, 10 px/deg | 13 | on disk |
| | `moon_illumination` | Moon | average illumination poleward of 65°, 240 m, both poles | 122 | header seen |
| | `mars_dust_storms` | Mars | Mars Dust Activity Database: 14,974 storm sightings, Mars Years 24–32 | 2.4 | on disk |
| Climate | `mars_mcs` | Mars | Mars Climate Sounder: lowest, highest and average surface temperature, thermal inertia, 1/3° | 14 | on disk |
| Surface | `mars_thermal_inertia` | Mars | TES thermal inertia and albedo, 8 px/deg, 60 N–50 S (replaces the picture under this id) | 27 | on disk |
| | `mars_thermal_inertia_20ppd` | Mars | TES thermal inertia day and night (Putzig and Mellon 2007), 20 px/deg | 70 | header seen |
| | `mars_thermal_inertia_1km` | Mars | THEMIS thermal inertia (Huang 2026), 1 km, 28 sheets, 35 S–45 N | 154 | one sheet read |
| | `mars_thermal_inertia_picture` | Mars | the earlier entry: a coloured picture, kept but gives no values | 78 | seen |
| Water and ice | `moon_ice_favorability` | Moon | ice favorability index of both poles | 8 | on disk |
| | `earth_regolith` | Earth | thickness of soil, regolith and sediment (Pelletier 2016), 1 km | 160 | header seen |
| Geology | `moon_mare` | Moon | LROC mare outlines, 65 N–65 S | 8.8 | on disk |
| Points | `moon_names`, `mars_names` | Moon, Mars | IAU gazetteer: every named feature with its kind | 24, 5.4 | on disk |
| | `moon_wrinkle_ridges` | Moon | LROC wrinkle ridges, 5,999 lines | 1.3 | on disk |
| | `moon_lobate_scarps` | Moon | LROC lobate scarps, 842 lines, 60 N–60 S | 1.3 | on disk |
| | `earth_faults` | Earth | GEM Global Active Faults, 13,696 lines with kind of slip (CC BY-SA) | 10.6 | on disk |

New functions: `interior.crust_density`, `gravity_bouguer`, `gravity_free_air`; `light.laser_albedo`, `illumination`,
`storms`; `surface.regolith_thickness`; `water.ice_favorability`; `composition.olivine`, `clinopyroxene`,
`orthopyroxene`, `plagioclase`, `maturity`, `nanophase_iron` (Moon) and `spectral_pyroxene`, `spectral_olivine`,
`spectral_ferric`, `spectral_nanophase_ferric` (Mars: band depths, which rise with the amount but are not amounts);
`points.valleys`, `ridges`, `scarps`, `troughs`, `mountains`, `crater_chains`, `hydrated_minerals`. New sources on
existing functions: `iron` (Kaguya FeO), `silicon` (Earth silica), `magnetic_anomaly` (Moon, Mars), `thermal_inertia`
(TES, THEMIS, MCS), `albedo` (TES), `temperature.surface` (MCS), `geology.volcanic` (LROC mare).

## 2. What can be compared across bodies now

What each function has per body, all in the download list. **Bold**: the engine has values for it now, from the download or from a result kept after the download was removed.

| Function | Earth | Moon | Mars | Note |
|---|---|---|---|---|
| `interior.crust_thickness` | **CRUST1.0** | Broquet 2025 | **Broquet 2025** | the same method for the Moon and Mars |
| `interior.gravity_bouguer`, `gravity_free_air` | WGM2012 | GRAIL | GMM-3 | all three in mGal |
| `interior.magnetic_anomaly` | EMAG2 | **Kaguya** | **MGS** | different quantities and heights: compare ranks within a body |
| `interior.crust_density` | | | **Goossens 2017** | the Moon's is PGDA 97 (not added) |
| `composition.iron`, `silicon` | silicon: ECOSTRESS | **Lunar Prospector**, **Kaguya** (iron) | **Odyssey GRS** | gamma rays see the top tens of cm, reflected and thermal light the surface |
| `composition.potassium`, `thorium` | | **Lunar Prospector** | **Odyssey GRS** | |
| `surface.thermal_inertia` | | (`regolith_h`, Diviner) | **TES**, THEMIS, **MCS** | |
| `temperature.surface` | **MODIS** | **Diviner** | **OpenMARS**, EMARS, **MCS** | |
| `light.albedo` | MODIS | (`laser_albedo`: **LOLA**) | **TES** (two maps) | |
| `geology.volcanic` | GLiM (no reader) | Unified Geologic Map, **LROC mare** | USGS global map | |
| `points.scarps` | **GEM reverse and thrust faults** | **LROC lobate scarps**, **named rupes** | **named rupes** | Earth faults are matched by kind of slip, in the definition |
| `points.troughs` | **GEM normal faults** | **named rimae** | **named fossae** | |
| `points.ridges` | | **LROC wrinkle ridges**, **named dorsa** | **named dorsa** | |
| `points.craters` | **Wikidata** | **Robbins** | **Robbins** | |
| `water.hydrogen` | | Lunar Prospector neutrons (no reader) | **Odyssey** | |
| `water.permafrost` / `ice_favorability` | ESA GlobPermafrost (Obu 2019) | **USGS index** | | Mars buried-ice maps (SWIM) are not public as grids |

## 3. Found and not added

### Composition and minerals
| Data | Body | Where | Size | Status | Would serve |
|---|---|---|---|---|---|
| Lunar 3 µm band maps (OH and water) | Moon | Zenodo 5773293 | 366 MB | found | water, a hydration function |
| Diviner Christiansen-feature mineralogy | Moon | Zenodo 4558194 | 1.4 GB | found | composition (silica-type indicator, the counterpart of ECOSTRESS) |
| Lunar refractory elements (regression and machine learning) | Moon | Zenodo 5762834 | 1.9 GB | found | composition |
| FeO map from random forest regression | Moon | Zenodo 17021884 | 742 MB | found | `composition.iron` |
| Mafic mineral abundances in mare units | Moon | Zenodo 15108172 | 27 GB | found | composition |
| Global regolith and rock lithology (32 and 128 px/deg), cryptomare map | Moon | Harvard Dataverse 10.7910/DVN/4AR0UR | 11 MB (7z) | found, file list read | geology |
| Lithologic map of the Moon, 1:2,500,000 | Moon | Science Data Bank 10.57760/sciencedb.o00009.00052 | 305 MB | found | geology |
| Mare basalt stratigraphy and chronology map | Moon | Figshare 33924433 | 361 MB | found | geology (age) |
| Kaguya GRS maps of K, Th, U, Ca | Moon | JAXA DARTS | | listed | composition |
| Kaguya multiband reflectance (nine bands) | Moon | USGS `mosaic/` | 21–24 GB each | listed | light |
| Clementine UVVIS and NIR mosaics | Moon | USGS `mosaic/` | | listed | light |
| Odyssey GRS element maps, improved neutron data (`mesick_pdart19_odyssey_idnd`) | Mars | PDS Geosciences | | listed | composition, `water.hydrogen` |
| CRISM global summary-product maps (band depths) | Mars | DANS 10.17026/DANS-25G-TT32 | 312 files, 0.8 MB each | found, file list read | composition |
| Global spectral signatures of weathering | Mars | Mendeley Data s3xj33wfb4 | | found | composition |
| Ferromagnesian clay diversity across the dichotomy | Mars | Figshare 29666663 | 1.9 MB | found | composition |
| Chloride deposits | Mars | Zenodo 21151881 | 48 GB | found | geology (salts: the counterpart of evaporites) |
| EMIT L2B mineral identification, 60 m | Earth | CMR `EMITL2BMIN` | | found | composition (the engine uses the 0.5° EMIT maps) |

### Water, ice and hydrogen
| Data | Body | Where | Size | Status |
|---|---|---|---|---|
| Global hydrogen abundances | Moon | Johns Hopkins Data Archive 10.48732/GRC2-4B57 | about 11 MB | found (the archive is behind a bot check) |
| LEND neutron data | Moon | PDS Geosciences `lro-l-lend-4_5-rdr-v1` | | listed |
| Water ice in permanently shadowed regions (neutrons, topography) | Moon | Zenodo 14002739 | 2.4 GB | found |
| Permanently shadowed region catalogues | Moon | Zenodo 4646092, 14187934 | 0.7 MB, small | found |
| M3 pixels with water ice (position, grain size, spectra) | Moon | Figshare 27958245 | 55 MB | found, file list read |
| Diviner polar resource products | Moon | PDS Geosciences, Diviner derived bundle (`prp`) | `dlre_prp_south.tab` 605 MB | listed |
| LOLA near-infrared passive radiometry; south pole maps and shadowed-region outlines | Moon | PGDA 93, 90 | | listed |
| Icy polar outliers | Mars | Zenodo 22032804 | | found |

### Thermal and physical surface
| Data | Body | Where | Size | Status |
|---|---|---|---|---|
| Diviner rock abundance and night temperatures at slope-adjusted midnight, 128 px/deg (newer than the PDS map in `moon_rocks`) | Moon | UCLA Dataverse 10.25346/S6/LFAVXU | 31 files, 63 GB (3.3 GB per map) | found, file list read |
| Diviner normalized rock abundance | Moon | Mendeley Data b4cyw94t5j | | found |
| Global lunar boulder map (deep learning on NAC images) | Moon | Zenodo 15520275 | 116 MB | found |
| Lunar boulder data bundle | Moon | Astropedia, `Moon/Research/Regolith` | 185 MB | listed |
| Roughness of the lunar poles | Moon | PGDA 98 | | listed |
| THEMIS thermal inertia, full 100 m product | Mars | Science Data Bank 10.57760/sciencedb.016s5 | 49.7 GB | found |
| THEMIS global thermal inertia mosaic | Mars | Astropedia | 153 GB | listed |
| Mars Climate Sounder polar maps (cap edges, polar minimum and maximum temperature) | Mars | Harvard Dataverse 10.7910/DVN/YCNFQL | 2 MB each | found, file list read (4 of its 21 files are in `mars_mcs`) |

### Interior and heat
| Data | Body | Where | Size | Status |
|---|---|---|---|---|
| Crust density, Moon and Mars; Mars crust density across the dichotomy | Moon, Mars | PGDA 97, 102 | | listed |
| Crustal porosity | Moon | Zenodo 6515777 | 15 MB | found |
| Lunar crustal magnetic sources | Moon | Zenodo 10655201 | 34 MB | found |
| Magnetic anomaly estimates from Danuri (KPLO), eight regions | Moon | Figshare 28031462 | 1.7–4.2 MB each | found, file list read |
| New magnetic field models of the Moon | Moon | UKnowledge 10.13023/9wpe-tt68 | | found |
| Spherical harmonic magnetic models (Morschhauser 2014, Cain 2003, Langlais 2019) | Mars | Zenodo 3876495, 5503849, 3876714 | 0.1 MB | found (coefficients: would need expanding onto a grid) |
| Mars heat flow | Mars | Zenodo 10479138 | 12 MB | found |
| Global Heat Flow Database, release 2024; IHFC gridded products | Earth | GFZ 10.5880/fidgeo.2024.014; 10.5880/gfz.khag.2026.004 | | found (the Earth counterpart of the Mars heat flow) |
| Apollo heat flow, soil mechanics, seismic event catalogue | Moon (sites) | PDS Geosciences | | listed |

### Landforms and catalogues
| Data | Body | Where | Size | Status |
|---|---|---|---|---|
| LU6M371TGT crater catalogue with depths and shapes | Moon | Figshare 30188149 | 673 MB | found |
| Lunar crater catalogues | Moon | Zenodo 4983248, 3855585 | 25 MB | found |
| Copernican (young) craters over 10 km | Moon | LROC `COPERNICAN_CRATERS_180.ZIP` | 4.4 MB | header seen (52 outlines) |
| Irregular mare patches; floor-fractured craters; light plains | Moon | Zenodo 3772253, 21339496, 14925318 | small, small, 20 MB | found |
| Pit and skylight detections | Moon | Zenodo 15438463 | 553 MB | found |
| Pyroclastic deposits: Aristarchus maps and a global false-colour product | Moon | Figshare 31109638 | 73 MB (global) | found, file list read |
| Gullied hillslopes; fluvial systems; alluvial fans | Mars | Zenodo 15231222, 1051038, 7144800; Dryad 10.5061/dryad.qjq2bvqk0 | 29 MB, 22 MB; fans 0.3 MB (Dryad) | found |
| Pitted cones; volcanic edifices; pitted impact deposits | Mars | Zenodo 12736804, 21075216, 16921767 | | found |
| New impact craters; slope streaks | Mars | Zenodo 6604912, 23856857 | | found |
| Transverse aeolian ridges, 60 S–60 N | Mars | Science Data Bank 10.57760/sciencedb.014g4 | 198 MB | found |
| Periodic bedrock ridges | Mars | Open University ORDO 32647296 | 41 MB | found, file list read |
| Decametric-scale surface features | Mars | Texas Data Repository 10.18738/T8/GR884G | 16 MB | found |
| Unconsolidated sediments (GUM) | Earth | PANGAEA 884822, `hs.pangaea.de/Maps/Boerker-etal_2018/Boerker_et_al_GUM_v1.0.zip` | 1.3 GB | found, address read |
| Worldwide distribution of continental rock lithology | Earth | UBFC 10.25666/dataubfc-2016-08-30-03 | | found |

### Atmosphere, dust and radiation
| Data | Body | Where | Size | Status |
|---|---|---|---|---|
| Dust storm catalogues: OMEGA; Mars Dust Activity Database (a later copy) | Mars | Zenodo 18618930, 7480334 | 115 MB (the second) | found |
| Radiation dose and spectra at Gale crater (MSL RAD level 2) | Mars (one site) | SPASE 10.48322/20qb-4e17 | | found |
| Surface UV irradiance and erythemal dose, 1° daily (OMI) | Earth | CMR `OMUVBd` | | found (no global surface UV map exists for the Moon or Mars, it would be computed) |
| MERRA-2 monthly surface pressure and near-surface climate | Earth | CMR `M2TMNXSLV` | | found |
| MODIS monthly snow cover, 0.05° | Earth | CMR `MOD10CM` | | found |

## 4. Where the data is

| Archive | For us | How it is reached |
|---|---|---|
| USGS Astrogeology planetary maps store | Global mosaics and derived maps: Kaguya mineral and reflectance maps, LOLA albedo, ice favorability, Clementine, LOLA/Kaguya DEM 512 px/deg (22.7 GB), WAC GLD100, Kaguya TC, MOLA, HRSC/MOLA blend, THEMIS day and night IR, TES albedo, CTX (4.2 TB), Viking MDIM, local DTMs (Apollo 17, InSight, Gale, Jezero) | public S3 listing (`asc-planetarymaps` bucket) |
| USGS Astropedia | Unified geologic map raster (37 MB), boulder bundle, crater shapefiles, regional Mars geologic maps, polar LOLA DEMs, THEMIS thermal inertia mosaic | catalogue pages with file links |
| NASA Goddard PGDA | 40 products: GRAIL gravity, GMM-3, MOLA catalogue, crust density (63, 97, 102), lunar polar illumination and shadow (69, 90), LOLA radiometry (93), gridded DEMs (95), polar roughness (98), Artemis III region topography (104) | product pages with file links |
| PDS Geosciences Node | Diviner derived products, LEND, Mini-RF, Lunar Prospector, Chandrayaan-1 Mini-SAR, Clementine, Arecibo and GBT radar maps, Apollo experiments, Chang'e microwave, Kaguya GRS spectra; Odyssey GRS and neutrons, TES maps, MOLA, CRISM, SHARAD, gravity, OMEGA global maps | plain folder listings |
| PDS Imaging (LROC) | LROC shapefiles (mare, wrinkle ridges, lobate scarps, Copernican craters, polar scarps) | `pds.mcp.nasa.gov`, found by address: the LROC folder pages are a script app and do not list |
| JAXA DARTS | Kaguya magnetic map, GRS maps, LALT topography, TC DTM; most other Kaguya data through an ordering service | folder listings |
| ESA PSA, IAS, PSUP | OMEGA global maps, hydrated mineral detections (2023), hydrated silicate abundances (2022) | portals |
| Registration or no machine listing | China CLPDS (Chang'e 1–5, Tianwen-1), ISRO PRADAN (Chandrayaan-2 CLASS, IIRS, DFSAR, TMC-2), KARI KPDS (Danuri KGRS, KMAG, PolCam), Emirates Mars Mission (EMIRS level 3) | accounts; not usable by a downloader without login |
| Research repositories | Zenodo, Figshare (also the Open University's ORDO), Dataverse (Harvard, UCLA, JHU, TDL, DANS), Mendeley Data, Science Data Bank, PANGAEA, GFZ, Dryad | APIs; Zenodo and Figshare are already kinds of `files=` (`Invenio`, `Figshare`), Dataverse files have stable numbered addresses (`DATAVERSE` in `urls.py`) |

## 5. Open points

- `glim` (Earth lithology, PANGAEA 788537): the handle server behind its file (`hdl.handle.net/10013/epic.39939.d001`)
  timed out again on 2026-11-22, so its legend is still unseen and `geology.volcanic` and `evaporite` stay empty on Earth.
- Least certain readers: `night_lights` (layout seen; fill and scale come from the file), `modis_albedo` and
  `modis_aerosol` (layer names seen; fill and scale are the product guides' values), `mars_mola_hrsc`, `mars_emars`,
  `mars_emars_all` (not looked into).
- Header seen but not downloaded, so checked only on made-up files: `mars_minerals`, the three gravity maps,
  `moon_illumination`, `earth_silica`, `earth_regolith`, `mars_thermal_inertia_20ppd`; `mars_thermal_inertia_1km` on
  one real sheet.
- Named features (`moon_names`, `mars_names`) list what has been named, so a long distance means little. Where a mapped
  catalogue exists (LROC ridges and scarps), it is the first source.
