"""Geology: what rock the ground is. Known sources, no readers yet: which units of each map count as basalt or as evaporite is a choice to make with the map's legend in hand, per map, here."""
from ..layer import Layer, Function, Source


BASALT = Function(id="basalt", name="Basaltic rock", unit="%", values="field", sources=[Source(dataset="glim"), Source(dataset="moon_geology"), Source(dataset="mars_geology")])
EVAPORITE = Function(id="evaporite", name="Evaporites (salt deposits)", unit="%", values="field", sources=[Source(dataset="glim")])

GEOLOGY = Layer(id="geology", name="Geology", about="Share of the ground that is basalt or salt deposits", functions=[BASALT, EVAPORITE])
