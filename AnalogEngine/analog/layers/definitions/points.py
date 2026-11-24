"""Points of interest: places of things, as distance from each cell to the nearest one and how many are in it."""
from ..layer import Layer, Function, Source
from ..readers import holocene_volcanoes, wikidata_points, robbins_moon_craters, robbins_mars_craters, lroc_pits, mars_cave_candidates, vector_points, table_points


BASALTIC_TYPES = r"shield|volcanic field|fissure|lava cone|lava field|pyroclastic cone"      # volcano types that are mostly effusive basalt: the GVP list has no rock type, so the volcano type stands in for it

VOLCANOES = Function(id="volcanoes", name="Volcanoes", unit="km, count", values="points", sources=[Source(dataset="volcanoes", read=holocene_volcanoes())])
BASALTIC_VOLCANOES = Function(id="basaltic_volcanoes", name="Basaltic volcanoes (by volcano type)", unit="km, count", values="points", sources=[Source(dataset="volcanoes", read=holocene_volcanoes(types=BASALTIC_TYPES))])
CRATERS = Function(id="craters", name="Impact craters", unit="km, count", values="points", sources=[Source(dataset="earth_craters", read=wikidata_points), Source(dataset="moon_craters", read=robbins_moon_craters), Source(dataset="mars_craters", read=robbins_mars_craters)])
PITS = Function(id="pits", name="Pits", unit="km, count", values="points", sources=[Source(dataset="moon_pits", read=lroc_pits)])
CAVES = Function(id="caves", name="Cave candidates", unit="km, count", values="points", sources=[Source(dataset="mars_caves", read=mars_cave_candidates)])

# Named features of the Moon and Mars, by the kind the IAU gazetteer gives each (its "type", such as "Vallis, valles"). Only what has been named is there, so absence means little; the patterns say which kinds each function takes.
named = lambda dataset, kinds: Source(dataset=dataset, read=vector_points("*nomenclature_center_pts.shp", where=("type", kinds)))
VALLEYS = Function(id="valleys", name="Named valleys", unit="km, count", values="points", sources=[named("moon_names", "^Vallis"), named("mars_names", "^Vallis")])
# Faults and folds. Mapped lines are read as points every 0.1 degree along them, so the count is of those points (more line, more points), not of features. The Earth faults go to whichever kind of lunar and martian feature they are the counterpart of, by their kind of slip.
faults = lambda kinds: Source(dataset="earth_faults", read=vector_points("*.geojson", every=0.1, where=("slip_type", kinds)))
RIDGES = Function(id="ridges", name="Wrinkle ridges", unit="km, count", values="points", sources=[Source(dataset="moon_wrinkle_ridges", read=vector_points("WRINKLE_RIDGES_180.SHP", every=0.1)), named("moon_names", "^Dorsum"), named("mars_names", "^Dorsum")])       # folds over faults where the ground was squeezed, mostly in mare and volcanic plains; the IAU names them dorsa
SCARPS = Function(id="scarps", name="Thrust fault scarps", unit="km, count", values="points", sources=[Source(dataset="moon_lobate_scarps", read=vector_points("LOBATE_SCARPS_180.SHP", every=0.1)), named("moon_names", "^Rupes"), named("mars_names", "^Rupes"), faults("Reverse|Thrust")])       # lobate scarps (rupes) on the Moon and Mars; on Earth reverse and thrust faults, subduction faults included
TROUGHS = Function(id="troughs", name="Rilles, troughs and graben", unit="km, count", values="points", sources=[named("moon_names", "^Rima"), named("mars_names", "^Fossa"), faults("^Normal")])       # where the ground was pulled apart; lunar rimae also include sinuous lava channels. On Earth normal faults
MOUNTAINS = Function(id="mountains", name="Named mountains and volcanic constructs", unit="km, count", values="points", sources=[named("moon_names", "^Mons"), named("mars_names", "^Mons|^Tholus|^Patera")])
CRATER_CHAINS = Function(id="crater_chains", name="Named crater chains", unit="km, count", values="points", sources=[named("moon_names", "^Catena"), named("mars_names", "^Catena")])
HYDRATED = Function(id="hydrated_minerals", name="Hydrated mineral detections", unit="km, count", values="points", sources=[Source(dataset="mars_hydrated_sites", read=table_points())])       # where OMEGA and CRISM saw minerals that form only with water; looked for where those instruments took detailed images

POINTS = Layer(id="points", name="Points of interest", about="Volcanoes, craters, pits, caves, faults and named features", functions=[VOLCANOES, BASALTIC_VOLCANOES, CRATERS, PITS, CAVES, VALLEYS, RIDGES, SCARPS, TROUGHS, MOUNTAINS, CRATER_CHAINS, HYDRATED])
