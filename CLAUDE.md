# NASA Space Apps 2026: Analog

Context for AI assistants working in this repo. Hackathon project (Edmonton, Nov 14–15 2026).

## Challenge
Use open NASA / space-agency data to identify and characterize new terrestrial analogs for Moon and Mars
(deserts, polar regions, volcanic terrain, caves, craters) and present them as a map or tool.

## Product
A global map of every body (Earth, Moon, Mars) on its own grid of some sized cells. Earth is one of the bodies, not
the one searched: cells are filtered, compared between bodies in every direction, and scored per **experiment**
(rover testing, spacewalk/EVA, cave exploration, craters are the examples so far) as analogs of the other bodies. Which bodies and directions
are searched is a setting (now: all of them); finer choices of what to search come later.
Output: labels per cell, e.g. `cave: moon`, plus a quality score for ranking.

## Environment
- Linux (Ubuntu), mamba env `spaceapps` from `environment.yml` (conda-forge; GDAL with HDF4 plugin
  `libgdal-hdf4` for MODIS files).
- Paths are absolute and built from the code's own location (`ROOT` in `analog/engine/files.py`, `RAW` in
  `analog/download/dataset.py`), never relative to the working folder.
- Layout: `AnalogEngine/` = data pipeline: `analog/` (code only), `settings/<set>/` (every adjustable choice; `default`
  is the standard set, copies are variants run with `--settings <name>`), `data/` (`sites.csv` curated places, tracked;
  `raw/` downloads and `processed/` results, git-ignored).
  The engine's locations are in `analog/engine/files.py`; `data/raw/` belongs to `analog/download/`. `AnalogApp/` = the frontend (Vite + React + MapLibre, Globe/Flat toggle).
- Outputs are generated, not kept in the repository: `data/processed/`, `exports/` and the app's data
  (`AnalogApp/public/data/`) are git-ignored. `data/processed/layers/` holds the measurements and is slow to rebuild
  (Earth's terrain about 40 minutes, from the full ETOPO download): never clean it away.
- The hackathon notebooks, their export scripts and their outputs were removed on 2026-11-21 (git history, last in
  commit 2b51c08). `docs/` (except `DATA_SCAN.md`) and the notes in `settings/` and `data/sites.csv` that mention
  notebooks refer to them.
- Kinds of thing: code (how), data (facts), settings (which choices: thresholds, on/off, features, weights, targets),
  results (what came out, saved with the settings that made it). Settings are TOML (comments for the why and the source,
  one line per entry). The app edits experiments and factors and they stay TOML (decided 2026-11-22): `files.write_settings`
  writes the standard layout and keeps only the comment lines at the top of a file, so the why of a line belongs in
  the file's own text (`about`, `note`), not in a comment beside it.
- Package layout, the same in `bodies/`, `download/` and `layers/`: the entries (bodies, datasets, layers) are
  definitions in a `definitions/` folder, one file each (or per group), registered in `definitions/__init__.py`
  (`BODIES`, `GROUPS`/`DATASETS`, `LAYERS`); the standard they are written in and the code that uses them sit beside
  that folder. Choices that belong to an entry (e.g. which volcano types count as basaltic) go in its definition, not the code.
- Downloads: `AnalogEngine/analog/download/definitions/`, one file per group (kind of data: `elevation.py`, `climate.py`,
  ..., `interior.py`, `points.py`, `access.py`; web addresses shared by groups in `urls.py`), each `NAME` and a `DATASETS` list with one
  `Dataset(...)` per line with keyword arguments; `GROUPS` in `definitions/__init__.py` sets the page order. Beside it:
  `dataset.py` (the standard: `Dataset` and the kinds of `files=`), `queries.py` (files built from web services),
  `downloads.py` (running, command line). `files=` says how it is fetched: `File` / `Files` (known URLs, optional unzip), `Folder` (web folder
  listing), `Figshare` / `Invenio` (repository APIs), `Earthdata` (every hit of a list of NASA CMR searches, needs login)
  or `Query` (file built from an API). Each knows what is on disk. `recommended=True` marks what the pipeline uses.
  Large data: the default entry is a sample, and an `<id>_all`-style entry next to it (same folder) gets everything. CLI `python -m analog.download.downloads`,
  run from `AnalogEngine/`; the page for picking datasets is the app's Data page (the standalone download page was
  removed on 2026-11-22). Code style here: full lines, no wrapped arguments.
