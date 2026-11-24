"""Geology: what kind of ground the geologic maps say it is, as the share of each cell. The kinds are the map makers' own: each source picks the units whose names say so (the pattern in its reader), so what counts as volcanic or as highland is written here, per map, and can be changed here."""
from ..layer import Layer, Function, Source
from ..readers import polygons


def moon(pattern):
    """Units of the Unified Geologic Map of the Moon (GeoUnits.shp, 49 units) whose name matches, such as "Upper Mare Unit" or "Crater Unit"."""
    return polygons("GeoUnits.shp", where=("FIRST_Un_2", pattern))


def mars(pattern):
    """Units of the Geologic Map of Mars (SIM3292_Global_Geology.shp, 44 units) whose description matches, such as "Late Hesperian volcanic unit"."""
    return polygons("SIM3292_Global_Geology.shp", where=("UnitDesc", pattern))


VOLCANIC = Function(id="volcanic", name="Volcanic ground", unit="%", values="field", sources=[Source(dataset="moon_geology", read=moon("mare")), Source(dataset="moon_mare", read=polygons("LROC_GLOBAL_MARE_180.SHP")), Source(dataset="mars_geology", read=mars("volcanic")), Source(dataset="glim")])        # the Moon: mare and mare dome units (16% of it; the dark mantling unit is left out), or the finer LROC mare outlines (65 N to 65 S, no value beyond); Mars: volcanic units, edifices and fields (22%)
IMPACT = Function(id="impact", name="Impact crater and basin materials", unit="%", values="field", sources=[Source(dataset="moon_geology", read=moon("crater|basin|formation")), Source(dataset="mars_geology", read=mars("impact"))])        # the Moon: crater and basin units and the named basin formations (Orientale, Imbrium, Nectaris); Mars: the one impact unit, large fresh craters only
HIGHLAND = Function(id="highland", name="Highland (old, high-standing crust)", unit="%", values="field", sources=[Source(dataset="moon_geology", read=moon("terra")), Source(dataset="mars_geology", read=mars("highland"))])        # the Moon: terra units; Mars: highland units (44%)
PLAINS = Function(id="plains", name="Plains and lowlands", unit="%", values="field", sources=[Source(dataset="moon_geology", read=moon("plains")), Source(dataset="mars_geology", read=mars("lowland|basin"))])
EVAPORITE = Function(id="evaporite", name="Evaporites (salt deposits)", unit="%", values="field", sources=[Source(dataset="glim")])       # no reader for the Earth map yet: its address has been failing, so its legend has not been seen

GEOLOGY = Layer(id="geology", name="Geology", about="Share of the ground mapped as volcanic, impact material, highland or plains", functions=[VOLCANIC, IMPACT, HIGHLAND, PLAINS, EVAPORITE])
