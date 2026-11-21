"""Water and ice: water in the soil, and hydrogen that may be ice."""
from ..dataset import Dataset, Folder, Earthdata, mid_months


NAME = "Water and ice"
DATASETS = [
    # SMAP is sampled from 2023 because it has no data for August and September 2022
    Dataset(id="soil_moisture", body="earth", name="SMAP soil moisture (15th of every month of 2023)", source="NASA NSIDC DAAC", page="https://nsidc.org/data/spl3smp/versions/9", about="Water in the top few centimetres of soil", mb=420, files=Earthdata("SMAP_L3_SM_P_2023*.h5", [dict(short_name="SPL3SMP", version="009", granule_name=f"SMAP_L3_SM_P_{day:%Y%m%d}_*") for day in mid_months(2023)], count=12)),
    Dataset(id="soil_moisture_all", body="earth", name="SMAP soil moisture (every day of 2023)", source="NASA NSIDC DAAC", page="https://nsidc.org/data/spl3smp/versions/9", about="Water in the top few centimetres of soil, day by day", mb=12775, files=Earthdata("SMAP_L3_SM_P_2023*.h5", [dict(short_name="SPL3SMP", version="009", granule_name="SMAP_L3_SM_P_2023*")], count=365), folder="soil_moisture"),
    Dataset(id="moon_neutrons", body="moon", name="Lunar Prospector neutron counts (calibrated measurements)", source="NASA PDS", page="https://pds-geosciences.wustl.edu/missions/lunarp/reduced.html", about="Epithermal neutrons drop where there is hydrogen, likely ice; measurements along the orbit, to be binned onto a grid", mb=99, files=Folder("https://pds-geosciences.wustl.edu/lunar/lp-l-grs-3-rdr-v1/lp_2xxx/ns/", r"\w+_(high|low)\d+sec\.(dat|lbl|xml)", count=45)),
]
