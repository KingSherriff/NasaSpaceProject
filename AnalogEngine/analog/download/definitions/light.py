"""Light and dust: sunlight, how much of it the ground reflects, and dust and haze in the air."""
from ..dataset import Dataset, File, Folder, Earthdata, mid_months
from .urls import WORLDCLIM, USGS_MOSAICS, USGS_CATALOG, LUNAR_MAPS

MARS_DUST = "https://www-mars.lmd.jussieu.fr/mars/dust_climatology/index.html"


NAME = "Light and dust"
DATASETS = [
    Dataset(id="worldclim_srad", body="earth", name="WorldClim 2.1 solar radiation (10 arc-min)", source="WorldClim", page="https://www.worldclim.org/data/worldclim21.html", about="Monthly sunlight reaching the ground", mb=16, files=File(WORLDCLIM + "wc2.1_10m_srad.zip", unzip=True), folder="worldclim"),
    Dataset(id="modis_albedo", body="earth", name="MODIS albedo (15th of every month of 2022)", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-mcd43c3-061", about="How much light the ground reflects", mb=2358, files=Earthdata("MCD43C3.A2022*.hdf", [dict(short_name="MCD43C3", version="061", granule_name=f"MCD43C3.A{day:%Y%j}*") for day in mid_months(2022)], count=12)),
    Dataset(id="modis_albedo_all", body="earth", name="MODIS albedo (every day of 2022)", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-mcd43c3-061", about="How much light the ground reflects, day by day", mb=71639, files=Earthdata("MCD43C3.A2022*.hdf", [dict(short_name="MCD43C3", version="061", granule_name="MCD43C3.A2022*")], count=365), folder="modis_albedo"),
    Dataset(id="moon_reflectance", body="moon", name="LROC WAC normalized reflectance, 604 nm (70 S to 70 N)", source="NASA PDS", page=LUNAR_MAPS, about="How much light the surface reflects", mb=1652, files=File(LUNAR_MAPS + "wac_hapke_604nm_70N70S_64ppd.fits")),
    Dataset(id="mars_albedo", body="mars", name="TES albedo (7.4 km)", source="NASA / ASU / USGS", page=USGS_CATALOG + "mars_mgs_tes_global_bolometric_albedo_map_7410m", about="How much light the surface reflects", mb=16.6, files=File(USGS_MOSAICS + "Mars_MGS_TES_Albedo_mosaic_global_7410m.tif")),
    Dataset(id="modis_aerosol", body="earth", name="MODIS aerosol optical depth (monthly, 2022)", source="NASA LAADS DAAC", page="https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/MOD08_M3", about="Dust and haze in the air", mb=4324, files=Earthdata("MOD08_M3.A2022*.hdf", [dict(short_name="MOD08_M3", version="6.1", granule_name="MOD08_M3.A2022*")], count=12)),
    Dataset(id="modis_aerosol_all", body="earth", name="MODIS aerosol optical depth (monthly, 2000 to now)", source="NASA LAADS DAAC", page="https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/MOD08_M3", about="Dust and haze in the air, the whole record", mb=116041, files=Earthdata("MOD08_M3.A*.hdf", [dict(short_name="MOD08_M3", version="6.1")], count=321), folder="modis_aerosol"),
    Dataset(id="mars_dust", body="mars", name="Dust optical depth, Mars Year 33", source="LMD (Montabone et al.)", page=MARS_DUST, about="Dust in the air, which sets how much sunlight reaches the ground; also the dust input of the Mars Climate Database", mb=58, files=Folder(MARS_DUST, r"dustscenario_MY33_v[\d-]+\.nc", count=1)),
    Dataset(id="mars_dust_all", body="mars", name="Dust optical depth, Mars Years 24 to 36 (scenarios and gridded maps)", source="LMD (Montabone et al.)", page=MARS_DUST, about="Dust in the air, every year", mb=2133, files=Folder(MARS_DUST, r"(dustscenario|griddedcdod)_MY\d+_v[\d-]+\.nc", count=29), folder="mars_dust"),
]
