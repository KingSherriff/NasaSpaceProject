"""Surface properties: rock, loose regolith, sand and dunes."""
from ..dataset import Dataset, File, Files, Folder, Earthdata
from .urls import DIVINER, LUNAR_MAPS

SOILGRIDS = "https://files.isric.org/soilgrids/latest/data_aggregated/"


NAME = "Surface properties"
DATASETS = [
    Dataset(id="moon_rocks", body="moon", name="Diviner rock abundance (70 S to 70 N)", source="NASA PDS", page="https://ode.rsl.wustl.edu/moon/pagehelp/Content/Missions_Instruments/Lunar%20Reconnaissance%20Orbiter%20(LRO)/DIVINER/GHRM.htm", about="How much of the surface is rock rather than fine regolith", mb=3303, files=File(DIVINER + "data_derived_ghrm/geotiff/dghrm_ra_sam_70s70n_tif.tif")),
    Dataset(id="moon_thermal_inertia", body="moon", name="Diviner H-parameter, regolith thermal inertia (70 S to 70 N)", source="NASA PDS (Hayne et al. 2017)", page=LUNAR_MAPS, about="How loose the top few centimetres are; the Moon counterpart of Mars thermal inertia", mb=1652, files=File(LUNAR_MAPS + "hpar_global_128ppd.fits")),
    Dataset(id="mars_thermal_inertia", body="mars", name="TES thermal inertia (Putzig and Mellon 2007), map picture", source="NASA / ASU", page="https://www.mars.asu.edu/data/tes_putzigti/nightside2007/", about="Loose sand and dust versus rock. A coloured picture of the map (8-bit RGB), not its values", mb=78, files=File("https://www.mars.asu.edu/data/tes_putzigti/nightside2007/NBmap2007.tif")),
    Dataset(id="soil_sand", body="earth", name="SoilGrids sand fraction, topsoil (5 km)", source="ISRIC", page="https://soilgrids.org/", about="Share of sand in the soil", mb=9.4, files=File(SOILGRIDS + "5000m/sand/sand_0-5cm_mean_5000.tif")),
    Dataset(id="soil_sand_all", body="earth", name="SoilGrids sand fraction, six depths (1 km)", source="ISRIC", page="https://soilgrids.org/", about="Share of sand in the soil, down to 2 m", mb=998, files=Folder(SOILGRIDS + "1000m/sand/", r"sand_[\d-]+cm_mean_1000\.tif", count=6), folder="soil_sand"),
    Dataset(id="aster_emissivity", body="earth", name="ASTER Global Emissivity Dataset (1 km, 24,873 tiles)", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-ag1km-003", about="Thermal emissivity, which picks out quartz sand and bare rock", mb=11400, files=Earthdata("AG1km.v003.*.h5", [dict(short_name="AG1km", version="003")], count=24873)),
    Dataset(id="mars_dunes", body="mars", name="Mars Global Digital Dune Database: mineral makeup of 109 dune fields", source="USGS", page="https://pubs.usgs.gov/publication/ofr20181164", about="Spreadsheets of the minerals TES saw in the largest dune fields (feldspar, pyroxene, olivine, sulfate, ...), with thermal inertia and albedo. Not their outlines: those are in mars_dunes_full", mb=3, files=File("https://pubs.usgs.gov/of/2018/1164/ofr20181164_dunedatabase.zip", unzip=True)),
    Dataset(id="mars_dunes_full", body="mars", name="Mars Global Digital Dune Database, full GIS packages for all latitudes", source="USGS", page="https://pubs.usgs.gov/of/2007/1158/", about="Dune fields from pole to pole, with their imagery", mb=6439, files=Files({"of2007-1158.zip": "https://pubs.usgs.gov/of/2007/1158/of2007-1158.zip", "NP_Dunes_DVD.zip": "https://pubs.usgs.gov/of/2010/1170/NP_Dunes_DVD.zip", "SP_GIS_Download_Package.zip": "https://pubs.usgs.gov/of/2012/1259/SP_GIS_Download_Package.zip"}, unzip=True), folder="mars_dunes"),
]
