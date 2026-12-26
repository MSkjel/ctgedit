"""The layout of the tool row (ui/tool_band.fit): what gives way, in which order."""

from ctgedit.ui.tool_band import FOLDED, GONE, OPEN, Column, Group, fit

#: a group that always stays, tools that fold last, one with names to lose that folds first
GROUPS = [
    Group((Column(40, 40),)),
    Group((Column(60, 60), Column(90, 30, unname=2)), folded=60, fold=1, leave=1),
    Group((Column(100, 30, unname=4), Column(100, 30, unname=5)), folded=50, fold=3, leave=2),
]


def test_with_room_every_name_shows():
    bare, states = fit(GROUPS, 410, more=30, gap=10)
    assert bare > 5 and states == [OPEN] * 3


def test_names_and_groups_give_way_on_one_scale():
    got = [fit(GROUPS, room, more=30, gap=10) for room in (409, 339, 269, 259, 199)]
    assert got[0] == (5, [OPEN] * 3)
    assert got[1] == (4, [OPEN] * 3)
    assert got[2] == (3, [OPEN, OPEN, FOLDED])
    assert got[3] == (2, [OPEN] * 3)  # (without the names the last group has room again)
    assert got[4] == (1, [OPEN, FOLDED, OPEN])


def test_the_highest_leave_goes_into_the_menu_first():
    assert fit(GROUPS, 160, more=30, gap=10)[1] == [OPEN, FOLDED, GONE]
    assert fit(GROUPS, 100, more=30, gap=10)[1] == [OPEN, GONE, GONE]


def test_what_shows_never_takes_more_than_the_room():
    for room in range(90, 450):
        bare, states = fit(GROUPS, room, more=30, gap=10)
        wide = [
            g.folded if st == FOLDED else sum(c.bare if c.unname >= bare else c.named for c in g.columns)
            for g, st in zip(GROUPS, states)
            if st != GONE
        ]
        assert sum(wide) + 10 * (len(wide) - 1) + (30 if GONE in states else 0) <= room, room
