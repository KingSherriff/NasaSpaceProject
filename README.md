# Analog

NASA Space Apps Challenge 2026, Edmonton.

Before a rover, a suit or a crew goes to the Moon or Mars, it gets tested somewhere on Earth that resembles the destination. Those places are called terrestrial analogs. The well-known ones (Haughton Crater, the Atacama, the lava fields of Hawaii) were found by people who already knew the area. We wanted to search the whole planet instead.

This project divides Earth's land into about 95,000 cells, measures each one with open satellite data, and compares it against the Moon and Mars. The result is a map you can filter by what you want to test and where you want to pretend you are.

## What you can do with it

- Switch between Earth, the Moon and Mars, each on its own grid of about 55 km cells, as a 3D globe or a flat map.
- Pick a body to be an analog of and an activity (cave exploration, rover testing, spacewalk, craters). The map shows the cells that fit.
- Switch the filters from the settings on and off, and narrow the result by average temperature and elevation.
- Click a cell on any body to see its scores and how its terrain compares with its closest cell on each of the other bodies.
- Pick a reference site such as Apollo 15 or Jezero and get the ten places on each other body whose terrain is most like it.

## Run the app

Node 18 or newer is required. The app has three pages, in the order of the work: **Data** (download datasets), **Experiments** (define what to look for) and **Map** (the results). The map shows the data the engine writes to `AnalogApp/public/data/`. That data is generated and not kept in the repository, so the first time, the Map page says what to do: download data and run the engine, both from the app.

Two terminals, one for the engine and one for the app:

```
cd AnalogEngine
python -m analog.engine.serve
```

```
cd AnalogApp
npm install
npm run dev
```

