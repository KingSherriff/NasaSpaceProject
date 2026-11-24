"""Composition: the elements and minerals of the surface."""
from ..dataset import Dataset, File, Files, Folder, Earthdata
from .urls import PDS, USGS_MOSAICS

MOON_MINERALS = ["FeOWeightPercent", "PlagioclasePercent", "OlivinePercent", "ClinopyroxenePercent", "OrthopyroxenePercent", "PlagioclaseGrainSizeMicrons", "OpticalMaturityIndex", "AbundanceSMFe", "WeightedCriteriaValue"]       # Lemelin et al. maps from the Kaguya Multiband Imager, 50 S to 50 N
OMEGA = PDS + "mex/mex-m-omega-5-ddr-global-maps-v1/mexomg_2000/data/"
OMEGA_MAPS = ["pyroxene/pyroxene_bd2000_equ_map", "olivine/olivine_osp1_equ_map", "olivine/olivine_osp2_equ_map", "olivine/olivine_osp3_equ_map", "ferric/ferric_bd530_equ_map", "ferric/ferric_nnphs_equ_map", "albedo/albedo_r1080_equ_map"]


def asu_map(layer, width, height):
    """A global map picture from ASU's Mars map server. These layers are only published as pictures, not as data values."""
    return f"http://ms-mars.mars.asu.edu/{layer}?SERVICE=WMS&REQUEST=GetMap&FORMAT=image/png&WIDTH={width}&HEIGHT={height}&SRS=JMARS:4&BBOX=-180,-90,180,90&STYLES=&VERSION=1.1.1&LAYERS={layer}"


MARS_MAP_PICTURES = {
    "tes_hematite.png": asu_map("TES_Hematite", 1440, 720),
    "tes_feldspar.png": asu_map("TES_Feldspar", 1440, 720),
    "tes_plagioclase.png": asu_map("TES_Plagioclase", 1440, 720),
    "tes_clinopyroxene.png": asu_map("TES_Clinopyroxene", 1440, 720),
    "tes_orthopyroxene.png": asu_map("TES_Orthopyroxene", 1440, 720),
    "tes_olivine.png": asu_map("TES_Olivine", 1440, 720),
    "tes_glass_clay.png": asu_map("TES_Glass_Clay", 1440, 720),
    "tes_dust.png": asu_map("TES_Dust", 1440, 720),
    "tes_quartz.png": asu_map("TES_Quartz", 1440, 720),
    "tes_amphibole.png": asu_map("TES_Amphibole", 1440, 720),
    "irtm_rock_abundance.png": asu_map("VI_blocks", 360, 180),
    "tes_dust_cover_index.png": "https://www.mars.asu.edu/data/tes_ruffdust/large/tes_ruffdust.png",
    "mola_roughness.png": "https://www.mars.asu.edu/data/mola_roughness/mola_roughness.png",
}


NAME = "Composition"
DATASETS = [
    Dataset(id="moon_composition", body="moon", name="Lunar Prospector element abundances (2, 5 and 20 degree bins)", source="NASA PDS", page="https://pds-geosciences.wustl.edu/missions/lunarp/grs_elem_abundance.html", about="Major oxides, potassium, thorium and uranium", mb=12, files=Folder("https://pds-geosciences.wustl.edu/lunar/lp-l-grs-5-elem-abundance-v1/lp_9001/data/", r"lpgrs_.+\.(tab|lbl|xml|fmt)", count=10)),
    Dataset(id="mars_composition", body="mars", name="Mars Odyssey element maps (5 degree bins)", source="NASA PDS", page="https://pds-geosciences.wustl.edu/missions/odyssey/grs_elements.html", about="Water, silicon, iron, chlorine, potassium and thorium at low and mid latitudes", mb=1.3, files=Folder("https://pds-geosciences.wustl.edu/ody/ody-m-grs-5-elements-v1/odgm_xxxx/data/smoothed/", r"\w+_sr_5x5\.\w+", count=21)),
    Dataset(id="moon_minerals", body="moon", name="Kaguya mineral maps of the Moon (4 pixels per degree)", source="USGS / JAXA (Lemelin et al.)", page="https://astrogeology.usgs.gov/search/map/kaguya_lunar_multiband_imager_59mpp", about="Iron oxide, plagioclase, olivine and the two pyroxenes in weight percent, grain size, optical maturity and nanophase iron", mb=18, files=Files({f"Lunar_Kaguya_MIMap_MineralDeconv_{name}_50N50S.tif": USGS_MOSAICS + f"Lunar_MI_mineral_maps/4ppd/Lunar_Kaguya_MIMap_MineralDeconv_{name}_50N50S.tif" for name in MOON_MINERALS})),
    Dataset(id="moon_minerals_59m", body="moon", name="Kaguya mineral maps of the Moon (59 m, nine maps of 38 GB)", source="USGS / JAXA (Lemelin et al.)", page="https://astrogeology.usgs.gov/search/map/kaguya_lunar_multiband_imager_59mpp", about="The same maps at full resolution", mb=339750, files=Files({f"Lunar_Kaguya_MIMap_MineralDeconv_{name}_50N50S.tif": USGS_MOSAICS + f"Lunar_MI_mineral_maps/Lunar_Kaguya_MIMap_MineralDeconv_{name}_50N50S.tif" for name in MOON_MINERALS})),
    Dataset(id="mars_minerals", body="mars", name="OMEGA mineral maps of Mars (40 pixels per degree, seven maps)", source="ESA / IAS (Ody et al. 2012), PDS copy", page="https://www.cosmos.esa.int/web/psa/mars-maps", about="Spectral measures of pyroxene, olivine (three kinds), ferric oxides and nanophase ferric oxides, and near-infrared albedo, from Mars Express", mb=1452, files=Files({path.rsplit("/", 1)[1] + ending: OMEGA + path + ending for path in OMEGA_MAPS for ending in (".img", ".lbl")})),
    Dataset(id="mars_hydrated_sites", body="mars", name="Sites of hydrated minerals on Mars (OMEGA and CRISM)", source="ESA / IAS (Carter et al. 2013), PDS copy", page="https://www.cosmos.esa.int/web/psa/mars-maps", about="Places where minerals that form only with water were detected", mb=0.1, files=Files({name: OMEGA + "hydrous/" + name for name in ["hydrous_sites_geo_map.csv", "hydrous_sites_geo_map.lbl"]})),
    Dataset(id="earth_silica", body="earth", name="ECOSTRESS silica content of the surface (0.01 degree)", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-eco-l3g-wps-001", about="Weight percent silica of bare rock and soil, from thermal infrared: the Earth counterpart of the silicate maps of the Moon", mb=2472, files=Earthdata("ECO_L3G_WPS.tif", [dict(short_name="ECO_L3G_WPS", version="001")])),
    Dataset(id="earth_minerals", body="earth", name="EMIT mineral abundance of dry, bare land (0.5 degree)", source="NASA LP DAAC", page="https://www.earthdata.nasa.gov/data/catalog/lpcloud-emitl3asa-002", about="Share of ten dust-forming minerals in the surface (iron oxides, clays, carbonates, gypsum), from the imaging spectrometer on the space station", mb=22, files=Earthdata("EMIT_L3_ASA_002.nc", [dict(short_name="EMITL3ASA", version="002")])),
    Dataset(id="mars_map_pictures", body="mars", name="TES minerals, rock abundance, dust cover and roughness (map pictures, not values)", source="ASU", page="https://www.mars.asu.edu/data/", about="Coloured global maps; ASU publishes these layers only as pictures", mb=47, files=Files(MARS_MAP_PICTURES)),
]
