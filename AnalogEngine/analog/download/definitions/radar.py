"""Radar: how the surface scatters radar, which shows roughness and possible ice."""
from ..dataset import Dataset, Folder, Invenio

MINI_RF = "https://pds-geosciences.wustl.edu/lro/lro-l-mrflro-5-global-mosaic-v1/lromrf_1001/data/"
S1GBM = "https://researchdata.tuwien.ac.at/api/records/n2d1v-gqb91"


NAME = "Radar"
DATASETS = [
    Dataset(id="earth_radar_vv", body="earth", name="Sentinel-1 global backscatter model, VV (10 m, 6 continents)", source="TU Wien / ESA Copernicus", page="https://researchdata.tuwien.ac.at/records/n2d1v-gqb91", about="Radar brightness, which shows surface roughness; the Earth counterpart of Mini-RF", mb=1416921, files=Invenio(S1GBM, r"S1GBM_VV_mean_mosaic_v1_EQUI7_\w+\.zip", count=6), folder="earth_radar"),
    Dataset(id="earth_radar_vh", body="earth", name="Sentinel-1 global backscatter model, VH (10 m, 6 continents)", source="TU Wien / ESA Copernicus", page="https://researchdata.tuwien.ac.at/records/n2d1v-gqb91", about="Radar brightness in the cross polarisation", mb=1415864, files=Invenio(S1GBM, r"S1GBM_VH_mean_mosaic_v1_EQUI7_\w+\.zip", count=6), folder="earth_radar"),
    Dataset(id="moon_radar", body="moon", name="Mini-RF radar, circular polarization ratio (32 px per degree)", source="NASA PDS", page=MINI_RF + "32ppd/", about="Radar roughness and possible ice", mb=265, files=Folder(MINI_RF + "32ppd/", r"global_cpr_32ppd_simp_0c\.(img|lbl|xml)", count=3)),
    Dataset(id="moon_radar_128ppd", body="moon", name="Mini-RF radar, circular polarization ratio (128 px per degree)", source="NASA PDS", page=MINI_RF + "128ppd/", about="Radar roughness and possible ice, in more detail", mb=4247, files=Folder(MINI_RF + "128ppd/", r"global_cpr_128ppd_simp_0c\.(img|lbl|xml)", count=3), folder="moon_radar"),
    Dataset(id="moon_radar_all", body="moon", name="Mini-RF radar, every mosaic product (128 px per degree)", source="NASA PDS", page=MINI_RF + "128ppd/", about="All Stokes parameters and polarization products", mb=46714, files=Folder(MINI_RF + "128ppd/", r"global_\w+_128ppd_simp_0c\.(img|lbl|xml)", count=33), folder="moon_radar"),
]
