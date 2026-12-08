"""Continuous bearing cores and terraces, in the generator's Y-up coordinates.

The visible mouldings remain separate decorative courses. Each one sits around
a continuous masonry core. Positive overlap avoids gaps after mesh quantization.
This describes geometry only, not a structural engineering certification.
"""
LEVELS = [(2.94, 1.93, .285, .77), (3.87, 1.23, .195, .60), (4.57, .73, .119, .40)]

def support_boxes():
    """Yield (name, x, y, z, width, height, depth, material)."""
    # Continuous ring-beam cores behind the six decorative cornice courses.
    for name, bottom, width in [('main', 2.57, 2.20)] + [
        (f'roof-{i+1}', y+height, width*.73)
        for i, (y, width, radius, height) in enumerate(LEVELS)
    ]:
        low=bottom-.03; high=bottom+.285
        yield (f'{name}-cornice-core', 0, (low+high)/2, 0,
               width-.10, high-low, width-.10, 0)

    # Broad bearing terraces carry BOTH the centre and the four corner shrines.
    # Their undersides intersect the lower cornice; tops overlap the next tier.
    for i, (low, high, width) in enumerate([
        (2.840, 2.965, 2.320),
        (3.840, 3.905, 1.540),
        (4.540, 4.605, .940),
    ]):
        yield (f'tier-{i+1}-bearing-terrace', 0, (low+high)/2, 0,
               width, high-low, width, 1)

    # The four stepped plinth courses under each dome also need a solid core.
    for i, (y, width, radius, height) in enumerate(LEVELS):
        low=y-.010; high=y+.225
        for sx in (-1,1):
            for sz in (-1,1):
                yield (f'tier-{i+1}-corner-{sx}-{sz}-plinth-core',
                       sx*width*.42, (low+high)/2, sz*width*.42,
                       radius*1.90, high-low, radius*1.90, 0)

    # A central neck joins the otherwise separated crown moulding courses.
    yield ('crown-neck', 0, 5.335, 0, .30, .33, .30, 0)

def add_supports(geometry):
    for name, x, y, z, width, height, depth, material in support_boxes():
        geometry.box(x,y,z,width,height,depth,material)

def validate_support_layout():
    terraces=[b for b in support_boxes() if 'bearing-terrace' in b[0]]
    lower_tops=[2.57+.285, 2.94+.77+.285, 3.87+.60+.285]
    for terrace, level, lower_top in zip(terraces,LEVELS,lower_tops):
        name,x,y,z,width,height,depth,material=terrace
        tier_y,tier_width,radius,_=level
        assert y-height/2 < lower_top, name+' misses lower roof'
        assert y+height/2 > tier_y, name+' misses upper core'
        assert y+height/2 > tier_y-.005, name+' misses corner bases'
        assert width/2 >= tier_width*.42+radius*1.20, name+' leaves corner feet unsupported'
    return True
