"""Crust and interior: how thick the crust is and how it is magnetized. Measured from orbit by gravity and magnetism rather than seen, so the same quantity exists for every body."""
from ..dataset import Dataset, File, Invenio

CRUSTS = "https://zenodo.org/api/records/16751835"      # Broquet et al. 2025: the same method for Mercury, Venus, the Moon and Mars
CRUSTS_PAGE = "https://zenodo.org/records/16751835"
EMAG2 = "https://www.ngdc.noaa.gov/geomag/data/EMAG2/EMAG2_V3_20170530/"


NAME = "Crust and interior"
DATASETS = [
    Dataset(id="earth_crust", body="earth", name="CRUST1.0 crust model (1 degree)", source="Laske et al. 2013", page="https://igppweb.ucsd.edu/~gabi/crust1.html", about="Crust thickness, from seismology: thick under continents, thin under oceans", mb=1.2, files=File("https://igppweb.ucsd.edu/~gabi/crust1/crust1.0.tar.gz", unzip=True)),
    Dataset(id="moon_crust", body="moon", name="Crust thickness of the Moon from GRAIL gravity (40 km mean)", source="Broquet et al. 2025", page=CRUSTS_PAGE, about="Crust thickness: thick under the highlands, thin under the maria and basins", mb=64, files=Invenio(CRUSTS, r"Moon_CrustThickness_.+\.nc|readme\.txt", count=2)),
    Dataset(id="mars_crust", body="mars", name="Crust thickness of Mars from gravity, tied to InSight (60 km mean)", source="Broquet et al. 2025", page=CRUSTS_PAGE, about="Crust thickness: thick under the southern highlands, thin under the northern lowlands", mb=64, files=Invenio(CRUSTS, r"Mars_CrustThickness_.+\.nc|readme\.txt", count=2)),
    Dataset(id="earth_magnetic", body="earth", name="EMAG2 v3 magnetic anomaly, at 4 km altitude (2 arc-min)", source="NOAA NCEI", page="https://www.ncei.noaa.gov/products/earth-magnetic-model-anomaly-grid-2", about="Magnetism of the crust, from ships, aircraft and satellites", mb=240, files=File(EMAG2 + "EMAG2_V3_20170530_UpCont.tif")),
]
