"""Land cover and vegetation: what covers the ground on Earth."""
from ..dataset import Dataset, Earthdata


NAME = "Land cover and vegetation"
DATASETS = [
    Dataset(id="modis", body="earth", name="MODIS MCD12C1 v061 land cover, 2022", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-mcd12c1-061", about="Forest, urban, water, snow and bare ground", mb=1244, files=Earthdata("MCD12C1.A2022*.hdf", [dict(short_name="MCD12C1", version="061", temporal=("2022-01-01", "2022-12-31"))]), recommended=True, folder="modis_lc"),
    Dataset(id="gedi", body="earth", name="GEDI gridded aboveground biomass (12 km)", source="NASA ORNL DAAC", page="https://cmr.earthdata.nasa.gov/search/concepts/C3043630107-ORNL_CLOUD.html", about="Vegetation density", mb=39, files=Earthdata("gediv002_agbd-a0-qf_vf_20190417_20230316_12000m.tif", [dict(concept_id="C3043630107-ORNL_CLOUD", granule_name="*agbd-a0-qf_vf_20190417_20230316_12000m.tif")]), recommended=True),
]
