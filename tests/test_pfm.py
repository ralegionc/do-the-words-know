from dwk.pfm import nearest, points

MORNING = """IAZ060-102200-
Des Moines-Polk IA
41.54N  93.65W Elev. 924 ft
429 AM CST Wed Jan 10 2024

Date             Wed 01/10/24            Thu 01/11/24            Fri 01/12/24
Max/Min                      26          13          21          11          16
Temp             15 15 24 26 26 25 21 19 16 16 20 20 19 17 17 15 15 14 15 16 16

Min/Max             1     7     -11    -1     -13     0      -9     7

$$
"""

AFTERNOON = """IAZ039-110400-
WATERLOO/CEDAR FALLS-BLACK HAWK IA
42.55N  92.40W ELEV. 865 FT
329 PM CST WED JAN 10 2024

MIN/MAX                12          20          10          18
TEMP             22 21 18 15 16 20 20 18 16 16 16 16 16 18 20 20

$$
"""


def test_morning_and_afternoon_rows():
    p = points(MORNING + AFTERNOON)
    assert len(p) == 2
    dsm, alo = p
    assert (dsm["next_min"], dsm["next_max"]) == (13, 21)  # morning: today's max, tonight's min, tomorrow's max
    assert (alo["next_min"], alo["next_max"]) == (12, 20)  # afternoon: tonight's min, tomorrow's max
    assert dsm["lon"] < 0


def test_nearest_respects_distance():
    p = points(MORNING + AFTERNOON)
    assert nearest(p, 41.53, -93.66)["next_max"] == 21
    assert nearest(p, 45.0, -100.0) is None
