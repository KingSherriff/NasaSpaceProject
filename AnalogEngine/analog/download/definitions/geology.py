"""Geology: rock units and their ages."""
from ..dataset import Dataset, File
from .urls import USGS_CATALOG


NAME = "Geology"
DATASETS = [
    Dataset(id="glim", body="earth", name="GLiM global lithological map (0.5 degree)", source="Hartmann and Moosdorf 2012", page="https://doi.pangaea.de/10.1594/PANGAEA.788537", about="Rock type, including basalt", mb=0.04, files=File("https://hdl.handle.net/10013/epic.39939.d001", name="hartmann-moosdorf_2012.zip", unzip=True)),
    Dataset(id="moon_geology", body="moon", name="Unified Geologic Map of the Moon (1:5M, 2020)", source="USGS", page=USGS_CATALOG + "unified_geologic_map_of_the_moon_1_5m_2020", about="Rock units: maria, highlands, crater materials", mb=224, files=File("https://asc-astropedia.s3.us-west-2.amazonaws.com/Moon/Geology/Unified_Geologic_Map_of_the_Moon_GIS_v2.zip", unzip=True)),
    Dataset(id="mars_geology", body="mars", name="Geologic Map of Mars (Tanaka et al. 2014)", source="USGS", page="https://pubs.usgs.gov/sim/3292/", about="Rock units and their ages", mb=809, files=File("https://pubs.usgs.gov/sim/3292/downloads/sim3292_database.zip", unzip=True)),
]
