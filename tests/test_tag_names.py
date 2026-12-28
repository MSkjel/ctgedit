"""A tag and its Equipment.Item are one tag: where a page uses it, Find and Replace Tag. A
name the page puts together when it runs is never called unused."""

import pytest
from qtkit import app as _app

TAG, ITEM, EQUIPMENT = "FX_SPEED", "FxPlant.Pump1.Speed", "FxPlant.Pump1"


@pytest.fixture
def doc(fx_page):
    _app()
    from ctgedit.editing import EditableDocument

    return EditableDocument.open(fx_page("FxShapes"))


def _rect(doc, **props):
    i = doc.create_object("rectangle", rect=(20, 20, 60, 50), colour=0x336699)
    for k, v in props.items():
        assert doc.ensure_property(i, k, v)
    return i


def _uses(doc, tag=TAG):
    from ctgedit.features.tag_uses import PageTagUses

    return [(u.index, u.access) for u in PageTagUses(doc, doc.tag_index()).uses(tag)]


# ------------------------------------------------------------------------------ the tag list
def test_the_two_names_of_a_tag(doc):
    tags = doc.tag_index()
    assert tags.both_names("fx_speed") == tags.both_names(ITEM.lower()) == (TAG, ITEM)
    assert tags.other_name(TAG) == ITEM and tags.other_name(ITEM) == TAG
    assert tags.other_name("FX_NAME") == "" == tags.other_name("NoSuchTag")
    for name in (TAG, ITEM, TAG + ".V", ITEM + ".V", "Cluster1." + TAG, "Cluster1." + ITEM):
        assert tags.tag_of(name) == TAG, name
    assert tags.tag_of(EQUIPMENT + ".NoSuchItem") == "" == tags.tag_of("NoSuchTag")


# ------------------------------------------------------------------------------ on the page
def test_both_names_are_uses_of_the_tag(doc):
    a = _rect(doc, VISIBLE=TAG + " > 5")
    b = _rect(doc, VISIBLE=ITEM + " > 5")
    _rect(doc, VISIBLE=EQUIPMENT + ".Run")
    assert _uses(doc) == _uses(doc, ITEM) == [(a, "reads"), (b, "reads")]


def test_keyboard_commands_and_the_page_itself_use_tags(doc):
    b = doc.create_object("button", rect=(100, 40, 160, 80), text="Go")
    doc.set_input_commands(b, keys=[{"KEY_SEQ": "F3", "CMD": ITEM + " = 1"}])
    assert doc.set_page_record({"ENTRY_FUNC": "Beep(%s)" % TAG}) is not False
    assert sorted(_uses(doc)) == [(-1, "reads"), (b, "writes")]


@pytest.mark.parametrize(
    "text",
    (
        'Shown("%s")' % EQUIPMENT,  # (a function is given the equipment)
        'Shown("%s")' % ITEM,
        "?Equip?.Speed > 1",
        'Shown("FX_" + Suffix)',
        'Shown(Start + "_SPEED")',
    ),
)
def test_a_name_made_when_the_page_runs_may_be_the_tag(doc, text):
    i = _rect(doc, VISIBLE=text)
    assert _uses(doc) == [(i, "may use")]
    assert _uses(doc, "FX_TEMP") == ([(i, "may use")] if "FX_" in text else [])


def test_what_another_page_is_given_may_be_the_tag(doc):
    i = _rect(doc, METADATA_0="Equip=" + EQUIPMENT)
    assert _uses(doc) == [(i, "may use")]


def test_the_panel_says_what_it_knows(fx_page):
    from ctgedit.ui.panels.tags_dock import TagsDock

    _app()
    dock = TagsDock()
    dock.show_uses(TAG, [])
    assert dock._uses_note.text() == "No field on this page names FX_SPEED."
    dock.show_uses(TAG, [], open_fields=2)
    assert dock._uses_note.text().endswith("2 fields get their tag when the page runs.")
    dock.deleteLater()


def test_a_field_of_nothing_but_a_run_time_name_is_counted(doc):
    from ctgedit.features.tag_uses import PageTagUses

    before = PageTagUses(doc).open_fields
    _rect(doc, VISIBLE="?Tag?")
    assert PageTagUses(doc).open_fields == before + 1