Open the address `npm run dev` prints. The engine's terminal has to stay open for downloading, defining experiments and running the engine; the map alone works without it. The status at the top right says whether the results still follow the settings, and **Update results** runs the engine. After `npm run build`, the engine's own address (http://127.0.0.1:8765) shows the app, so one terminal is enough.

The **Globe / Flat** switch at the top changes between the 3D globe and a flat map, for Earth as well as the Moon and Mars.

## How it works

### One grid per body

Every dataset of a body is summarized onto that body's global grid of cells about 55 km across at the equator: 0.5 degrees on Earth (720 columns by 360 rows), 1.84 degrees on the Moon (196 by 98) and 0.94 degrees on Mars (384 by 192). Each cell has a fixed ID (`row * columns + col`, row 0 at the north pole), and all layers are joined on that ID. Every cell is kept; on Earth a filter marks which cells are land.

### Step 1: rule out the obvious

A cell is rejected if it clearly does not look like the Moon or Mars:

| Rule | A cell passes when |
|---|---|
| Forest | forest covers 10% or less |
| Urban | built-up area covers 2% or less |
| Water | water covers 25% or less |
| Slope | the steepest tenth of the cell is at 15 degrees or less |
| Roughness | the smoothest tenth of the cell has a ruggedness index of 15 m or less |

Rejected cells stay in the table with a note saying which rule removed them, so every decision can be checked on the map. Snow and bare ground are never grounds for rejection, because ice sheets and deserts are exactly what we are looking for.

We check the rules against known analog sites: Atacama, the Antarctic Dry Valleys, Haughton Crater, Mauna Kea, Black Point Lava Flow, Rio Tinto and Teide. If one of them is rejected, we treat the rule as wrong.

### Step 2: score each activity

For each activity we ask three questions in order.

1. Is the activity possible here at all? For caves, that means a basaltic volcano within 100 km, since lava tubes form in basalt.
2. Does the cell look more like the Moon or more like Mars? Each body has a target profile (for example: very dry, bare ground, and for Mars also cold). The cell gets a score from 0 to 1 against each profile. If the two scores are within 0.03 of each other, the cell is labelled as suitable for both.
3. How good is it? The higher of the two scores is used to rank cells that share a label.

Scores are computed on percentiles of Earth's land rather than raw values, so temperature, rainfall and bare ground all sit on the same 0 to 1 scale.

### Step 3: compare terrain across three worlds

The elevation models of the Moon, Mars and Earth have pixels of about the same size (460 to 475 m), and each is summarized onto its body's grid, so a cell on the Moon covers about the same ground as a cell on Earth. For each cell we compute five numbers:

- typical slope (median)
- steep slope (90th percentile)
- roughness (median terrain ruggedness index)
- relief (90th percentile)
- hypsometric integral, which describes whether the cell is mostly high ground with a few low spots or the reverse

Two cells are similar when these five numbers are close after scaling. Every body is compared with every other, in both directions, which gives:

- for every cell, a likeness score to each other body, based on its 25 nearest neighbours there
- for every cell, its closest cell on each other body
- for 15 reference sites (Apollo landing sites, the lunar south pole, Jezero, Gale and others), the ten best matches on each other body, kept at least 300 km apart so the list is not ten neighbours of the same valley

On Earth the land-cover rules apply to this comparison, but the slope and roughness rules do not. A steep crater rim on the Moon should be allowed to match a steep place on Earth.

## Data

| Dataset | Source | Used for |
|---|---|---|
| MODIS MCD12C1 v061 land cover, 2022 | NASA LP DAAC | forest, urban, water, snow and bare ground per cell |
| GEDI gridded aboveground biomass | NASA ORNL DAAC | vegetation density |
| LOLA lunar elevation model, 64 pixels per degree | NASA GSFC | Moon terrain |
| MOLA Mars elevation mosaic, 463 m | NASA and USGS | Mars terrain |
| ETOPO 2022, 15 arc-seconds | NOAA | Earth terrain |
| WorldClim 2.1 bioclimatic variables | WorldClim | temperature, temperature range, rainfall, land mask |
| Holocene volcano list | Smithsonian Global Volcanism Program | distance to basaltic volcanoes |

MODIS and GEDI need a free NASA Earthdata login to download. The rest are direct downloads.

## What has data and what does not

Nothing in the app is a placeholder. Where an experiment is missing a measurement on a body, the app marks it with a "no data" badge and says what is missing.

- Rover testing and spacewalk are scored on Earth from the recommended downloads.
- Cave exploration and craters also need the volcano and impact structure lists (`volcanoes` and `earth_craters` on the Data page). Without them they have no sites.
- The Moon and Mars get no experiment labels yet, because the example experiments use measurements only Earth has (land cover, precipitation, air temperature). Their terrain comparison is complete.
- Biomass needs the GEDI download. No rule or score uses it.

## Limits

- A cell is about 55 km wide. A good small site can be hidden by its surroundings, for example a lava field next to a forest. This is a tool for narrowing down where to look, not for choosing a campsite.
- The thresholds and weights come from reasoning and from checking known sites. They have not been tuned against the literature.
- Scores are relative to Earth. "Very dry" means dry compared with the rest of Earth's land, which is still far wetter than Mars.
- The volcano list covers the last 12,000 years or so. Older lava tubes are missed.
- Volcano type stands in for rock type, because the volcano list has no rock-type column.
- Biomass data only covers 52°N to 52°S.

## Rebuilding the data

Needed before the app can show anything, and again whenever you change the rules or add a layer. The setup assumes Linux with mamba; see `env_setup.md`.

```
mamba env create -f environment.lock.yml
mamba activate spaceapps
```

Download the raw data first. In the app, open the Data page, tick what you need (the recommended set is already ticked) and press Download; when it is done, press Run the engine. Everything below is the same thing from a terminal.

Downloading: `python -m analog.download.downloads --recommended`, or name the datasets, for example `python -m analog.download.downloads etopo moon_lola mars_mola`. Running `python -m analog.download.downloads` on its own lists every dataset and what is on disk. Besides the recommended set, which is what the pipeline uses, there are optional global datasets for Earth, the Moon and Mars, grouped by kind so the same property can be compared across bodies: elevation, imagery, climate and temperature, light and dust (sunlight, albedo, aerosol, dust storms), surface properties (thermal inertia, rocks, sand), radar, composition (elements and minerals), water and ice, geology, crust and interior (crust thickness and density, gravity, magnetism), volcanoes, craters, caves, faults and named features, and (for Earth) access and people: travel time to cities and ports, roads, airports, population, night lights and protected areas. Large datasets download a sample by default (for example one year, or one Mars year), and an option next to them, usually ending in `_all`, downloads the whole thing. The Data page shows each option's size. Files go to `AnalogEngine/data/raw/`, and anything already there is skipped. MODIS and GEDI need a free [NASA Earthdata account](https://urs.earthdata.nasa.gov/users/new); set `EARTHDATA_USERNAME` and `EARTHDATA_PASSWORD` in the terminal before starting the download.

Then run the engine, which builds every body's measurements, applies the filters, compares every body with every other in both directions (Earth with the Moon, the Moon with Mars, and so on), scores the experiments on every body's cells as analogs of the other bodies, and puts everything into one result table per body:

```
cd AnalogEngine
python -m analog.engine
```

Every choice it makes (filter thresholds, which filters are on, what counts as alike, the factors and the experiments built from them) is in `AnalogEngine/settings/default/`, with a note on where each value comes from. Treat them as starting points. To try different values, copy that folder (for example to `settings/forest20/`), edit the copy, and run `python -m analog.engine --settings forest20`; its results are kept apart from the default ones. The first run computes the measurements, which takes about 40 minutes for Earth's terrain; later runs reuse them and take seconds.

An experiment (rover testing, spacewalk, cave exploration and craters are the examples) is one file in `settings/<set>/experiments/`, built from the factors in `settings/<set>/factors.toml`. A factor says once what an idea such as "dry" means; the experiment says how much of it is wanted, for which body, and how much it counts. The app's Experiments page is where they are defined: it lists the experiments, the factors and every measurement with the bodies that have data for it, lets you pick everything from those lists, refuses a definition the engine could not run, and shows what the last run made of each experiment (how many sites, and how the known check sites ranked). Saving writes the same files. From a terminal, `python -m analog.engine.define` prints the same lists, and `python -m analog.engine.define new <id>` starts a new experiment file with every key explained.

To send a setup and its results to someone, pack them into one file, optionally with a note on what to look at:

```
python -m analog.engine.share export --settings forest20 --note "forest rule at 20%: look at the rover sites"
python -m analog.engine.share load forest20-2026-11-19.analog.zip      on the other computer
```

Loading needs no downloads: it brings in the settings and the full results, and prints a summary. `python -m analog.engine.share show <set>` prints the summary again.

The engine's last step writes the app's data, `AnalogApp/public/data/analog.json` plus one `<body>.json.gz` per body (about 6 MB in all), so after `python -m analog.engine`, `npm run dev` in `AnalogApp/` shows the new results. To show a set loaded from a shared file instead: `python -m analog.engine app --settings <name>`.

The recommended downloads come to several gigabytes, mostly elevation data.

## Repository layout

```
AnalogEngine/     the data pipeline
  analog/         engine code
    engine/       runs the steps in order (python -m analog.engine), keeps their files, shares setups and results, and serves the app (python -m analog.engine.serve)
    bodies/       Earth, the Moon and Mars: size, coordinates, cells, surface conditions, named places
      definitions/  one file per body
    download/     data downloads (command line; the app's Data page uses them through engine/serve.py)
      definitions/  every dataset that can be downloaded, one file per kind of data
    layers/       what is measured per cell, built from the downloads
      definitions/  one file per layer: terrain, temperature, water, wind, light, surface, composition, geology, interior, land cover, points of interest, access
    filters.py    rules that keep or exclude cells
    compare.py    how alike cells of different bodies are
    experiments.py  how well cells suit each experiment as an analog of another body
  settings/       every adjustable choice (thresholds, on/off, weights, targets); default/ is the standard set
  data/sites.csv  named places on every body: known analogs, landing sites
  data/raw/       downloads (generated, not in the repository)
  data/processed/ measurements and results (generated, not in the repository)
AnalogApp/        the app: Earth, Moon and Mars, as a 3D globe or a flat map
  public/data/    the app's data, written by the engine (generated, not in the repository)
docs/             the hackathon's dataset notes and pitch briefing, and the scan of open space data (DATA_SCAN.md)
```

The hackathon's reasoning for the thresholds and profiles, and the dataset licences, are in `docs/DATASETS_AND_PIPELINE.md`. It describes the notebook version of the pipeline, which the engine has replaced; the notebooks are in the git history. `docs/DATA_SCAN.md` lists the open data for the Moon, Mars and their Earth counterparts that was found on 2026-11-22: what is in the download list, what can be compared across bodies, and what was left out, with addresses and sizes.
