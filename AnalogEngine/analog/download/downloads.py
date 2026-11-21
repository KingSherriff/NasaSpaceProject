"""Raw data downloads for Earth, the Moon and Mars. Every dataset is one line in GROUPS; files go to AnalogEngine/data/raw/<folder>/ and anything already on disk is skipped, so every download is safe to re-run.

Where a dataset is large, the default entry is a sensible sample (one year, one Mars year, topsoil only, ...) and an entry next to it, usually ending in _all, downloads the whole thing into the same folder.

Run from AnalogEngine/:
    python -m analog.download.download_ui                            pick datasets in a web page
    python -m analog.download.downloads                              list datasets and what is on disk
    python -m analog.download.downloads etopo moon_lola mars_mola    download those
    python -m analog.download.downloads --recommended                download the recommended set
"""
import io
import re
import csv
import html
import zipfile
import requests
import argparse
import threading
from pathlib import Path
from datetime import date
from typing import Callable
from urllib.parse import urljoin
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
from ..bodies import BODIES

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
STOP = threading.Event()

WORLDCLIM = "https://geodata.ucdavis.edu/climate/worldclim/2_1/base/"
ETOPO = "https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/15s/15s_surface_elev_gtif/"
USGS_MOSAICS = "https://planetarymaps.usgs.gov/mosaic/"
USGS_CATALOG = "https://astrogeology.usgs.gov/search/map/"
DIVINER = "https://pds-geosciences.wustl.edu/lro/urn-nasa-pds-lro_diviner_derived1/"
LUNAR_MAPS = "https://pds-geosciences.wustl.edu/lunar/urn-nasa-pds-chang_e_microwave_processed/miscellaneous/"
MINI_RF = "https://pds-geosciences.wustl.edu/lro/lro-l-mrflro-5-global-mosaic-v1/lromrf_1001/data/"
SOILGRIDS = "https://files.isric.org/soilgrids/latest/data_aggregated/"
MARS_DUST = "https://www-mars.lmd.jussieu.fr/mars/dust_climatology/index.html"
EMARS = "https://www.datacommons.psu.edu/download/meteorology/greybush/emars-1p0/data/"
S1GBM = "https://researchdata.tuwien.ac.at/api/records/n2d1v-gqb91"

class Cancelled(Exception):
    pass


def say(text, fraction=None):
    print(text)


def download(url, dest, report=say, session=requests):
    """Stream url to dest unless dest exists. Writes to .part first, so an interrupted download starts over."""
    if STOP.is_set():
        raise Cancelled
    dest = Path(dest)
    if dest.exists():
        return dest
    tmp = dest.with_name(dest.name + ".part")
    with session.get(url, stream=True, timeout=120) as response:
        response.raise_for_status()
        total = int(response.headers.get("Content-Length", 0)) / 1e6
        done = 0
        with open(tmp, "wb") as fh:
            for chunk in response.iter_content(chunk_size=1 << 20):
                if STOP.is_set():
                    raise Cancelled
                fh.write(chunk)
                done += len(chunk) / 1e6
                if total:
                    report(f"{dest.name}: {done:,.0f} of {total:,.0f} MB", done / total)
                else:
                    report(f"{dest.name}: {done:,.0f} MB")
    tmp.replace(dest)
    return dest


def download_all(files, folder, report, session=requests):
    """Download (url, name) pairs into folder, four at a time, reporting how many are done. A single file reports its own progress instead."""
    if len(files) == 1:
        url, name = files[0]
        download(url, folder / name, report, session)
        return
    get = lambda file: download(file[0], folder / file[1], lambda *_: None, session)
    with ThreadPoolExecutor(4) as pool:
        for i, _ in enumerate(pool.map(get, files), start=1):
            report(f"file {i} of {len(files)}", i / len(files))


def unzip(path, folder, report):
    report(f"unzipping {path.name}")
    with zipfile.ZipFile(path) as archive:
        archive.extractall(folder)


def mid_months(year):
    """The 15th of every month, for sampling a year of a daily product."""
    return [date(year, month, 15) for month in range(1, 13)]


# ----------------------------------------------------------------------------- ways a dataset's files are fetched
# Each kind knows how to fetch its files into a folder and which of them are already there.

@dataclass
class File:
    """One file from a URL, saved under its own name (or name), and unzipped next to itself if unzip is set."""
    url: str
    name: str = ""
    unzip: bool = False
    count = 1

    @property
    def filename(self):
        return self.name or self.url.rsplit("/", 1)[-1]

    def on_disk(self, folder):
        return [path for path in [folder / self.filename] if path.exists()]

    def fetch(self, folder, report):
        download(self.url, folder / self.filename, report)
        if self.unzip:
            unzip(folder / self.filename, folder, report)


@dataclass
class Files:
    """Several files from known URLs, given as {saved name: url}, each unzipped if unzip is set."""
    urls: dict
    unzip: bool = False

    @property
    def count(self):
        return len(self.urls)

    def on_disk(self, folder):
        return [folder / name for name in self.urls if (folder / name).exists()]

    def fetch(self, folder, report):
        download_all([(url, name) for name, url in self.urls.items()], folder, report)
        if self.unzip:
            for name in self.urls:
                unzip(folder / name, folder, report)


