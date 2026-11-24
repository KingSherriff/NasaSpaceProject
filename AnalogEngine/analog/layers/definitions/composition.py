"""Composition: which elements and minerals the top of the ground is made of. Elements come from gamma rays counted in orbit (the top few tens of cm, in bins of 5 degrees), which Earth's air does not allow; Earth has minerals seen in reflected light instead, over dry bare land only. So elements compare the Moon with Mars, and minerals describe Earth."""
from ..layer import Layer, Function, Source
from ..readers import prospector_elements, odyssey_element, netcdf_grid, raster, pds3_map


# Lunar Prospector gives oxides as weight fractions; the factor turns each into weight percent of the element (its share of the oxide's mass, times 100), the unit Mars Odyssey uses. Potassium is given in ppm on the Moon and in percent on Mars.
IRON = Function(id="iron", name="Iron", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_FEO", 77.73)), Source(dataset="moon_minerals", read=raster("*FeOWeightPercent*.tif", scale=0.7773)), Source(dataset="moon_minerals_59m", read=raster("*FeOWeightPercent*.tif", scale=0.7773)), Source(dataset="mars_composition", read=odyssey_element("fe"))])       # the Kaguya map is FeO from reflected light, finer but 50 S to 50 N only
SILICON = Function(id="silicon", name="Silicon", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_SIO2", 46.74)), Source(dataset="mars_composition", read=odyssey_element("si")), Source(dataset="earth_silica", read=raster(scale=0.4674))])       # Earth: ECOSTRESS silica (SiO2) of bare rock and soil from thermal infrared, as silicon like the Moon map (Si = 0.4674 SiO2)
POTASSIUM = Function(id="potassium", name="Potassium", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_K", 1e-4)), Source(dataset="mars_composition", read=odyssey_element("k"))])
THORIUM = Function(id="thorium", name="Thorium", unit="ppm", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_TH")), Source(dataset="mars_composition", read=odyssey_element("th"))])
TITANIUM = Function(id="titanium", name="Titanium", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("TIO2", 59.94))])
MAGNESIUM = Function(id="magnesium", name="Magnesium", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_MGO", 60.30))])
ALUMINIUM = Function(id="aluminium", name="Aluminium", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_AL2O3", 52.93))])
CALCIUM = Function(id="calcium", name="Calcium", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_CAO", 71.47))])
CHLORINE = Function(id="chlorine", name="Chlorine", unit="wt%", values="field", sources=[Source(dataset="mars_composition", read=odyssey_element("cl"))])

# Minerals of the Moon from reflected light (Kaguya, 50 S to 50 N; the maps store fractions). Mars has spectral measures of the same minerals from OMEGA, which rise with the amount but are not amounts: functions of their own.
MOON = {"olivine": "Olivine", "clinopyroxene": "Clinopyroxene", "orthopyroxene": "Orthopyroxene", "plagioclase": "Plagioclase"}
MOON_MINERALS = [Function(id=id, name=name, unit="wt%", values="field", sources=[Source(dataset="moon_minerals", read=raster(f"*{name}Percent*.tif", scale=100)), Source(dataset="moon_minerals_59m", read=raster(f"*{name}Percent*.tif", scale=100))]) for id, name in MOON.items()]
MATURITY = Function(id="maturity", name="Optical maturity (how long the surface has been exposed)", unit="", values="field", sources=[Source(dataset="moon_minerals", read=raster("*OpticalMaturityIndex*.tif")), Source(dataset="moon_minerals_59m", read=raster("*OpticalMaturityIndex*.tif"))])
NANOPHASE_IRON = Function(id="nanophase_iron", name="Nanophase iron from space weathering", unit="", values="field", sources=[Source(dataset="moon_minerals", read=raster("*AbundanceSMFe*.tif")), Source(dataset="moon_minerals_59m", read=raster("*AbundanceSMFe*.tif"))])       # as the map stores it (about 1 to 7): the file does not say its unit
MARS = {"spectral_pyroxene": ("Pyroxene (2 micron band depth)", "pyroxene_bd2000*.lbl"), "spectral_olivine": ("Olivine (spectral parameter 1)", "olivine_osp1*.lbl"), "spectral_ferric": ("Ferric oxides (0.53 micron band depth)", "ferric_bd530*.lbl"), "spectral_nanophase_ferric": ("Nanophase ferric oxides (spectral parameter)", "ferric_nnphs*.lbl")}
MARS_MINERALS = [Function(id=id, name=name, unit="", values="field", sources=[Source(dataset="mars_minerals", read=pds3_map(file))]) for id, (name, file) in MARS.items()]

# EMIT gives each mineral as a share of the surface from 0 to 1, per half degree, with the map's coordinates on whole and half degrees.
MINERALS = {"hematite": "Hematite", "goethite": "Goethite", "gypsum": "Gypsum", "calcite": "Calcite", "dolomite": "Dolomite", "kaolinite": "Kaolinite", "illite": "Illite+Muscovite", "montmorillonite": "Montmorillonite", "chlorite": "Chlorite", "vermiculite": "Vermiculite", "quartz_feldspar": "Quartz+Feldspar"}
EARTH_MINERALS = [Function(id=id, name=f"{name.replace('+', ' and ')} (share of the surface)", unit="%", values="field", sources=[Source(dataset="earth_minerals", read=netcdf_grid(name, scale=100))]) for id, name in MINERALS.items()]

COMPOSITION = Layer(id="composition", name="Composition", about="Elements and minerals: the Moon and Mars from gamma rays and reflected light, Earth's dry land from EMIT and ECOSTRESS", functions=[IRON, SILICON, POTASSIUM, THORIUM, TITANIUM, MAGNESIUM, ALUMINIUM, CALCIUM, CHLORINE, *MOON_MINERALS, MATURITY, NANOPHASE_IRON, *MARS_MINERALS, *EARTH_MINERALS])