- NASA Earthdata login via `EARTHDATA_USERNAME` / `EARTHDATA_PASSWORD` env vars, or one already saved by
  `earthaccess.login(persist=True)` (~/.netrc, ~/_netrc on Windows). The downloader never prompts or saves a login.

## Bodies, grids and cell IDs
- Bodies: `AnalogEngine/analog/bodies/definitions/`, one file per body (`earth.py`, `moon.py`, `mars.py`) filling the standard
  parts in `bodies/body.py`: `Shape` (equatorial / polar / mean radius), `Coordinates` (CRS code, latitude kind, prime
  meridian, longitude conversion), `Grid` (cells and `cell_id`), `Environment` (gravity, day, pressure, temperature,
  sunlight), each with its source (NASA fact sheets, IAU WGCCRE 2015). `BODIES` in `definitions/__init__.py`. Other code asks
  the body (`body.shape.mean_km`, `body.grid.cell_id(...)`) instead of keeping its own numbers. Bodies know nothing
  about downloads or layers; those refer to a body by its id (dependency direction: bodies ← download ← layers).
- Every body's grid is worked out from its mean radius: global lat/lon cells about `CELL_KM` (55.6 km, Earth's 0.5°
  cell) wide, a whole number of rows pole to pole, `ncols = 2 * nrows`, col 0 at 180° W.
  Earth 0.5° (720 × 360, unchanged), Moon 1.8367° (196 × 98), Mars 0.9375° (384 × 192).
- `cell_id = row * ncols + col`, `row = (90 - lat) // cell_deg`, `col = (lon + 180) // cell_deg` (row 0 = north).
- Data goes onto a grid via `summarize` in `analog/layers/methods.py`: statistics (mean, min, max, percentiles) of the pixels or points whose
  centers fall in each cell. Equal to `coarsen().mean()` on aligned rasters. A lat/lon raster with pixels larger than
  the cells (the 5 degree Mars reanalyses) is spread instead (`spread`): each cell gets the value of the pixel its
  center falls in, unchanged, as every statistic. (The removed notebooks used 120-DEM-pixel
  cells for the Moon, 1.875°: cell IDs in the docs or old exports from before 2026-11-19 are on that grid.)

## Layers (design agreed 2026-11-19, built in `AnalogEngine/analog/layers/`)
- A layer is a concept (Terrain, Temperature, Points of interest, ...), not a data source. It has functions
  (sub-focuses): Temperature → air, surface; Points of interest → volcanoes, craters, pits, caves.
- Data sources plug into functions, per body. A function can have several sources: for now one is selected (a default
  the user can switch); combining sources comes later. More data should always give a clearer picture.
- A function whose sources are not downloaded stays empty and the user is told which known sources would fill it.
  Nothing else is affected (no volcano list → volcanoes empty, craters still filled).
- The user toggles functions to view and compare, and chooses the statistics (mean, min, max, percentiles, ...).
- Now: functions that apply to all current bodies. Body-specific data stays available (single-body focus is allowed);
  which layers compare between which bodies is a later engine decision.
- Column names in code: `<layer>_<function>_<statistic>`, the same whichever source fills them; the source is recorded alongside.
  Sources with statistics over time put them first: `temperature_air_max_p90` = p90 within the cell of the warmest month's max.
- Code: the layers themselves are definitions in `definitions/`, one file per layer (`terrain.py`, `temperature.py`,
  `water.py`, `wind.py`, `light.py`, `surface.py`, `composition.py`, `geology.py`, `interior.py`, `land_cover.py`, `points.py`, `access.py`, one
  `Function(...)` per line), registered in `LAYERS` in
  `definitions/__init__.py`. Beside them is how they are made: `layer.py` (standard: `Layer`, `Function`, `Source`,
  `FIELD_STATS` mean/min/max/p10/p50/p90, `POINT_STATS` distance/count), `readers.py` (file formats → `Field` / `Dem` /
  `Raster` / point table, positions in the body's standard coordinates; files from `dataset.on_disk()`), `methods.py` (values →
  per-cell statistics; knows grids, not files), `table.py` (reading tables by meaning). A `Source` with `read=None` is
  known but has no reader yet. Default source = first downloaded one with a reader. A result kept from a removed
  download is used only while none of the function's sources is downloaded, and `--source` cannot pick it (it names
  downloads).
