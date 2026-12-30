"""Six registered vehicle envelopes shared by the two reduced maps.

Commonwealth XY, measured mean tire height at each scale and nominal native
length and width. Public checks require no game window or private captures.
"""
LOCATIONS = (
    ("street", -979.3537, 1819.57697, 9.62882, 9.85156, 539, 196),
    ("alley", -6175.41804, 15769.01516, 12.63595, 12.84184, 551, 245),
    ("rural", 16145.87074, -45191.78929, 13.68651, 13.17095, 539, 196),
    ("exchange", 11773.18449, -4189.87283, 10.50251, 10.38735, 575, 190),
    ("fork", 8867.73212, 18054.73799, 11.75596, 11.76932, 539, 196),
    ("south", 12066.21318, -39793.30931, 13.50183, 13.55573, 553, 263),
)

# These are projected widths of nearby surveyed road panels. At several
# anchors the vehicle is parked beside a panel or beyond its end.
ROAD_WIDTH = {
    "street":741.773, "alley":491.941, "rural":742.,
    "exchange":742., "fork":1532.438, "south":742.,
}
VIEWS = {
    "same": ((82.,-235.,1420.),(0.,0.,20.)),
    "angle": ((360.,-1210.,924.),(0.,0.,58.)),
}


def sightline(key,x,y,z,scale):
    return tuple((x+u*scale,y+v*scale,z+w*scale) for u,v,w in VIEWS[key])
