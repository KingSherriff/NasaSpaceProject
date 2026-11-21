"""Pictures of the surface: what it looks like."""
from ..dataset import Dataset, File, Folder
from .urls import USGS_MOSAICS, USGS_CATALOG


NAME = "Imagery"
DATASETS = [
    Dataset(id="moon_wac", body="moon", name="LROC WAC global mosaic (100 m)", source="NASA / ASU / USGS", page=USGS_CATALOG + "moon_lro_lroc_wac_global_morphology_mosaic_100m", about="What the surface looks like", mb=5959, files=File(USGS_MOSAICS + "Lunar_LRO_LROC-WAC_Mosaic_global_100m_June2013.tif")),
    Dataset(id="mars_themis", body="mars", name="THEMIS daytime infrared mosaic (100 m, 48 tiles)", source="NASA / ASU", page="https://www.mars.asu.edu/data/thm_dir_100m/", about="What the surface looks like, in daytime thermal infrared", mb=22700, files=Folder("https://www.mars.asu.edu/data/thm_dir_100m/large/", r"lat-?\d+_lon\d+\.pgm", count=48)),
    Dataset(id="mars_ctx", body="mars", name="CTX global mosaic (5 m, 3,960 tiles, about 6 TB)", source="Caltech Murray Lab / NASA", page="https://murray-lab.caltech.edu/CTX/", about="What the surface looks like, in fine detail", mb=6240000, files=Folder("https://murray-lab.caltech.edu/CTX/V01/tiles/", r"MurrayLab_GlobalCTXMosaic_V01_E-?\d+_N-?\d+\.zip", count=3960)),
]
