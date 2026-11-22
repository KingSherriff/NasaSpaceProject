"""Access and people: how hard a place is to reach, how many people are around, and whether work there needs a permit. Earth only. These say whether a campaign can go somewhere, not whether the place is like another body."""
from ..layer import Layer, Function, Source
from ..readers import raster, black_marble, vector_points, polygons


CITY_TIME = Function(id="city_time", name="Travel time to a city of 50,000 people or more", unit="min", values="field", sources=[Source(dataset="travel_time", read=raster("travel_time_to_cities_11.tif", nodata=65535)), Source(dataset="travel_time_all", read=raster("travel_time_to_cities_11.tif", nodata=65535))])       # over land, in 2015; the other eleven city sizes are in travel_time_all
TOWN_TIME = Function(id="town_time", name="Travel time to a town of 5,000 people or more", unit="min", values="field", sources=[Source(dataset="travel_time_all", read=raster("travel_time_to_cities_12.tif", nodata=65535))])
PORT_TIME = Function(id="port_time", name="Travel time to a port of any size", unit="min", values="field", sources=[Source(dataset="travel_time_all", read=raster("travel_time_to_ports_5.tif", nodata=65535))])
POPULATION = Function(id="population", name="Population density", unit="people/km2", values="field", sources=[Source(dataset="population", read=raster("*2pt5_min.tif")), Source(dataset="population_1km", read=raster("*30_sec.tif"))])
NIGHT_LIGHTS = Function(id="night_lights", name="Light at night", unit="nW/cm2/sr", values="field", sources=[Source(dataset="night_lights", read=black_marble())])        # the near-nadir composite without snow-covered nights; black_marble(layer=...) picks another
ROADS = Function(id="roads", name="Major roads", unit="km, count", values="points", sources=[Source(dataset="roads", read=vector_points("ne_10m_roads.shp", every=0.1))])       # distance to the nearest road; the count is of points along the roads and means little
AIRPORTS = Function(id="airports", name="Airports", unit="km, count", values="points", sources=[Source(dataset="airports", read=vector_points("ne_10m_airports.shp"))])
PROTECTED = Function(id="protected", name="Protected area", unit="%", values="field", sources=[Source(dataset="protected_areas", read=polygons("*.gdb", layer="poly", whole=True))])       # the database covers the world, so ground outside every outline is not protected

ACCESS = Layer(id="access", name="Access and people", about="Travel time to cities and ports, roads and airports, population, night lights and protected areas", functions=[CITY_TIME, TOWN_TIME, PORT_TIME, POPULATION, NIGHT_LIGHTS, ROADS, AIRPORTS, PROTECTED])
