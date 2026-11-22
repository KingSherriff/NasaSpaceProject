"""Composition: which elements and minerals the top of the ground is made of. Elements come from gamma rays counted in orbit (the top few tens of cm, in bins of 5 degrees), which Earth's air does not allow; Earth has minerals seen in reflected light instead, over dry bare land only. So elements compare the Moon with Mars, and minerals describe Earth."""
from ..layer import Layer, Function, Source
from ..readers import prospector_elements, odyssey_element, netcdf_grid


# Lunar Prospector gives oxides as weight fractions; the factor turns each into weight percent of the element (its share of the oxide's mass, times 100), the unit Mars Odyssey uses. Potassium is given in ppm on the Moon and in percent on Mars.
IRON = Function(id="iron", name="Iron", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_FEO", 77.73)), Source(dataset="mars_composition", read=odyssey_element("fe"))])
SILICON = Function(id="silicon", name="Silicon", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_SIO2", 46.74)), Source(dataset="mars_composition", read=odyssey_element("si"))])
POTASSIUM = Function(id="potassium", name="Potassium", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_K", 1e-4)), Source(dataset="mars_composition", read=odyssey_element("k"))])
THORIUM = Function(id="thorium", name="Thorium", unit="ppm", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_TH")), Source(dataset="mars_composition", read=odyssey_element("th"))])
TITANIUM = Function(id="titanium", name="Titanium", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("TIO2", 59.94))])
MAGNESIUM = Function(id="magnesium", name="Magnesium", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_MGO", 60.30))])
ALUMINIUM = Function(id="aluminium", name="Aluminium", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_AL2O3", 52.93))])
CALCIUM = Function(id="calcium", name="Calcium", unit="wt%", values="field", sources=[Source(dataset="moon_composition", read=prospector_elements("W_CAO", 71.47))])
CHLORINE = Function(id="chlorine", name="Chlorine", unit="wt%", values="field", sources=[Source(dataset="mars_composition", read=odyssey_element("cl"))])

# EMIT gives each mineral as a share of the surface from 0 to 1, per half degree, with the map's coordinates on whole and half degrees.
MINERALS = {"hematite": "Hematite", "goethite": "Goethite", "gypsum": "Gypsum", "calcite": "Calcite", "dolomite": "Dolomite", "kaolinite": "Kaolinite", "illite": "Illite+Muscovite", "montmorillonite": "Montmorillonite", "chlorite": "Chlorite", "vermiculite": "Vermiculite", "quartz_feldspar": "Quartz+Feldspar"}
EARTH_MINERALS = [Function(id=id, name=f"{name.replace('+', ' and ')} (share of the surface)", unit="%", values="field", sources=[Source(dataset="earth_minerals", read=netcdf_grid(name, scale=100))]) for id, name in MINERALS.items()]

COMPOSITION = Layer(id="composition", name="Composition", about="Elements of the Moon and Mars, and minerals of Earth's dry land", functions=[IRON, SILICON, POTASSIUM, THORIUM, TITANIUM, MAGNESIUM, ALUMINIUM, CALCIUM, CHLORINE, *EARTH_MINERALS])
