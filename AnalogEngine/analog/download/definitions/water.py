"""Water and ice: water in the soil, frozen ground, hydrogen that may be ice, and the permanent shadow that keeps ice."""
from ..dataset import Dataset, Files, Folder, Earthdata, mid_months

PERMAFROST_NORTH = "https://store.pangaea.de/Publications/ObuJ-etal_2018/"
PERMAFROST_SOUTH = "https://store.pangaea.de/Publications/ObuJ-etal_2019/"
MOON_SOUTH_POLE = "https://pgda.gsfc.nasa.gov/data/LOLA_20mpp/"


NAME = "Water and ice"
DATASETS = [
    # SMAP is sampled from 2023 because it has no data for August and September 2022
    Dataset(id="soil_moisture", body="earth", name="SMAP soil moisture (15th of every month of 2023)", source="NASA NSIDC DAAC", page="https://nsidc.org/data/spl3smp/versions/9", about="Water in the top few centimetres of soil", mb=420, files=Earthdata("SMAP_L3_SM_P_2023*.h5", [dict(short_name="SPL3SMP", version="009", granule_name=f"SMAP_L3_SM_P_{day:%Y%m%d}_*") for day in mid_months(2023)], count=12)),
    Dataset(id="soil_moisture_all", body="earth", name="SMAP soil moisture (every day of 2023)", source="NASA NSIDC DAAC", page="https://nsidc.org/data/spl3smp/versions/9", about="Water in the top few centimetres of soil, day by day", mb=12775, files=Earthdata("SMAP_L3_SM_P_2023*.h5", [dict(short_name="SPL3SMP", version="009", granule_name="SMAP_L3_SM_P_2023*")], count=365), folder="soil_moisture"),
    Dataset(id="moon_neutrons", body="moon", name="Lunar Prospector neutron counts (calibrated measurements)", source="NASA PDS", page="https://pds-geosciences.wustl.edu/missions/lunarp/reduced.html", about="Epithermal neutrons drop where there is hydrogen, likely ice; measurements along the orbit, to be binned onto a grid", mb=99, files=Folder("https://pds-geosciences.wustl.edu/lunar/lp-l-grs-3-rdr-v1/lp_2xxx/ns/", r"\w+_(high|low)\d+sec\.(dat|lbl|xml)", count=45)),
    Dataset(id="permafrost", body="earth", name="Permafrost probability, north of 25 N and Antarctica (1 km, 2000 to 2016)", source="Obu et al. 2019 (ESA GlobPermafrost)", page="https://doi.org/10.1594/PANGAEA.888600", about="How likely the ground is frozen all year: the Earth counterpart of ground ice on Mars. 107 MB zipped, 2.4 GB unzipped", mb=107, files=Files({"UiO_PEX_PERPROB_5.0_20181128_2000_2016_NH.zip": PERMAFROST_NORTH + "UiO_PEX_PERPROB_5.0_20181128_2000_2016_NH.zip", "UiO_PEX_PERPROB_5.0_20181205_2000_2017_ANT.zip": PERMAFROST_SOUTH + "UiO_PEX_PERPROB_5.0_20181205_2000_2017_ANT.zip"}, unzip=True)),
    Dataset(id="permafrost_temperature", body="earth", name="Mean annual ground temperature at the top of the permafrost (1 km, 2000 to 2016)", source="Obu et al. 2019 (ESA GlobPermafrost)", page="https://doi.org/10.1594/PANGAEA.888600", about="How cold the frozen ground is", mb=380, files=Files({"UiO_PEX_MAGTM_5.0_20181127_2000_2016_NH.zip": PERMAFROST_NORTH + "UiO_PEX_MAGTM_5.0_20181127_2000_2016_NH.zip", "UiO_PEX_MAGTM_5.0_20181205_2000_2017_ANT.zip": PERMAFROST_SOUTH + "UiO_PEX_MAGTM_5.0_20181205_2000_2017_ANT.zip"}, unzip=True), folder="permafrost"),
    Dataset(id="moon_shadow", body="moon", name="Permanently shadowed regions over 1 square km, south of 80 S", source="NASA GSFC (Barker et al. 2023)", page="https://pgda.gsfc.nasa.gov/products/90", about="Ground the Sun never reaches, where ice can last", mb=21, files=Files({name: MOON_SOUTH_POLE + name for name in ["LPSR_80S_20MPP_ADJ_1km2.SHP", "LPSR_80S_20MPP_ADJ_1km2.SHX", "LPSR_80S_20MPP_ADJ_1km2.DBF", "LPSR_80S_20MPP_ADJ_1km2.PRJ"]})),
]
