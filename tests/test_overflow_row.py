"""The layout of a row that always fits (ui/overflow_row.fit): what gives way, in which order."""

import pytest

from ctgedit.ui.overflow_row import ICON, MENU, NAMED, Slot, fit, row_width, starts

#: two groups: three tools (the third leaves first), then two with no name to lose
ROW = [
    Slot(80, 30, leave=0, unname=1, group=0),
    Slot(90, 30, leave=2, unname=2, group=0),
    Slot(70, 30, leave=3, unname=2, group=0),
    Slot(30, 30, leave=1, group=1),
    Slot(30, 30, leave=4, group=1),
]


def test_with_room_every_name_shows():
    assert fit(ROW, 310, more=30, gap=10) == [NAMED, NAMED, NAMED, ICON, ICON]


def test_names_go_before_buttons_and_the_ones_of_a_rank_together():
    assert fit(ROW, 309, more=30, gap=10) == [NAMED, ICON, ICON, ICON, ICON]
    assert fit(ROW, 200, more=30, gap=10) == [ICON] * 5


def test_the_highest_leave_goes_into_the_menu_first():
    gone = []
    for room in range(160, 0, -1):
        states = fit(ROW, room, gap=10)
        for k, s in enumerate(states):
            if s == MENU and k not in gone:
                gone.append(k)
    assert gone == [4, 2, 1, 3]  # (the first one always stays)


@pytest.mark.parametrize("more", [0, 30])
def test_what_shows_never_takes_more_than_the_room(more):
    for room in range(60, 400):
        states = fit(ROW, room, more=more, gap=10)
        assert row_width(ROW, states, 10) + (more if MENU in states else 0) <= room, room


def test_a_group_whose_first_button_is_in_the_menu_still_starts_after_a_gap():
    assert starts(ROW, [ICON, ICON, ICON, MENU, ICON]) == [False, False, False, False, True]
    assert starts(ROW, [MENU, MENU, MENU, ICON, ICON]) == [False] * 5
