"""Crust and interior: how thick and dense the crust is, how gravity varies over it and how it is magnetized. Measured by gravity, seismology and magnetism rather than seen, so the same quantities exist for every body."""
from ..dataset import Dataset, File, Files, Invenio
from .urls import PDS, PGDA

MOON_GRAVITY = PDS + "grail/grail-l-lgrs-5-rdr-v1/grail_1001/extras/geotiff/"
MARS_GRAVITY = PDS + "mro/mro-m-rss-5-sdp-v1/mrors_1xxx/data/rsdmap/"
EARTH_GRAVITY = "https://cdn.obs-mip.fr/bgi/wgm_grid/data/"
MOON_MAGNETIC = "https://data.darts.isas.jaxa.jp/pub/pds3/sln-l-lmag-5-ma-map-v1.0/data/"

CRUSTS = "https://zenodo.org/api/records/16751835"      # Broquet et al. 2025: the same method for Mercury, Venus, the Moon and Mars
CRUSTS_PAGE = "https://zenodo.org/records/16751835"
EMAG2 = "https://www.ngdc.noaa.gov/geomag/data/EMAG2/EMAG2_V3_20170530/"


NAME = "Crust and interior"
DATASETS = [
    Dataset(id="earth_crust", body="earth", name="CRUST1.0 crust model (1 degree)", source="Laske et al. 2013", page="https://igppweb.ucsd.edu/~gabi/crust1.html", about="Crust thickness, from seismology: thick under continents, thin under oceans", mb=1.2, files=File("https://igppweb.ucsd.edu/~gabi/crust1/crust1.0.tar.gz", unzip=True)),
    Dataset(id="moon_crust", body="moon", name="Crust thickness of the Moon from GRAIL gravity (40 km mean)", source="Broquet et al. 2025", page=CRUSTS_PAGE, about="Crust thickness: thick under the highlands, thin under the maria and basins", mb=64, files=Invenio(CRUSTS, r"Moon_CrustThickness_.+\.nc|readme\.txt", count=2)),
    Dataset(id="mars_crust", body="mars", name="Crust thickness of Mars from gravity, tied to InSight (60 km mean)", source="Broquet et al. 2025", page=CRUSTS_PAGE, about="Crust thickness: thick under the southern highlands, thin under the northern lowlands", mb=64, files=Invenio(CRUSTS, r"Mars_CrustThickness_.+\.nc|readme\.txt", count=2)),
    Dataset(id="earth_magnetic", body="earth", name="EMAG2 v3 magnetic anomaly, at 4 km altitude (2 arc-min)", source="NOAA NCEI", page="https://www.ncei.noaa.gov/products/earth-magnetic-model-anomaly-grid-2", about="Magnetism of the crust, from ships, aircraft and satellites", mb=240, files=File(EMAG2 + "EMAG2_V3_20170530_UpCont.tif")),
    Dataset(id="moon_magnetic", body="moon", name="Kaguya magnetic anomaly map (1 degree)", source="JAXA DARTS", page="https://darts.isas.jaxa.jp/en/missions/kaguya", about="Magnetism of the crust: three components and the total field, with their errors", mb=0.6, files=Files({name: MOON_MAGNETIC + name for name in ["MA_MAP_001.img", "MA_MAP_001.lbl"]})),
    Dataset(id="mars_magnetic", body="mars", name="Mars Global Surveyor map of the crustal magnetic field (1 degree, at 400 km)", source="NASA GSFC (Connerney et al. 2005)", page="https://mgs-mager.gsfc.nasa.gov/publications/pnas_102_42_connerney/data/pnas_102_42_connerney_data.html", about="Magnetism of the crust: the change of the radial field along the orbit, which takes out the fields from outside", mb=2.1, files=File("https://mgs-mager.gsfc.nasa.gov/publications/pnas_102_42_connerney/data/pnas_102_42_connerney_dbr_map_data.txt")),
    Dataset(id="earth_gravity", body="earth", name="WGM2012 gravity anomalies, Bouguer and free-air (2 arc-min)", source="Bureau Gravimetrique International", page="https://bgi.obs-mip.fr/data-products/grids-and-models/wgm2012-global-model/", about="How gravity varies: free-air follows the terrain, Bouguer shows what lies under it", mb=467, files=Files({name: EARTH_GRAVITY + name for name in ["WGM2012_Bouguer_ponc_2min.grd", "WGM2012_Freeair_ponc_2min.grd"]})),
    Dataset(id="moon_gravity", body="moon", name="GRAIL gravity of the Moon, Bouguer and free-air (GRGM1200A to degree 180)", source="NASA GSFC / PDS", page="https://pgda.gsfc.nasa.gov/products/50", about="How gravity varies: the disturbance follows the terrain, Bouguer shows what lies under it", mb=133, files=Files({name: MOON_GRAVITY + name for name in ["gggrx_1200a_boug_l180.tif", "gggrx_1200a_dist_l180.tif"]})),
    Dataset(id="mars_gravity", body="mars", name="Gravity of Mars, Bouguer and free-air (GMM-3, 16 pixels per degree)", source="NASA GSFC / PDS", page="https://pgda.gsfc.nasa.gov/products/57", about="How gravity varies: free-air follows the terrain, Bouguer shows what lies under it", mb=265, files=Files({name: MARS_GRAVITY + name for name in ["ggmro_120_bouguer_90.img", "ggmro_120_bouguer_90.lbl", "ggmro_120_anom_100.img", "ggmro_120_anom_100.lbl"]})),
    Dataset(id="mars_crust_density", body="mars", name="Density of the crust of Mars from gravity and topography", source="NASA GSFC (Goossens et al. 2017)", page="https://pgda.gsfc.nasa.gov/products/63", about="How dense the crust is: lower under the volcanoes than a constant density would give", mb=1.1, files=File(PGDA + "MarsDensityRM1/density_crust_gmm3_rm1_l150.grd")),
]