class Listing:
    """Shared by Folder, Figshare and Invenio: every listed file whose name matches pattern. Each says in files() how to list (url, name) pairs."""

    def on_disk(self, folder):
        return sorted(path for path in folder.iterdir() if path.suffix != ".part" and re.fullmatch(self.pattern, path.name))

    def fetch(self, folder, report):
        report("listing files")
        files = [(url, name) for url, name in self.files() if re.fullmatch(self.pattern, name)]
        if not files:
            raise RuntimeError(f"no listed files match {self.pattern}")
        download_all(files, folder, report)


@dataclass
class Folder(Listing):
    """Files linked from a web folder listing."""
    url: str
    pattern: str
    count: int

    def files(self):
        listing = requests.get(self.url, timeout=180)
        listing.raise_for_status()
        urls = {urljoin(self.url, href) for href in re.findall(r"""(?i)href\s*=\s*["']([^"'?#]+)["']""", listing.text)}
        return [(url, url.rsplit("/", 1)[-1]) for url in sorted(urls)]


@dataclass
class Figshare(Listing):
    """Files of a figshare dataset; the Open University's ORDO repository runs on figshare."""
    article: int
    pattern: str
    count: int

    def files(self):
        response = requests.get(f"https://api.figshare.com/v2/articles/{self.article}", timeout=60)
        response.raise_for_status()
        return [(file["download_url"], file["name"]) for file in response.json()["files"]]


@dataclass
class Invenio(Listing):
    """Files of an InvenioRDM record, such as TU Wien's research data repository. record is the record's API URL."""
    record: str
    pattern: str
    count: int

    def files(self):
        response = requests.get(self.record + "/files", timeout=60)
        response.raise_for_status()
        return [(entry["links"]["content"], entry["key"]) for entry in response.json()["entries"]]


@dataclass
class Earthdata:
    """Files found with NASA CMR searches and downloaded with the Earthdata login: every hit of every search. file is a glob for the saved names."""
    file: str
    searches: list
    count: int = 1

    def on_disk(self, folder):
        return sorted(path for path in folder.glob(self.file) if path.suffix != ".part")

    def fetch(self, folder, report):
        earthaccess = earthdata_login()
        report("searching NASA CMR")
        urls = [hit.data_links()[0] for search in self.searches for hit in earthaccess.search_data(**search)]
        if not urls:
            raise RuntimeError(f"nothing found in NASA CMR for {self.searches}")
        download_all([(url, url.rsplit("/", 1)[-1]) for url in urls], folder, report, session=earthaccess.get_requests_https_session())


@dataclass
class Query:
    """A file built from a web service query: make(report) returns its contents."""
    make: Callable
    name: str
    count = 1

    def on_disk(self, folder):
        return [path for path in [folder / self.name] if path.exists()]

    def fetch(self, folder, report):
        (folder / self.name).write_bytes(self.make(report))


def earthdata_login():
    """earthaccess, logged in from a saved login or EARTHDATA_* environment variables. Never prompts, so it cannot hang behind the web page."""
    import earthaccess
    for strategy in ("environment", "netrc"):
        try:
            if earthaccess.login(strategy=strategy).authenticated:
                return earthaccess
        except Exception:
            pass
    raise RuntimeError("no working NASA Earthdata login. Set EARTHDATA_USERNAME and EARTHDATA_PASSWORD in the terminal, then start the download again from it")


# ----------------------------------------------------------------------------- web service queries

def volcanoes(report):
    """Smithsonian GVP Holocene volcanoes from their WFS, as CSV."""
    wfs = "https://webservices.volcano.si.edu/geoserver/GVP-VOTW/wfs"
    capabilities = requests.get(wfs, params={"service": "WFS", "request": "GetCapabilities"}, timeout=60).text
    layers = [name for name in re.findall(r"<(?:wfs:)?Name>([^<]+)</(?:wfs:)?Name>", capabilities) if "holocene" in name.lower() and "volcan" in name.lower()]
    if not layers:
        raise RuntimeError("the GVP WFS has no Holocene volcano layer")
    report(f"requesting {layers[0]}")
    response = requests.get(wfs, params={"service": "WFS", "version": "1.0.0", "request": "GetFeature", "typeName": layers[0], "outputFormat": "csv"}, timeout=120)
    response.raise_for_status()
    if response.text.lstrip().startswith("<"):
        raise RuntimeError("the GVP WFS returned an error instead of CSV: " + response.text[:300])
    return response.content


def earth_craters(report):
    """Impact structures on Earth from Wikidata (CC0): instances of "impact crater" (Q55818), as CSV."""
    query = """
    SELECT ?item ?itemLabel ?lat ?lon ?diam WHERE {
      ?item wdt:P31/wdt:P279* wd:Q55818 ; p:P625/psv:P625 ?c .
      ?c wikibase:geoGlobe wd:Q2 ; wikibase:geoLatitude ?lat ; wikibase:geoLongitude ?lon .
      OPTIONAL { ?item wdt:P2386 ?diam }
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en" }
    }"""
    report("querying Wikidata")
    response = requests.get("https://query.wikidata.org/sparql", params={"query": query}, timeout=120, headers={"Accept": "text/csv", "User-Agent": "analog-finder-hackathon/0.1"})
    response.raise_for_status()
    return response.content