# ------------------------------------------------------------------------------ Find
def _options(doc, text, repl="", **kw):
    """The options of the Find window with ``text`` and ``repl`` typed."""
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog

    dlg = FindReplaceDialog(doc, replace_mode=True, documents=lambda: [doc], current=lambda: doc)
    dlg._ed_find.setText(text)
    dlg._ed_repl.setText(repl)
    try:
        return dlg.options(replace=True)
    finally:
        dlg.done(0)


@pytest.mark.parametrize("text", (TAG, ITEM))
def test_find_finds_the_tag_by_both_names(doc, text):
    import dataclasses

    from ctgedit.features import find_replace as FR

    a, b = _rect(doc, VISIBLE=TAG), _rect(doc, VISIBLE=ITEM + " > 5")
    _rect(doc, VISIBLE=ITEM + "Max > 5")
    hits = FR.find_hits(doc, dataclasses.replace(_options(doc, text), match=FR.MATCH_WORD))
    assert [h.index for h in hits if h.key == "VISIBLE" and h.index >= a] == [a, b]


@pytest.mark.parametrize(
    "text, repl, want",
    (
        (TAG, "FX_PUMP2", ("FX_PUMP2", "FxPlant.Pump2.Run")),
        (ITEM, "FxPlant.Pump2.Run", ("FX_PUMP2", "FxPlant.Pump2.Run")),
        # (what was typed takes the place of what was looked for)
        (TAG, "FxPlant.Pump2.Run", ("FxPlant.Pump2.Run", "FxPlant.Pump2.Run")),
        (ITEM, "FX_PUMP2", ("FX_PUMP2", "FX_PUMP2")),
    ),
)
def test_both_names_become_the_new_tag(doc, text, repl, want):
    from ctgedit.features import find_replace as FR

    a, b = _rect(doc, VISIBLE=TAG), _rect(doc, VISIBLE=ITEM + " > 5")
    rep = FR.replace_all([doc], _options(doc, text, repl), repl)
    got = [doc.object_properties(i)["VISIBLE"] for i in (a, b)]
    assert got == [want[0], want[1] + " > 5"] and not rep.problems


def test_a_tag_without_equipment_takes_the_place_by_its_name(doc):
    from ctgedit.features import find_replace as FR

    b = _rect(doc, VISIBLE=ITEM + " > 5")
    FR.replace_all([doc], _options(doc, TAG, "FX_NAME"), "FX_NAME")
    assert doc.object_properties(b)["VISIBLE"] == "FX_NAME > 5"


def test_an_equipment_name_is_left_when_there_is_no_such_tag(doc):
    from ctgedit.features import find_replace as FR

    a, b = _rect(doc, VISIBLE=TAG), _rect(doc, VISIBLE=ITEM)
    rep = FR.replace_all([doc], _options(doc, TAG, "NoSuchTag"), "NoSuchTag")
    assert doc.object_properties(a)["VISIBLE"] == "NoSuchTag"
    assert doc.object_properties(b)["VISIBLE"] == ITEM
    assert [r.reason for r in rep.rows if r.index == b] == ["There is no tag NoSuchTag."]


def test_the_closed_pages_are_searched_for_both_names(doc, fx_install):
    from ctgedit.features import find_index as FI
    from ctgedit.workers import find_worker as FW

    path = doc.path
    i = _rect(doc, VISIBLE=ITEM)
    doc.save()
    opts = _options(doc, TAG)
    assert FW.options_from_json(FW.options_to_json(opts)) == opts
    req = {"format": FW.FORMAT, "projects": [], "pages": [path], "options": FW.options_to_json(opts)}
    rows = [r for r in FW.find(req)["rows"] if r["index"] == i]
    assert [r["value"] for r in rows] == [ITEM]
    kept = FI.KeptSearch(opts).rows(path)
    assert kept is not None and [r["value"] for r in kept if r["index"] == i] == [ITEM]


def test_select_by_tag_takes_both_names(fx_page):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    try:
        w.open_document(fx_page("FxShapes"))
        i = _rect(w.doc, VISIBLE=ITEM)
        w._refresh()
        w.select_using_tag(TAG)
        assert w._sel == [i]
    finally:
        if w in MainWindow.instances:
            MainWindow.instances.remove(w)
        w.hide()
