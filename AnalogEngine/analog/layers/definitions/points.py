"""Points of interest: places of things, as distance from each cell to the nearest one and how many are in it."""
from ..layer import Layer, Function, Source
from ..readers import holocene_volcanoes, wikidata_points, robbins_moon_craters, robbins_mars_craters, lroc_pits, mars_cave_candidates


BASALTIC_TYPES = r"shield|volcanic field|fissure|lava cone|lava field|pyroclastic cone"      # volcano types that are mostly effusive basalt: the GVP list has no rock type, so the volcano type stands in for it

VOLCANOES = Function(id="volcanoes", name="Volcanoes", unit="km, count", values="points", sources=[Source(dataset="volcanoes", read=holocene_volcanoes())])
BASALTIC_VOLCANOES = Function(id="basaltic_volcanoes", name="Basaltic volcanoes (by volcano type)", unit="km, count", values="points", sources=[Source(dataset="volcanoes", read=holocene_volcanoes(types=BASALTIC_TYPES))])
CRATERS = Function(id="craters", name="Impact craters", unit="km, count", values="points", sources=[Source(dataset="earth_craters", read=wikidata_points), Source(dataset="moon_craters", read=robbins_moon_craters), Source(dataset="mars_craters", read=robbins_mars_craters)])
PITS = Function(id="pits", name="Pits", unit="km, count", values="points", sources=[Source(dataset="moon_pits", read=lroc_pits)])
CAVES = Function(id="caves", name="Cave candidates", unit="km, count", values="points", sources=[Source(dataset="mars_caves", read=mars_cave_candidates)])

POINTS = Layer(id="points", name="Points of interest", about="Volcanoes, craters, pits and caves", functions=[VOLCANOES, BASALTIC_VOLCANOES, CRATERS, PITS, CAVES])