def mars_craters(report):
    """Robbins & Hynek 2012 Mars crater database from the USGS OGC API, read page by page until a page comes back empty, as CSV."""
    url = "https://astrogeology.usgs.gov/pygeoapi/collections/mars/robbinsv1/items"
    rows = ["craterid,lat,lon_e,diamkm"]
    while True:
        if STOP.is_set():
            raise Cancelled
        page = requests.get(url, params={"f": "json", "limit": 10000, "offset": len(rows) - 1}, timeout=120)
        page.raise_for_status()
        craters = [feature["properties"] for feature in page.json()["features"]]
        if not craters:
            return "\n".join(rows).encode()
        rows += [f"{c['craterid']},{c['lat']},{c['lon_e']},{c['diamkm']}" for c in craters]
        report(f"{len(rows) - 1:,} craters")


def moon_pits(report):
    """LROC Lunar Pit Atlas: the atlas's table of pits (host feature, name, position, diameters), as CSV. The atlas publishes no data file, so this reads its HTML table."""
    report("reading the LROC pit atlas")
    page = requests.get("https://lroc.im-ldi.com/atlases/pits/list", timeout=120)
    page.raise_for_status()
    rows = [[html.unescape(re.sub(r"<[^>]+>|\s+", " ", cell)).strip() for cell in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", row)] for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", page.text)]
    if len(rows) < 2:
        raise RuntimeError("the LROC pit atlas page no longer has a table of pits")
    out = io.StringIO()
    csv.writer(out).writerows(rows)
    return out.getvalue().encode()


# ----------------------------------------------------------------------------- datasets

@dataclass
class Dataset:
    id: str
    body: str               # body id in analog.bodies
    name: str
    source: str             # who publishes it
    page: str               # landing page, for checking and citing
    about: str              # what it tells us
    mb: float               # rough download size
    files: File | Files | Folder | Figshare | Invenio | Earthdata | Query
    recommended: bool = False
    folder: str = ""        # under data/raw/; defaults to the id

    @property
    def path(self):
        return RAW / (self.folder or self.id)

    def on_disk(self):
        """This dataset's files that are already downloaded."""
        return self.files.on_disk(self.path) if self.path.exists() else []

    def have(self):
        return len(self.on_disk())


def asu_map(layer, width, height):
    """A global map picture from ASU's Mars map server. These layers are only published as pictures, not as data values."""
    return f"http://ms-mars.mars.asu.edu/{layer}?SERVICE=WMS&REQUEST=GetMap&FORMAT=image/png&WIDTH={width}&HEIGHT={height}&SRS=JMARS:4&BBOX=-180,-90,180,90&STYLES=&VERSION=1.1.1&LAYERS={layer}"


MARS_MAP_PICTURES = {
    "tes_hematite.png": asu_map("TES_Hematite", 1440, 720),
    "tes_feldspar.png": asu_map("TES_Feldspar", 1440, 720),
    "tes_plagioclase.png": asu_map("TES_Plagioclase", 1440, 720),
    "tes_clinopyroxene.png": asu_map("TES_Clinopyroxene", 1440, 720),
    "tes_orthopyroxene.png": asu_map("TES_Orthopyroxene", 1440, 720),
    "tes_olivine.png": asu_map("TES_Olivine", 1440, 720),
    "tes_glass_clay.png": asu_map("TES_Glass_Clay", 1440, 720),
    "tes_dust.png": asu_map("TES_Dust", 1440, 720),
    "tes_quartz.png": asu_map("TES_Quartz", 1440, 720),
    "tes_amphibole.png": asu_map("TES_Amphibole", 1440, 720),
    "irtm_rock_abundance.png": asu_map("VI_blocks", 360, 180),
    "tes_dust_cover_index.png": "https://www.mars.asu.edu/data/tes_ruffdust/large/tes_ruffdust.png",
    "mola_roughness.png": "https://www.mars.asu.edu/data/mola_roughness/mola_roughness.png",
}