- Reader status (2026-11-22). Checked on real downloads: `volcanoes`, `earth_craters`, `moon_craters`, `moon_pits`,
  `mars_craters`, `mars_caves`, `modis_lst`, `moon_temperature`, `mars_climate` (temperature, wind, dust), and, downloaded
  whole because they are small: `airports`, `roads`, `soil_sand`, `population`, `worldclim_srad`, `earth_crust`,
  `earth_minerals`, `earth_faults`, `mars_albedo`, `mars_composition`, `mars_crust`, `mars_crust_density`,
  `mars_magnetic`, `mars_names`, `mars_hydrated_sites`, `mars_thermal_inertia`, `mars_mcs`, `mars_dust_storms`,
  `moon_composition`, `moon_shadow`, `moon_minerals`, `moon_albedo`, `moon_ice_favorability`, `moon_magnetic`,
  `moon_names`, `moon_mare`, `moon_wrinkle_ridges`, `moon_lobate_scarps`. Written from a look into the remote file
  (header, label, zip listing or attribute table, a few hundred kB) and tested on made-up files in that layout:
  `travel_time`, `permafrost`, `permafrost_temperature`, `moon_rocks`, `moon_reflectance`, `moon_thermal_inertia`,
  `moon_geology`, `mars_geology`, `mars_dust`, `earth_magnetic`, `moon_crust`, `worldclim_wind`, `vapr`,
  `moon_lola_118m`, `mars_mola_hrsc`, `mars_minerals`, `earth_gravity`, `moon_gravity`, `mars_gravity`,
  `moon_illumination`, `earth_silica`, `earth_regolith`, `mars_thermal_inertia_20ppd`, and `mars_thermal_inertia_1km`
  on one real sheet. Layout seen but no values: `night_lights` (fill and scale come from the file), `protected_areas`
  (layer names), `modis_albedo`, `modis_aerosol` (layer names; fill and scale are the product guides' values). Not
  looked into: `mars_emars`, `mars_emars_all`. No reader: `glim` (the handle server behind its file times out, so its
  legend has not been seen), `moon_neutrons`, `mars_dunes_full`. Cannot give values: `mars_thermal_inertia_picture` (a
  coloured picture of the map), `mars_dunes` (spreadsheets of the minerals of 109 dune fields), `mars_map_pictures`.
- General readers carry most sources, with the choices as arguments in the layer definition: `raster(file, nodata, scale,
  offset, crs)` (a GeoTIFF of any size and projection, read a strip at a time as a `Raster`; one on a non-cylindrical
  projection, or several, are put on one lat/lon grid of nearest pixels first), `polygons(file, layer, where, whole)`
  (share of the ground inside outlines, drawn in the file's own projection; `where=(field, pattern)` picks outlines by
  an attribute, which is how geologic units are chosen), `vector_points(file, every, where)` (lines become points
  `every` degrees along them; `where` picks features the same way: named features of one kind, faults of one kind of
  slip), `table_points(file, lon, lat)`, `netcdf_grid(variable, scale, file)`, `pds3_map(file, band, nodata)` (a PDS3
  image read from its label alone: size, number type, scale, offset, missing value and edges), `text_grid(file, nodata,
  offset, mean=, max=, min=)` (maps written as plain numbers), `fits_map(north, south)` (FITS without astropy: the
  file's own scale, zero and blank), `modis_cmg`, `worldclim_monthly`. `methods.raster_stats` turns a `Raster` into
  statistics a row of cells at a time.
- Layers and their functions (2026-11-22): terrain (elevation, slope, roughness), temperature (air, surface, ground),
  water (precipitation, vapour, permafrost, hydrogen, ice_favorability), wind (speed), light (sunlight, albedo,
  laser_albedo, scattering_albedo, illumination, dust, storms, permanent_shadow), surface (sand, rocks, thermal_inertia,
  regolith_h, regolith_thickness, dunes), composition (iron, silicon, potassium, thorium, titanium, magnesium,
  aluminium, calcium, chlorine: the Moon and Mars from gamma rays, iron also from Kaguya, silicon for Earth from
  ECOSTRESS silica; the Moon's minerals from Kaguya: olivine, clinopyroxene, orthopyroxene, plagioclase, maturity,
  nanophase_iron; Mars from OMEGA: spectral_pyroxene, spectral_olivine, spectral_ferric, spectral_nanophase_ferric,
  band depths that rise with the amount but are not amounts; eleven minerals of Earth's dry land from EMIT), geology
  (volcanic, impact, highland, plains from the Moon and Mars geologic maps by the maps' own unit names, volcanic also
  from the LROC mare outlines; evaporite), interior (crust_thickness, crust_density, gravity_bouguer, gravity_free_air,
  magnetic_anomaly; thickness, gravity and magnetism exist for all three bodies, but the magnetic maps are different
  quantities at different heights, so ranks within a body compare, the numbers do not), land_cover, points (volcanoes,
  basaltic_volcanoes, craters, pits, caves; ridges, scarps, troughs: folds and faults, Earth's active faults matched to
  the lunar and martian kinds by their kind of slip in the definition; valleys, mountains, crater_chains from the IAU
  named features, where absence means little; hydrated_minerals), access (city_time, town_time, port_time, population,
  night_lights, roads, airports, protected: Earth only, about whether a campaign can go somewhere, not about likeness).
  A function id must not be the start of another in its layer (`travel_time` and `travel_time_town` would be mixed up
  in column names).
- What else exists (2026-11-22 scan, with addresses, sizes and how far each was checked): `docs/DATA_SCAN.md`. Not
  added on purpose: Mars buried ice (SWIM, not public as a grid), magnetic field models given only as spherical
  harmonics (they would need expanding onto a grid), low sun angle (needs no download but does not fit the source
  standard), archives that need an account (China CLPDS, ISRO PRADAN, KARI KPDS, Emirates Mars Mission).
- No scientific choices baked in: tables keep every cell (land is `land_cover_land_mean`), percentile ranks and
  thresholds (polar, gap fills) belong to whoever uses the table, against a reference set they choose.

## Pipeline
**The engine** (`AnalogEngine/analog/`) is the whole pipeline.
   `python -m analog.engine [step ...] [--settings <set>] [--bodies ...] [--source layer.function=dataset ...] [--redo ...]`
   runs the steps in order (default: all, settings `default`). `analog/engine/run.py` does all running (steps, reports,
   site checks, command line), `analog/engine/files.py` all files (locations, reading settings, saving and loading
   results). The parts it calls (layers, filters, compare, experiments, bodies.sites) do no file I/O: they get their inputs.
   Every result is a table (or folder of tables) with a `.json` of the same name saying how it was made.
   - `layers` (`analog/layers/`) → `data/processed/layers/<body>.parquet`, every cell of the body's grid; each source's
     result is kept in `data/processed/layers/<body>/grid-<rows>/<layer>/<function>/<dataset>.parquet` and reused,
     also when its download is no longer on disk (it then cannot be computed again, and the report says so).
     Same for every settings set. Other parts read tables by meaning via `analog/layers/table.py` (`values(table,
     "terrain.slope.p90")`, `rank` against a reference set).
   - `filters` (`analog/filters.py`, `settings/<set>/filters.toml`, one rule per line: body, id, feature, min, max, on,
     if_missing, group, note) → pass_<id>, passes_all, excluded_by per cell; checks the sites named per body in the
     file's `check_sites`. Other steps apply the filters afresh, so they always follow the settings.
   - `compare` (`analog/compare.py`, `settings/<set>/compare/<comparison>.toml`, basic, will grow most: features with
     transform and weight, `bodies` (every one compared with every other, both ways), filter groups per body, neighbours,
     matches, separation) → per body, for each other body: `<other>_distance`, `<other>_like`, `<other>_match`,
     `<other>_match_similarity`; site matches of every site in `data/sites.csv` on every other body (`site_body`,
     `match_body`, each feature's value at the site and the match, and dz).
   - `experiments` (`analog/experiments.py`, `settings/<set>/factors.toml` + `settings/<set>/experiments/<id>.toml`, see
     "Experiments" below) → per scored body: score_<other body>, label, quality per experiment. A cell is never scored
     as an analog of its own body; features a body has no data for are reported.
   - `results` = **the engine's output**: `data/processed/<set>/results/<body>.parquet`, every cell with its measurements
     (`<layer>_<function>_<statistic>`) and every step's results (`filters_*`, `compare_<comparison>_*`,
     `experiment_<id>_*`), plus `site_matches.parquet`; `results.json` records settings, sources, steps and time.
   - `app` (`analog/engine/app.py`) → `AnalogApp/public/data/`: `analog.json` (settings, bodies with grids and sources,
     measurements, comparisons, filters, experiments with their missing data per body, sites with matches) and
     `<body>.json.gz` (`{"columns": {name: [value per cell_id]}}`, whole grid, null = no value; labels as bits of the
     body's `others`). `python -m analog.engine` therefore runs from layers to the app; `npm run dev` shows it.
   - Every result file is written beside itself and moved into place (`files.safely`), so a run that is cancelled or
     interrupted leaves each file as it was. Each step starts with a line `[step]`, which is how the server follows a run.
   - Results of `filters`, `compare`, `experiments` go to `data/processed/<set>/<step>/`. Sites: `data/sites.csv`
     (`analog/bodies/sites.py`, places on each body): body, name, lat, lon, shown, source, note. What a site is used
     for is said by whatever uses it, by name (`check_sites` in an experiment and in `filters.toml`; a level's `target_site`).
   - Sharing: `python -m analog.engine.share export [--settings <set>] [--note "..."]` → `exports/<set>-<date>.analog.zip`
     (manifest, settings, sites, results; about 65 MB, mostly Earth's measurements). `... share load <file> [--as name]`
     unpacks it as `settings/<name>/` + `data/processed/<name>/`; `... share show <set>` prints what a set's results hold.

## Experiments (design agreed 2026-11-21, `analog/experiments.py`; before that: "applications", `analog/scoring.py`)
- An experiment is one file, `settings/<set>/experiments/<id>.toml`, written with **factors** from the set's
  `factors.toml`. A factor says once what an idea such as "dry" means: `id`, `feature` (`layer.function.statistic` or
  `compare.<comparison>.<column>`; `{target}` in it stands for the body a cell is an analog of), `read` (how a
  measurement becomes the number compared with a level: value / fraction / percentile / proximity with near, far) and
  `better` (lower / higher / equal). Factors hold the meaning; every number is in the experiment.
- An experiment: `name`, `about`, `search` (bodies whose cells are scored), `margin`, `rank_among` (filters whose
  passing cells percentile ranks are among), `exclude` (filter ids or groups a cell has to pass), `require` (factor
  with min / max in the measurement's own unit), `prefer` (target body, factor, weight, on, and a level) and
  `check_sites` (names from `data/sites.csv` that should come out well).
- A level is given in one of four ways: `level` (as the factor reads it, e.g. a rank), `value` + `source` (a stated
  measurement), `target_cells` (mean / median / min / max / p<n> over the target body's cells) or `target_site` (the
  measurement in a named site's cell on the target body). The last three are read like the cells' own values, so
  with percentile a target value outside the searched body's range becomes 0 or 1 (the most extreme cells are best).
- Sites = cells that pass `exclude`, meet `require` and have a value for at least one preferred factor (one level
  of requirement; the earlier wider "gate" that was scored without a label is gone). Per target body a site gets
  score = 1 − its directional differences from the levels put together as `combine` says (`COMBINES`: `rms`, the
  default and what the examples use, `mean` or `worst`); label = the best body, or `both` within `margin`; quality =
  the best score, for ranking within a label.
- Every step of a score is kept per cell (2026-11-22), so it can be taken apart and, later, decided differently:
  `pass_exclude`, `meet_<factor>` per requirement, and per preference `read_<body>_<factor>` (the factor as read) and
  `part_<body>_<factor>` (its difference from the level, 0 where met), for every cell with the measurement, site or
  not; levels and weights are in the experiment's record. A score is `COMBINES[combine](parts, weights)` and nothing
  else (`differences` then `score` in `experiments.py`). The app gets the flags for every cell and the parts for
  sites, and the cell card lists them ("Steps of the score"). A factor is named once per body in an experiment.
- Loading is strict: an unknown key, factor, body or site name stops the run. Each result's `.json` holds the
  experiment with every factor written out, the level each preference came to per body, what had no data, and the
  check sites with the share of sites each stands above (50% is chance).
- Flexible by construction: a new dataset or layer is usable by adding a factor line; a new way of reading is one
  entry in `READS`. `python -m analog.engine.define` lists every measurement with the bodies that have data, the
  comparison results, the factors and the experiments; `... define new <id>` starts an experiment file. The same
  module is what the app's Experiments page uses: `listing` (everything to build from, as plain values), `status`
  (which experiments changed since their results were made: the definition is compared with the one in the result's
  `.json`), `save` / `remove` / `save_factors` (the engine's own strict loading, before anything is written).
- The four experiments in `settings/default/experiments/` (cave, rover, spacewalk, craters) are the hackathon
  examples, converted from the old application files with identical labels, quality and site scores (checked cell by
  cell). Cave: basaltic volcano (by volcano type, `BASALTIC_TYPES` in `layers/definitions/points.py`; the GVP list
  has no rock type) within 50 km, water filter left out. Craters: impact structure within 50 km. Both need their
  point lists downloaded (`volcanoes`, `earth_craters`).
- Moon and Mars cells get no labels from them (except craters): their factors use features only Earth has data for.
- The Moon and Mars crater lists hold every crater of 1 km and larger, so nearly every cell there is near one:
  the craters experiment labels all of them until a size limit is chosen (not yet a setting).
- Still planned: sand (ASTER GED emissivity 8–9 µm) for rover, humidity (WorldClim `vapr`), a crater database
  (impact-craters.com, Kenkmann 2021; Earth Impact Database) instead of Wikidata.

## App and server (built 2026-11-22)
- `python -m analog.engine.serve` (`analog/engine/serve.py`, stdlib, no extra dependencies, 127.0.0.1:8765) is what the
  app asks for everything it cannot do alone: `/api/state` (settings sets, the running or last job, `define.status`),
  `/api/downloads`, `/api/define`, and POST `/api/download`, `/api/run`, `/api/cancel`, `/api/experiment`,
  `/api/experiment/remove`, `/api/factors`. One job at a time. A run is `python -m analog.engine <steps>` as its own
  process (so Cancel can stop it); downloads call `downloads.run`. Only this computer, and only same-origin pages, can
  change anything. It also shows the built app (`AnalogApp/dist/` after `npm run build`), with `/data/` straight from
  `AnalogApp/public/data/`. In development `npm run dev` passes `/api` on to it (`vite.config.ts`).
- The app has three pages in the order of the work, in the address as `#data`, `#experiments`, `#map`: Data (`DataPage.tsx`:
  datasets table, download, then Run the engine), Experiments (`ExperimentsPage.tsx`: experiments, factors,
  measurements; unsaved drafts are kept while moving between pages) and Map (`MapPage.tsx`, unchanged in what it shows;
  it loads the data again when a run has written it). `Nav.tsx` is the bar: the pages, whether the results follow the
  settings (Update results), and the engine panel (settings set, Update results = experiments, results, app; Run
  everything; the steps and what the engine prints; Cancel). `api.ts` holds the server's types and state, `ui.tsx` the
  shared parts. Without the server the map works and the other two pages say how to start it.
- Everything the Experiments page offers is picked from `/api/define` (factors, measurements with the bodies that have
  data, filters, sites, ways of reading), so new layers, datasets, factors, filters and sites need no change in the app.
- Not in the app yet: editing filters, comparisons and sites (still the settings files and `data/sites.csv`), making or
  copying a settings set, sharing (`analog.engine.share`).

## Conventions
- New data: `Dataset` entry in its group in `analog/download/definitions/` → a reader in `analog/layers/readers.py` → a `Source`
  on the function(s) it serves in `analog/layers/definitions/` (a new `Function` or `Layer` only when it is a new concept).
- Prefer NASA data where possible (judging criterion) and keep a source URL for every layer.
- The map reads only the engine's `app` step output (columnar JSON per body, index = cell_id), never the parquet; the
  Data and Experiments pages read and change things only through the server. The map
  treats every body alike: one `BodyMap` per body (own grid, imagery: Esri for Earth, NASA Trek for Moon/Mars), Globe/Flat
  shared; filters, experiments, sliders and sites come from `analog.json`, not from code.
