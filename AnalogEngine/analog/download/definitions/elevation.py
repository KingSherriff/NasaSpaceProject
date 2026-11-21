"""Elevation models: the shape of the ground on each body."""
from ..dataset import Dataset, File, Folder
from .urls import USGS_MOSAICS, USGS_CATALOG

ETOPO = "https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/15s/15s_surface_elev_gtif/"


NAME = "Elevation"
DATASETS = [
    Dataset(id="etopo", body="earth", name="ETOPO 2022 surface elevation (15 arc-sec, 288 tiles)", source="NOAA NCEI", page="https://www.ncei.noaa.gov/products/etopo-global-relief-model", about="Terrain: slope, roughness, elevation", mb=5230, files=Folder(ETOPO, r"ETOPO_2022_v1_15s_\w+_surface\.tif", count=288), recommended=True),
    Dataset(id="moon_lola", body="moon", name="LOLA elevation model (64 px per degree)", source="NASA GSFC", page="https://pds-geosciences.wustl.edu/missions/lro/lola.htm", about="Terrain: slope, roughness, elevation", mb=737, files=File("https://pgda.gsfc.nasa.gov/data/LOLA_PA/LDEM64_PA_gridline_202405.grd"), recommended=True, folder="moon"),
    Dataset(id="moon_lola_118m", body="moon", name="LOLA elevation model (118 m)", source="NASA GSFC / USGS", page=USGS_CATALOG + "moon_lro_lola_dem_118m", about="Terrain at higher resolution", mb=8494, files=File(USGS_MOSAICS + "Lunar_LRO_LOLA_Global_LDEM_118m_Mar2014.tif")),
    Dataset(id="mars_mola", body="mars", name="MOLA elevation model (463 m)", source="NASA / USGS", page=USGS_CATALOG + "mars_mgs_mola_dem_463m", about="Terrain: slope, roughness, elevation", mb=2126, files=File(USGS_MOSAICS + "Mars_MGS_MOLA_DEM_mosaic_global_463m.tif"), recommended=True, folder="mars"),
    Dataset(id="mars_mola_hrsc", body="mars", name="MOLA and HRSC blended elevation model (200 m)", source="NASA / ESA / USGS", page=USGS_CATALOG + "mars_mgs_mola_mex_hrsc_blended_dem_global_200m", about="Terrain at higher resolution", mb=11384, files=File(USGS_MOSAICS + "Mars/HRSC_MOLA_Blend/Mars_HRSC_MOLA_BlendDEM_Global_200mp_v2.tif")),
]