# Grouped by kind of data; the web page shows each group as a section, in this order. Recommended = what the pipeline uses today.
GROUPS = {
    "Elevation": [
        Dataset(id="etopo", body="earth", name="ETOPO 2022 surface elevation (15 arc-sec, 288 tiles)", source="NOAA NCEI", page="https://www.ncei.noaa.gov/products/etopo-global-relief-model", about="Terrain: slope, roughness, elevation", mb=5230, files=Folder(ETOPO, r"ETOPO_2022_v1_15s_\w+_surface\.tif", count=288), recommended=True),
        Dataset(id="moon_lola", body="moon", name="LOLA elevation model (64 px per degree)", source="NASA GSFC", page="https://pds-geosciences.wustl.edu/missions/lro/lola.htm", about="Terrain: slope, roughness, elevation", mb=737, files=File("https://pgda.gsfc.nasa.gov/data/LOLA_PA/LDEM64_PA_gridline_202405.grd"), recommended=True, folder="moon"),
        Dataset(id="moon_lola_118m", body="moon", name="LOLA elevation model (118 m)", source="NASA GSFC / USGS", page=USGS_CATALOG + "moon_lro_lola_dem_118m", about="Terrain at higher resolution", mb=8494, files=File(USGS_MOSAICS + "Lunar_LRO_LOLA_Global_LDEM_118m_Mar2014.tif")),
        Dataset(id="mars_mola", body="mars", name="MOLA elevation model (463 m)", source="NASA / USGS", page=USGS_CATALOG + "mars_mgs_mola_dem_463m", about="Terrain: slope, roughness, elevation", mb=2126, files=File(USGS_MOSAICS + "Mars_MGS_MOLA_DEM_mosaic_global_463m.tif"), recommended=True, folder="mars"),
        Dataset(id="mars_mola_hrsc", body="mars", name="MOLA and HRSC blended elevation model (200 m)", source="NASA / ESA / USGS", page=USGS_CATALOG + "mars_mgs_mola_mex_hrsc_blended_dem_global_200m", about="Terrain at higher resolution", mb=11384, files=File(USGS_MOSAICS + "Mars/HRSC_MOLA_Blend/Mars_HRSC_MOLA_BlendDEM_Global_200mp_v2.tif")),
    ],
    "Imagery": [
        Dataset(id="moon_wac", body="moon", name="LROC WAC global mosaic (100 m)", source="NASA / ASU / USGS", page=USGS_CATALOG + "moon_lro_lroc_wac_global_morphology_mosaic_100m", about="What the surface looks like", mb=5959, files=File(USGS_MOSAICS + "Lunar_LRO_LROC-WAC_Mosaic_global_100m_June2013.tif")),
        Dataset(id="mars_themis", body="mars", name="THEMIS daytime infrared mosaic (100 m, 48 tiles)", source="NASA / ASU", page="https://www.mars.asu.edu/data/thm_dir_100m/", about="What the surface looks like, in daytime thermal infrared", mb=22700, files=Folder("https://www.mars.asu.edu/data/thm_dir_100m/large/", r"lat-?\d+_lon\d+\.pgm", count=48)),
        Dataset(id="mars_ctx", body="mars", name="CTX global mosaic (5 m, 3,960 tiles, about 6 TB)", source="Caltech Murray Lab / NASA", page="https://murray-lab.caltech.edu/CTX/", about="What the surface looks like, in fine detail", mb=6240000, files=Folder("https://murray-lab.caltech.edu/CTX/V01/tiles/", r"MurrayLab_GlobalCTXMosaic_V01_E-?\d+_N-?\d+\.zip", count=3960)),
    ],
    "Climate and temperature": [
        Dataset(id="worldclim", body="earth", name="WorldClim 2.1 bioclimatic variables (10 arc-min)", source="WorldClim", page="https://www.worldclim.org/data/worldclim21.html", about="Temperature, rainfall, land mask", mb=50, files=File(WORLDCLIM + "wc2.1_10m_bio.zip", unzip=True), recommended=True),
        Dataset(id="vapr", body="earth", name="WorldClim 2.1 water vapour pressure (10 arc-min)", source="WorldClim", page="https://www.worldclim.org/data/worldclim21.html", about="Humidity", mb=27, files=File(WORLDCLIM + "wc2.1_10m_vapr.zip", unzip=True), folder="worldclim"),
        Dataset(id="worldclim_wind", body="earth", name="WorldClim 2.1 wind speed (10 arc-min)", source="WorldClim", page="https://www.worldclim.org/data/worldclim21.html", about="Monthly wind speed", mb=28, files=File(WORLDCLIM + "wc2.1_10m_wind.zip", unzip=True), folder="worldclim"),
        Dataset(id="modis_lst", body="earth", name="MODIS land surface temperature, day and night (monthly, 2022)", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-mod11c3-061", about="Ground temperature, comparable with Diviner on the Moon (WorldClim is air temperature)", mb=835, files=Earthdata("MOD11C3.A2022*.hdf", [dict(short_name="MOD11C3", version="061", granule_name="MOD11C3.A2022*")], count=12)),
        Dataset(id="modis_lst_all", body="earth", name="MODIS land surface temperature, day and night (monthly, 2000 to now)", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-mod11c3-061", about="Ground temperature, the whole record", mb=22500, files=Earthdata("MOD11C3.A*.hdf", [dict(short_name="MOD11C3", version="061")], count=321), folder="modis_lst"),
        Dataset(id="moon_temperature", body="moon", name="Diviner surface temperature by local time (0.5 degree, 18 tables)", source="NASA PDS", page="https://pds-geosciences.wustl.edu/missions/lro/diviner.htm", about="Day and night temperatures, every 15 minutes of the lunar day", mb=2810, files=Folder(DIVINER + "data_derived_gcp/", r"global_cumul_avg_cyl_\w+_002\.tab", count=18)),
        Dataset(id="mars_climate", body="mars", name="OpenMARS reanalysis, Mars Year 33 (2-hourly)", source="Open University", page="https://ordo.open.ac.uk/articles/dataset/OpenMARS_continuous_MY28-35_standard_database/24573205", about="Surface and air temperature, pressure, wind and dust: spacecraft observations blended into a climate model, like the Mars Climate Database", mb=9000, files=Figshare(24573205, r"openmars_my33_.+\.nc|OpenMARS-MY28-35-reference-manual\.pdf", count=23)),
        Dataset(id="mars_climate_all", body="mars", name="OpenMARS reanalysis, Mars Years 27 to 35 (2-hourly)", source="Open University", page="https://ordo.open.ac.uk/articles/dataset/OpenMARS_continuous_MY28-35_standard_database/24573205", about="Surface and air temperature, pressure, wind and dust, every year", mb=72800, files=Figshare(24573205, r"openmars_my\d+_.+\.nc|OpenMARS-MY28-35-reference-manual\.pdf", count=180), folder="mars_climate"),
        Dataset(id="mars_water_vapour", body="mars", name="OpenMARS water vapour (2-hourly)", source="Open University", page="https://ordo.open.ac.uk/articles/dataset/OpenMARS_water_vapour_database/7315418", about="Water vapour in the air, the Mars counterpart of WorldClim vapour pressure", mb=100, files=Figshare(7315418, r"openmars_vap_.+\.nc|OpenMARS-water-reference-manual\.pdf", count=24)),
        Dataset(id="mars_emars", body="mars", name="EMARS reanalysis, analysis mean (Mars Years 24 to 33, hourly)", source="Penn State", page="https://www.datacommons.psu.edu/download/meteorology/greybush/emars-1p0/a_landing_page.html", about="Temperature, wind, surface pressure, dust and ice; an alternative to OpenMARS", mb=187904, files=Folder(EMARS, r"emars_v1\.0_anal_mean_MY\d+_Ls\d+-\d+\.nc", count=98)),
        Dataset(id="mars_emars_all", body="mars", name="EMARS reanalysis, every product (Mars Years 24 to 33, hourly)", source="Penn State", page="https://www.datacommons.psu.edu/download/meteorology/greybush/emars-1p0/a_landing_page.html", about="Analysis and background means, spread, ensemble members and observation counts", mb=1196648, files=Folder(EMARS, r"emars_v1\.0_.+\.nc", count=393), folder="mars_emars"),
    ],
    "Light and dust": [
        Dataset(id="worldclim_srad", body="earth", name="WorldClim 2.1 solar radiation (10 arc-min)", source="WorldClim", page="https://www.worldclim.org/data/worldclim21.html", about="Monthly sunlight reaching the ground", mb=16, files=File(WORLDCLIM + "wc2.1_10m_srad.zip", unzip=True), folder="worldclim"),
        Dataset(id="modis_albedo", body="earth", name="MODIS albedo (15th of every month of 2022)", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-mcd43c3-061", about="How much light the ground reflects", mb=2358, files=Earthdata("MCD43C3.A2022*.hdf", [dict(short_name="MCD43C3", version="061", granule_name=f"MCD43C3.A{day:%Y%j}*") for day in mid_months(2022)], count=12)),
        Dataset(id="modis_albedo_all", body="earth", name="MODIS albedo (every day of 2022)", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-mcd43c3-061", about="How much light the ground reflects, day by day", mb=71639, files=Earthdata("MCD43C3.A2022*.hdf", [dict(short_name="MCD43C3", version="061", granule_name="MCD43C3.A2022*")], count=365), folder="modis_albedo"),
        Dataset(id="moon_reflectance", body="moon", name="LROC WAC normalized reflectance, 604 nm (70 S to 70 N)", source="NASA PDS", page=LUNAR_MAPS, about="How much light the surface reflects", mb=1652, files=File(LUNAR_MAPS + "wac_hapke_604nm_70N70S_64ppd.fits")),
        Dataset(id="mars_albedo", body="mars", name="TES albedo (7.4 km)", source="NASA / ASU / USGS", page=USGS_CATALOG + "mars_mgs_tes_global_bolometric_albedo_map_7410m", about="How much light the surface reflects", mb=16.6, files=File(USGS_MOSAICS + "Mars_MGS_TES_Albedo_mosaic_global_7410m.tif")),
        Dataset(id="modis_aerosol", body="earth", name="MODIS aerosol optical depth (monthly, 2022)", source="NASA LAADS DAAC", page="https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/MOD08_M3", about="Dust and haze in the air", mb=4324, files=Earthdata("MOD08_M3.A2022*.hdf", [dict(short_name="MOD08_M3", version="6.1", granule_name="MOD08_M3.A2022*")], count=12)),
        Dataset(id="modis_aerosol_all", body="earth", name="MODIS aerosol optical depth (monthly, 2000 to now)", source="NASA LAADS DAAC", page="https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/MOD08_M3", about="Dust and haze in the air, the whole record", mb=116041, files=Earthdata("MOD08_M3.A*.hdf", [dict(short_name="MOD08_M3", version="6.1")], count=321), folder="modis_aerosol"),
        Dataset(id="mars_dust", body="mars", name="Dust optical depth, Mars Year 33", source="LMD (Montabone et al.)", page=MARS_DUST, about="Dust in the air, which sets how much sunlight reaches the ground; also the dust input of the Mars Climate Database", mb=58, files=Folder(MARS_DUST, r"dustscenario_MY33_v[\d-]+\.nc", count=1)),
        Dataset(id="mars_dust_all", body="mars", name="Dust optical depth, Mars Years 24 to 36 (scenarios and gridded maps)", source="LMD (Montabone et al.)", page=MARS_DUST, about="Dust in the air, every year", mb=2133, files=Folder(MARS_DUST, r"(dustscenario|griddedcdod)_MY\d+_v[\d-]+\.nc", count=29), folder="mars_dust"),
    ],
    "Land cover and vegetation": [
        Dataset(id="modis", body="earth", name="MODIS MCD12C1 v061 land cover, 2022", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-mcd12c1-061", about="Forest, urban, water, snow and bare ground", mb=1244, files=Earthdata("MCD12C1.A2022*.hdf", [dict(short_name="MCD12C1", version="061", temporal=("2022-01-01", "2022-12-31"))]), recommended=True, folder="modis_lc"),
        Dataset(id="gedi", body="earth", name="GEDI gridded aboveground biomass (12 km)", source="NASA ORNL DAAC", page="https://cmr.earthdata.nasa.gov/search/concepts/C3043630107-ORNL_CLOUD.html", about="Vegetation density", mb=39, files=Earthdata("gediv002_agbd-a0-qf_vf_20190417_20230316_12000m.tif", [dict(concept_id="C3043630107-ORNL_CLOUD", granule_name="*agbd-a0-qf_vf_20190417_20230316_12000m.tif")]), recommended=True),
    ],
    "Surface properties": [
        Dataset(id="moon_rocks", body="moon", name="Diviner rock abundance (70 S to 70 N)", source="NASA PDS", page="https://ode.rsl.wustl.edu/moon/pagehelp/Content/Missions_Instruments/Lunar%20Reconnaissance%20Orbiter%20(LRO)/DIVINER/GHRM.htm", about="How much of the surface is rock rather than fine regolith", mb=3303, files=File(DIVINER + "data_derived_ghrm/geotiff/dghrm_ra_sam_70s70n_tif.tif")),
        Dataset(id="moon_thermal_inertia", body="moon", name="Diviner H-parameter, regolith thermal inertia (70 S to 70 N)", source="NASA PDS (Hayne et al. 2017)", page=LUNAR_MAPS, about="How loose the top few centimetres are; the Moon counterpart of Mars thermal inertia", mb=1652, files=File(LUNAR_MAPS + "hpar_global_128ppd.fits")),
        Dataset(id="mars_thermal_inertia", body="mars", name="TES thermal inertia (Putzig and Mellon 2007)", source="NASA / ASU", page="https://www.mars.asu.edu/data/tes_putzigti/nightside2007/", about="Loose sand and dust versus rock", mb=78, files=File("https://www.mars.asu.edu/data/tes_putzigti/nightside2007/NBmap2007.tif")),
        Dataset(id="soil_sand", body="earth", name="SoilGrids sand fraction, topsoil (5 km)", source="ISRIC", page="https://soilgrids.org/", about="Share of sand in the soil", mb=9.4, files=File(SOILGRIDS + "5000m/sand/sand_0-5cm_mean_5000.tif")),
        Dataset(id="soil_sand_all", body="earth", name="SoilGrids sand fraction, six depths (1 km)", source="ISRIC", page="https://soilgrids.org/", about="Share of sand in the soil, down to 2 m", mb=998, files=Folder(SOILGRIDS + "1000m/sand/", r"sand_[\d-]+cm_mean_1000\.tif", count=6), folder="soil_sand"),
        Dataset(id="aster_emissivity", body="earth", name="ASTER Global Emissivity Dataset (1 km, 24,873 tiles)", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-ag1km-003", about="Thermal emissivity, which picks out quartz sand and bare rock", mb=11400, files=Earthdata("AG1km.v003.*.h5", [dict(short_name="AG1km", version="003")], count=24873)),
        Dataset(id="mars_dunes", body="mars", name="Mars Global Digital Dune Database, equatorial and south polar", source="USGS", page="https://pubs.usgs.gov/publication/ofr20181164", about="Dune field outlines", mb=3, files=File("https://pubs.usgs.gov/of/2018/1164/ofr20181164_dunedatabase.zip", unzip=True)),
        Dataset(id="mars_dunes_full", body="mars", name="Mars Global Digital Dune Database, full GIS packages for all latitudes", source="USGS", page="https://pubs.usgs.gov/of/2007/1158/", about="Dune fields from pole to pole, with their imagery", mb=6439, files=Files({"of2007-1158.zip": "https://pubs.usgs.gov/of/2007/1158/of2007-1158.zip", "NP_Dunes_DVD.zip": "https://pubs.usgs.gov/of/2010/1170/NP_Dunes_DVD.zip", "SP_GIS_Download_Package.zip": "https://pubs.usgs.gov/of/2012/1259/SP_GIS_Download_Package.zip"}, unzip=True), folder="mars_dunes"),
    ],
    "Radar": [
        Dataset(id="earth_radar_vv", body="earth", name="Sentinel-1 global backscatter model, VV (10 m, 6 continents)", source="TU Wien / ESA Copernicus", page="https://researchdata.tuwien.ac.at/records/n2d1v-gqb91", about="Radar brightness, which shows surface roughness; the Earth counterpart of Mini-RF", mb=1416921, files=Invenio(S1GBM, r"S1GBM_VV_mean_mosaic_v1_EQUI7_\w+\.zip", count=6), folder="earth_radar"),
        Dataset(id="earth_radar_vh", body="earth", name="Sentinel-1 global backscatter model, VH (10 m, 6 continents)", source="TU Wien / ESA Copernicus", page="https://researchdata.tuwien.ac.at/records/n2d1v-gqb91", about="Radar brightness in the cross polarisation", mb=1415864, files=Invenio(S1GBM, r"S1GBM_VH_mean_mosaic_v1_EQUI7_\w+\.zip", count=6), folder="earth_radar"),
        Dataset(id="moon_radar", body="moon", name="Mini-RF radar, circular polarization ratio (32 px per degree)", source="NASA PDS", page=MINI_RF + "32ppd/", about="Radar roughness and possible ice", mb=265, files=Folder(MINI_RF + "32ppd/", r"global_cpr_32ppd_simp_0c\.(img|lbl|xml)", count=3)),
        Dataset(id="moon_radar_128ppd", body="moon", name="Mini-RF radar, circular polarization ratio (128 px per degree)", source="NASA PDS", page=MINI_RF + "128ppd/", about="Radar roughness and possible ice, in more detail", mb=4247, files=Folder(MINI_RF + "128ppd/", r"global_cpr_128ppd_simp_0c\.(img|lbl|xml)", count=3), folder="moon_radar"),
        Dataset(id="moon_radar_all", body="moon", name="Mini-RF radar, every mosaic product (128 px per degree)", source="NASA PDS", page=MINI_RF + "128ppd/", about="All Stokes parameters and polarization products", mb=46714, files=Folder(MINI_RF + "128ppd/", r"global_\w+_128ppd_simp_0c\.(img|lbl|xml)", count=33), folder="moon_radar"),
    ],
    "Composition": [
        Dataset(id="moon_composition", body="moon", name="Lunar Prospector element abundances (2, 5 and 20 degree bins)", source="NASA PDS", page="https://pds-geosciences.wustl.edu/missions/lunarp/grs_elem_abundance.html", about="Major oxides, potassium, thorium and uranium", mb=12, files=Folder("https://pds-geosciences.wustl.edu/lunar/lp-l-grs-5-elem-abundance-v1/lp_9001/data/", r"lpgrs_.+\.(tab|lbl|xml|fmt)", count=10)),
        Dataset(id="mars_composition", body="mars", name="Mars Odyssey element maps (5 degree bins)", source="NASA PDS", page="https://pds-geosciences.wustl.edu/missions/odyssey/grs_elements.html", about="Water, silicon, iron, chlorine, potassium and thorium at low and mid latitudes", mb=1.3, files=Folder("https://pds-geosciences.wustl.edu/ody/ody-m-grs-5-elements-v1/odgm_xxxx/data/smoothed/", r"\w+_sr_5x5\.\w+", count=21)),
        Dataset(id="mars_map_pictures", body="mars", name="TES minerals, rock abundance, dust cover and roughness (map pictures, not values)", source="ASU", page="https://www.mars.asu.edu/data/", about="Coloured global maps; ASU publishes these layers only as pictures", mb=47, files=Files(MARS_MAP_PICTURES)),
    ],
    "Water and ice": [
        # SMAP is sampled from 2023 because it has no data for August and September 2022
        Dataset(id="soil_moisture", body="earth", name="SMAP soil moisture (15th of every month of 2023)", source="NASA NSIDC DAAC", page="https://nsidc.org/data/spl3smp/versions/9", about="Water in the top few centimetres of soil", mb=420, files=Earthdata("SMAP_L3_SM_P_2023*.h5", [dict(short_name="SPL3SMP", version="009", granule_name=f"SMAP_L3_SM_P_{day:%Y%m%d}_*") for day in mid_months(2023)], count=12)),
        Dataset(id="soil_moisture_all", body="earth", name="SMAP soil moisture (every day of 2023)", source="NASA NSIDC DAAC", page="https://nsidc.org/data/spl3smp/versions/9", about="Water in the top few centimetres of soil, day by day", mb=12775, files=Earthdata("SMAP_L3_SM_P_2023*.h5", [dict(short_name="SPL3SMP", version="009", granule_name="SMAP_L3_SM_P_2023*")], count=365), folder="soil_moisture"),
        Dataset(id="moon_neutrons", body="moon", name="Lunar Prospector neutron counts (calibrated measurements)", source="NASA PDS", page="https://pds-geosciences.wustl.edu/missions/lunarp/reduced.html", about="Epithermal neutrons drop where there is hydrogen, likely ice; measurements along the orbit, to be binned onto a grid", mb=99, files=Folder("https://pds-geosciences.wustl.edu/lunar/lp-l-grs-3-rdr-v1/lp_2xxx/ns/", r"\w+_(high|low)\d+sec\.(dat|lbl|xml)", count=45)),
    ],
    "Geology": [
        Dataset(id="glim", body="earth", name="GLiM global lithological map (0.5 degree)", source="Hartmann and Moosdorf 2012", page="https://doi.pangaea.de/10.1594/PANGAEA.788537", about="Rock type, including basalt", mb=0.04, files=File("https://hdl.handle.net/10013/epic.39939.d001", name="hartmann-moosdorf_2012.zip", unzip=True)),
        Dataset(id="moon_geology", body="moon", name="Unified Geologic Map of the Moon (1:5M, 2020)", source="USGS", page=USGS_CATALOG + "unified_geologic_map_of_the_moon_1_5m_2020", about="Rock units: maria, highlands, crater materials", mb=224, files=File("https://asc-astropedia.s3.us-west-2.amazonaws.com/Moon/Geology/Unified_Geologic_Map_of_the_Moon_GIS_v2.zip", unzip=True)),
        Dataset(id="mars_geology", body="mars", name="Geologic Map of Mars (Tanaka et al. 2014)", source="USGS", page="https://pubs.usgs.gov/sim/3292/", about="Rock units and their ages", mb=809, files=File("https://pubs.usgs.gov/sim/3292/downloads/sim3292_database.zip", unzip=True)),
    ],
    "Volcanoes, craters and caves": [
        Dataset(id="volcanoes", body="earth", name="Holocene volcanoes", source="Smithsonian Global Volcanism Program", page="https://volcano.si.edu/", about="Cave exploration: distance to basaltic volcanoes", mb=2, files=Query(volcanoes, "holocene_volcanoes.csv"), recommended=True, folder="gvp"),
        Dataset(id="earth_craters", body="earth", name="Impact structures on Earth", source="Wikidata", page="https://www.wikidata.org/wiki/Q55818", about="Craters: distance to impact structures", mb=0.1, files=Query(earth_craters, "wikidata_impact_craters.csv"), recommended=True, folder="craters"),
        Dataset(id="moon_craters", body="moon", name="Robbins 2018 lunar crater database (1 km and larger)", source="USGS Astrogeology", page=USGS_CATALOG + "moon_crater_database_v1_robbins", about="Crater positions and diameters", mb=96, files=File("https://astrogeology.usgs.gov/ckan/dataset/f89f5478-b69a-486c-b9b5-30d7b0c5ad2b/resource/c4f25cc2-4f8a-4207-a845-5e176da3ac5a/download/lunar_crater_database_robbins_2018", name="lunar_crater_database_robbins_2018.zip", unzip=True)),
        Dataset(id="moon_pits", body="moon", name="LROC Lunar Pit Atlas", source="LROC (ASU)", page="https://lroc.im-ldi.com/atlases/pits", about="Pits that may open into lava tubes, with positions and sizes", mb=0.1, files=Query(moon_pits, "lroc_pit_atlas.csv")),
        Dataset(id="mars_craters", body="mars", name="Robbins and Hynek 2012 Mars crater database (1 km and larger)", source="USGS Astrogeology", page="https://astrogeology.usgs.gov/pygeoapi/collections/mars/robbinsv1?f=html", about="Positions and diameters of 384,343 craters", mb=180, files=Query(mars_craters, "robbins_2012_mars_craters.csv")),
        Dataset(id="mars_caves", body="mars", name="Mars Global Cave Candidate Catalog", source="USGS Astrogeology", page=USGS_CATALOG + "mars_global_cave_candidate_catalog_v1_cushing", about="Over 1,000 possible cave entrances", mb=1.8, files=File("https://astrogeology.usgs.gov/ckan/dataset/c2960f77-ee20-4cc6-ac85-abbecc0fc7f6/resource/ccd54fb2-9a50-46bf-8971-80c241bb2f40/download/mars_cave_catalog.zip", unzip=True)),
    ],
}
DATASETS = {dataset.id: dataset for datasets in GROUPS.values() for dataset in datasets}


# ----------------------------------------------------------------------------- running downloads

def fetch(dataset, report=say):
    """Download one dataset unless it is complete, then check that the expected files are there."""
    if dataset.have() >= dataset.files.count:
        return "already on disk"
    dataset.path.mkdir(parents=True, exist_ok=True)
    dataset.files.fetch(dataset.path, report)
    if dataset.have() < dataset.files.count:
        raise RuntimeError(f"finished, but only {dataset.have()} of {dataset.files.count} expected files are in {dataset.path}")
    return "done"


def run(ids, report=say, on_status=print):
    """Download datasets in order. on_status(id, status) gets running / done / already on disk / cancelled / error: <message>. One failure does not stop the rest."""
    STOP.clear()
    for id in ids:
        if STOP.is_set():
            on_status(id, "cancelled")
            continue
        on_status(id, "running")
        try:
            on_status(id, fetch(DATASETS[id], report))
        except Cancelled:
            on_status(id, "cancelled")
        except Exception as error:
            on_status(id, f"error: {error}")


def listing():
    """Every dataset as a plain dict for the web page, in group order, with how many of its files are on disk."""
    return [dict(id=d.id, group=group, body=BODIES[d.body].name, name=d.name, source=d.source, page=d.page, about=d.about, mb=d.mb, recommended=d.recommended, login=isinstance(d.files, Earthdata), have=d.have(), count=d.files.count) for group, datasets in GROUPS.items() for d in datasets]


def main():
    parser = argparse.ArgumentParser(description="Download raw datasets into data/raw/, skipping what is already there.")
    parser.add_argument("ids", nargs="*", metavar="dataset", help=", ".join(DATASETS))
    parser.add_argument("--recommended", action="store_true", help="download the recommended set")
    args = parser.parse_args()

    ids = [d.id for d in DATASETS.values() if d.recommended] if args.recommended else args.ids
    if unknown := [id for id in ids if id not in DATASETS]:
        parser.error(f"unknown dataset {', '.join(unknown)}; choose from {', '.join(DATASETS)}")

    if not ids:
        for group, datasets in GROUPS.items():
            print(group)
            for d in datasets:
                print(f"  {d.id:<22} {BODIES[d.body].name:<6} {d.have():>5}/{d.files.count:<5} {'*' if d.recommended else ' '} {d.name}")
        print(f"\n* recommended. Files go to {RAW}")
        return

    run(ids, report=lambda text, fraction=None: print(f"\r  {text:<70}", end="", flush=True), on_status=lambda id, status: print(f"\r{id:<22} {status:<70}"))


if __name__ == "__main__":
    main()
