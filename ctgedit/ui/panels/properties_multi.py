"""The Properties panel with several objects selected: the animations they have (a value they
do not share shows as Mixed; an edit goes on every one of them as one undo step), Add
animation for the kinds they all take, and the inputs of several placed copies of one genie."""

from __future__ import annotations

import dataclasses
import re
from typing import TYPE_CHECKING

from PySide6 import QtCore, QtWidgets

from ...format import dspval as DV
from ...format import fillcolour as FC
from ...format import inputs as IN
from ...format.cnum import c_atoi
from ..style.theme import px
from . import animation as A
from .properties_parts import (
    ADDED_SECTION,
    AXIS_ROWS,
    FAMILY_DISPLAY,
    FAMILY_FILL_LEVEL,
    FAMILY_MOVE,
    FAMILY_ROTATE,
    FAMILY_SCALE,
    FILL_DIRECTIONS,
    INPUT_KEYBOARD,
    INPUT_TOUCH,
    METADATA,
    ROW_TIPS,
    TOUCH_ROWS,
    breakable,
    parse_colour_pair,
)
from .properties_widgets import AddAnimationCombo, MixedField

if TYPE_CHECKING:
    from .properties import PropertyPanel

MIXED = "Mixed"


class _Rows(QtWidgets.QStyledItemDelegate):
    """A list's rows in the list's colours (Qt's own take the box's: dim for Mixed)."""

    def sizeHint(self, option, index):  # noqa: N802 -- Qt naming
        return super().sizeHint(option, index).expandedTo(QtCore.QSize(0, px(24)))


def choose(combo, at: int) -> None:
    """Row ``at`` of a list, or for -1 Mixed in the dim colour."""
    combo.setPlaceholderText(MIXED)
    combo.setCurrentIndex(at)
    combo.setProperty("standIn", at < 0)
    if at < 0:
        combo.setItemDelegate(_Rows(combo))


#: Hidden when and Disable when have rows of their own for several objects (_MULTI_ANIMATION)
_OWN_ROWS = ("VISIBLE", "DISABLED", METADATA)


def common(values):
    """The value all of ``values`` have, None when they differ."""
    got = list(dict.fromkeys(values))
    return got[0] if len(got) == 1 else None


def picked_pair(pair, part: int, got) -> list:
    """The ON colour ``pair`` (its two flash phases) after the picker gave ``got`` for phase
    ``part``."""
    from .. import colour_picker

    pair = list(pair)
    if part == 0 and got[0] != got[1]:
        return list(got[:2])  # a flashing favourite: both phases
    if part == 0 and (pair[0] == pair[1] or colour_picker.T.is_clear(got[0])):
        return [got[0], got[0]]  # a steady colour stays steady
    pair[part] = got[0]
    return pair


class MultiAnimation:
    """A mixin of PropertyPanel."""

    # -- what is edited --------------------------------------------------------------------
    def _editable_of(self: "PropertyPanel", indices: list) -> list:
        return [i for i in indices if not self._object_read_only(i)]

    def _multi_section(self: "PropertyPanel", title: str, have: list, of: list, which: str):
        """A section of an animation ``have`` of the ``of`` objects have."""
        if len(have) != len(of):
            title = "%s (%d of %d)" % (title, len(have), len(of))
        return self._section(title, remove=lambda: self._remove_from_all(which, have))

    def _multi_animations(self: "PropertyPanel", lay, indices: list) -> bool:
        """The animation sections and Add animation. False when the objects take none."""
        doc = self._doc
        idx = self._editable_of(indices)
        if len(idx) < 2:
            return False
        props = {i: dict(doc.object_properties(i)) for i in idx}
        shown = lay.count()
        self._multi_fill_colour(lay, idx, props)
        self._multi_rows(lay, "Fill level", idx, props, FAMILY_FILL_LEVEL, "fill_level")
        self._multi_rows(
            lay, "Movement / Scaling", idx, props, FAMILY_MOVE + FAMILY_ROTATE + FAMILY_SCALE, "motion"
        )
        self._multi_input(lay, idx)
        self._multi_display(lay, idx, props)
        every = [self._can_have(i, props[i]) for i in idx]
        kinds = [e for e in every[0] if all(e in other for other in every[1:]) and e[1] not in _OWN_ROWS]
        if kinds:
            combo = AddAnimationCombo(
                lambda: [e for e in kinds if not all(self._has_animation(i, props[i], e[1]) for i in idx)]
            )
            combo.setToolTip("Add an animation to all the selected objects")
            combo.activated.connect(lambda pos, c=combo: self._on_add_to_all(idx, c, pos))
            lay.addWidget(combo)
        return lay.count() > shown

    # -- rows ------------------------------------------------------------------------------
    def _commit_all(self: "PropertyPanel", ed, label: str, indices: list, write) -> None:
        """Store the text of ``ed`` with ``write(index, text)`` on every object, unless it is
        a Mixed field left alone."""
        text = ed.text()
        if self._building or (text == (ed.property("orig") or "") and not ed.property("mixed")):
            return
        if ed.property("mixed") and not text:
            return
        # (first: the edit may build the form again)
        ed.setProperty("orig", text)
        ed.setProperty("mixed", False)
        ed.setPlaceholderText("")
        self._multi_apply(label, indices, lambda i: write(i, text))

    def _show_common(self: "PropertyPanel", ed, values) -> None:
        """Load ``ed`` with the value the objects share, or show Mixed."""
        value = common(values)
        ed.setProperty("mixed", value is None)
        (ed.set_value if hasattr(ed, "set_value") else ed.setText)(value or "")
        ed.setProperty("orig", ed.text())
        ed.setCursorPosition(0)
        if value is None:
            ed.setPlaceholderText(MIXED)

    def _multi_text(self: "PropertyPanel", key: str, label: str, have: list, props: dict, kind: str):
        """A row's field for text, expression or ranged expression ``key``."""
        ed = self._expr_line("", "display" if key == "TXT_STR" else kind) if kind else self._line("")
        ranged = kind == "range"
        if ranged:
            from ..objprops.range_field import RangeField

            ed.attach_range(RangeField())
        self._show_common(ed, [props[i].get(key, "") for i in have])
        ed.setProperty("propKey", key)
        doc = self._doc

        def commit(*_a):
            if self._building:
                return
            problem = ed.range_problem() if ranged else ""
            if problem:
                self._say(problem)
                return
            self._commit_all(ed, label.lower(), have, lambda i, v: doc.ensure_property(i, key, v))

        ed.editingFinished.connect(commit)
        if ranged:
            rf = ed.range_field
            rf.check.toggled.connect(commit)
            rf.minimum.editingFinished.connect(commit)
            rf.maximum.editingFinished.connect(commit)
        return ed

    def _multi_number(self: "PropertyPanel", key: str, label: str, have: list, props: dict) -> MixedField:
        from ..objprops.fields import number_range

        lo, hi, unit = number_range(key) or (-32767, 32767, "")

        def own(i, dflt=0):
            text = str(props[i].get(key) or "").strip()
            return int(text) if re.fullmatch(r"-?\d+", text) else dflt

        sp = MixedField(lo=lo, hi=hi, suffix=unit, live_steps=True)
        sp.set_mixed(common(props[i].get(key) for i in have) is None, own(have[0], max(lo, 0)))
        sp.setProperty("propKey", key)
        if key in ROW_TIPS:
            sp.setToolTip(ROW_TIPS[key])
        doc = self._doc
        sp.valueCommitted.connect(
            lambda v, f=sp: self._multi_apply(
                label.lower(),
                have,
                lambda i: doc.set_property(i, key, str(self._each_value(f, v, own(i)))),
            )
        )
        return sp

    def _multi_combo(self: "PropertyPanel", items, current, chosen) -> QtWidgets.QComboBox:
        """A choice of ``items`` [(text, data)] at ``current`` (None: Mixed)."""
        cb = QtWidgets.QComboBox()
        for text, data in items:
            cb.addItem(text, data)
        at = next((k for k, (_t, d) in enumerate(items) if d == current), -1)
        choose(cb, at if current is not None else -1)
        cb.activated.connect(lambda pos: chosen(cb.itemData(pos)))
        return cb

    def _add_multi_row(
        self: "PropertyPanel", form, label: str, field, have: list, of: list, said: int = 0
    ) -> None:
        """A field for ``have`` of the ``of`` objects; how many, unless the section's heading
        says so (``said``, or all of them)."""
        form.addRow(self._scrub(label, field) if isinstance(field, MixedField) else label, field)
        if getattr(field, "range_field", None) is not None:
            self._range_rows(form, field)
        if len(have) != (said or len(of)):
            note = self._dim_label("%d of %d objects" % (len(have), len(of)))
            note.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
            form.setWidget(form.rowCount(), QtWidgets.QFormLayout.FieldRole, note)

    def _multi_rows(self: "PropertyPanel", lay, title: str, idx, props, rows, which: str) -> None:
        """Fill level, or Movement / Scaling: the rows any of the objects has."""
        drivers = [k for k, _l, kind in rows if kind == "range"]
        having = [i for i in idx if any(k in props[i] for k in drivers)]
        if not having:
            return
        box = self._multi_section(title, having, idx, which)
        form = box.form()
        driver = ""
        for key, label, kind in rows:
            driver = key if kind == "range" else driver
            have = [i for i in having if key in props[i] and driver in props[i]]
            if not have:
                continue
            ed = (
                self._multi_number(key, label, have, props)
                if kind == "number"
                else self._multi_text(key, label, have, props, kind)
            )
            self._add_multi_row(form, label, ed, have, having)
        if which == "fill_level":
            self._multi_level_rows(form, having, props)
        else:
            self._multi_axis_rows(form, having, props)
        lay.addWidget(box)

    def _multi_level_rows(self: "PropertyPanel", form, have: list, props: dict) -> None:
        doc = self._doc

        def direction(pos):
            self._multi_apply(
                "fill direction",
                have,
                lambda i: (
                    doc.ensure_property(i, "FILMODE", str(pos))
                    if pos
                    else "FILMODE" in props[i] and doc.remove_property(i, "FILMODE")
                ),
            )

        items = [(t, k) for k, t in enumerate(FILL_DIRECTIONS)]
        form.addRow(
            "Fill direction",
            self._multi_combo(items, common(FC.direction(props[i]) for i in have), direction),
        )
        pairs = [tuple(FC.level_background(props[i])) for i in have]
        btn = self._pair_swatch(pairs, "Background Colour")

        def background():
            got = self._choose_colour(common(pairs), title="Background Colour", anchor=btn)
            if got is not None:
                self._multi_apply(
                    "background colour", have, lambda i: doc.set_property(i, "FILCOL", FC.fmt_pair(got))
                )

        btn.clicked.connect(lambda _=False: background())
        form.addRow("Background colour", btn)

    def _multi_axis_rows(self: "PropertyPanel", form, having: list, props: dict) -> None:
        from ..objprops import motion as MO

        doc = self._doc
        for label, family, keys, _page in AXIS_ROWS:
            have = [i for i in having if any((props[i].get(k) or "").strip() for k in keys)]
            if not have:
                continue
            axis = MO.AXES[family]

            def chosen(state, axis=axis, have=have, label=label):
                def one(i):
                    done = False
                    for key, value in MO.axis_edits(axis, tuple(state)):
                        if value is not None:
                            done = bool(doc.ensure_property(i, key, value)) or done
                        elif key in props[i]:
                            done = bool(doc.remove_property(i, key)) or done
                    return done

                self._multi_apply(label.lower(), have, one)

            state = common(MO.axis_state(props[i], axis)[0] for i in have)
            cb = self._multi_combo(MO.axis_choices(family), state, chosen)
            if state is not None and state[0]:
                cb.setPlaceholderText("Custom")
            self._add_multi_row(form, label, cb, have, having)

    # -- fill colour -----------------------------------------------------------------------
    def _pair_swatch(self: "PropertyPanel", pairs: list, title: str):
        pair = common(pairs)
        if pair is None:
            return self._multi_swatch([p[0] for p in pairs] + [None], title)
        return self._swatch_button(pair[0], off=pair[1], title=title)

    def _multi_fill_colour(self: "PropertyPanel", lay, idx: list, props: dict) -> None:
        have = [i for i in idx if A.stored_keys(props[i], FC.KEYS)]
        if not have:
            return
        box = self._multi_section("Fill colour", have, idx, "fill_color")
        form = box.form()
        modes = {i: c_atoi(props[i].get("COLMODE")) for i in have}
        mode = common(modes.values())
        form.addRow("Type", self._ro_label(MIXED if mode is None else FC.TYPE_LABELS.get(mode, str(mode))))
        on = [i for i in have if "COL_MAXON" in props[i]]
        if on:
            from ..flow_layout import FlowLayout

            row = QtWidgets.QWidget()
            h = FlowLayout(row, spacing=4)
            pairs = {i: parse_colour_pair(props[i]["COL_MAXON"]) for i in on}
            for part, name in ((0, "Colour"), (1, "Flash to")):
                btn = self._multi_swatch([pairs[i][part] for i in on], name)
                btn.setToolTip("%s: goes on all %d objects" % (name, len(on)))
                btn.clicked.connect(lambda _=False, p=part, b=btn: self._on_all_on_colours(on, pairs, p, b))
                h.addWidget(btn)
            self._add_multi_row(form, "At maximum" if mode == FC.GRADIENT else "ON colour", row, on, have)
        for key in FC.CONDITION_KEYS + ("COL_ARR", "COL_EXP"):
            # (an On / Off colour's condition shows before it is typed)
            some = [i for i in have if key in props[i] or (key == "COL_A" and modes[i] == FC.ON_OFF)]
            if not some:
                continue
            same = common(modes[i] for i in some)
            label = (
                "ON colour when"
                if key == "COL_A" and same == FC.ON_OFF
                else {"COL_ARR": "Array expression", "COL_EXP": "Colour expression"}.get(
                    key, "Condition " + key[-1]
                )
            )
            kind = "range" if key == "COL_EXP" and same in FC.RANGED else "expr"
            self._add_multi_row(form, label, self._multi_text(key, label, some, props, kind), some, have)
        lay.addWidget(box)

    def _on_all_on_colours(self: "PropertyPanel", have: list, pairs: dict, part: int, btn) -> None:
        if self._building or self._doc is None:
            return
        first = pairs[have[0]]
        got = self._choose_colour(
            (first[0], first[1]) if part == 0 else (first[1], first[1]),
            title="ON Colour" if part == 0 else "Flash To",
            flash=part == 0,
            transparent=part == 0,
            anchor=btn,
            focus_entry=self._take_entry_focus(),
        )
        if got is None:
            return
        doc = self._doc

        def one(i):
            return doc.set_property(i, "COL_MAXON", "0x%08x,0x%08x" % tuple(picked_pair(pairs[i], part, got)))

        self._multi_apply("fill colour", have, one)

    # -- commands --------------------------------------------------------------------------
    def _multi_input(self: "PropertyPanel", lay, idx: list) -> None:
        doc = self._doc
        info = {i: doc.input_commands(i) for i in idx}
        info = {i: d for i, d in info.items() if d["editable"]}
        touched = [i for i in info if info[i]["touch"] or (id(doc), i) in self._show_touch]
        keyed = [i for i in info if info[i]["keys"]]
        having = [i for i in idx if i in touched or i in keyed]
        if not having:
            return
        box = self._multi_section("Input", having, idx, "input")
        form = box.form()
        for key, label in TOUCH_ROWS:
            have = [i for i in touched if not info[i]["button"] or key in IN.BUTTON_TOUCH_KEYS]
            if not have or key == "RPT_RATE":
                continue
            ed = self._expr_line("", "command")
            self._show_common(ed, [(info[i]["touch"] or {}).get(key, "") for i in have])
            ed.setProperty("propKey", key)

            def write(i, text, key=key):
                self._show_touch.discard((id(doc), i))  # (its record shows it now)
                touch = dict(doc.input_commands(i)["touch"] or {})
                touch[key] = text
                return doc.set_input_commands(i, touch=touch)

            ed.editingFinished.connect(
                lambda e=ed, t=have, w=write: self._commit_all(e, "touch command", t, w)
            )
            self._add_multi_row(form, label, ed, have, having)
        for seq in dict.fromkeys(k.get("KEY_SEQ", "") for i in keyed for k in info[i]["keys"]):
            at = {
                i: n
                for i in keyed
                for n, k in reversed(list(enumerate(info[i]["keys"])))
                if k.get("KEY_SEQ", "") == seq
            }
            ed = self._expr_line("", "command")
            self._show_common(ed, [info[i]["keys"][n].get("CMD", "") for i, n in at.items()])
            ed.setProperty("propKey", "@key")

            def write_key(i, text, at=at):
                return doc.set_input_property(doc.keyboard_children(i)[at[i]], "CMD", text)

            ed.editingFinished.connect(
                lambda e=ed, t=list(at), w=write_key: self._commit_all(e, "keyboard command", t, w)
            )
            self._add_multi_row(form, "Key %s" % seq if seq else "Key", ed, list(at), having)
        lay.addWidget(box)

    # -- display value ---------------------------------------------------------------------
    def _multi_display(self: "PropertyPanel", lay, idx: list, props: dict) -> None:
        doc = self._doc
        having = [i for i in idx if A.has_display_value(props[i])]
        if not having:
            return
        box = self._multi_section("Display value", having, idx, "display_value")
        form = box.form()
        modes = {i: c_atoi(props[i].get("TXTMODE")) for i in having}
        mode = common(modes.values())
        form.addRow("Type", self._ro_label(MIXED if mode is None else DV.TYPE_LABELS.get(mode, str(mode))))
        valued = [i for i in having if modes[i] in (DV.NUMERIC, DV.STRING)]
        if valued:
            ed = self._expr_line("", "expr")
            self._show_common(ed, [doc.text_display(i).expression for i in valued])
            ed.setProperty("propKey", "TXT_STR")

            def write(i, text):
                before = doc.text_display(i)
                return doc.apply_text_display(i, before, dataclasses.replace(before, expression=text))

            ed.editingFinished.connect(lambda: self._commit_all(ed, "display value", valued, write))
            self._add_multi_row(form, "Expression", ed, valued, having)
        numbers = [i for i in having if modes[i] == DV.NUMERIC]
        if numbers:

            def write_format(field):
                def one(i):
                    before = doc.text_display(i)
                    return doc.apply_text_display(i, before, dataclasses.replace(before, fmt=field.format()))

                self._multi_apply("display value", numbers, one)

            fmt = common(doc.text_display(i).fmt for i in numbers)
            self._add_multi_row(form, "Format", self._format_field(fmt, form, write_format), numbers, having)
        for key, label, kind in FAMILY_DISPLAY:
            have = [i for i in having if key in props[i] and i not in valued]
            if have and key != "TXTMODE":
                if key == "TXT_A" and mode == DV.ON_OFF:
                    label = "ON text when"
                self._add_multi_row(
                    form, label, self._multi_text(key, label, have, props, kind), have, having
                )
        lay.addWidget(box)

    # -- add and remove --------------------------------------------------------------------
    def _on_add_to_all(self: "PropertyPanel", idx: list, combo, pos: int) -> None:
        """'Add animation…' of several objects: on those that do not have it yet."""
        data = combo.itemData(pos) if pos > 0 else None
        text = combo.itemText(pos)
        combo.setCurrentIndex(0)
        if self._building or self._doc is None or not data:
            return
        doc = self._doc
        key, default = data
        todo = [i for i in idx if not self._has_animation(i, dict(doc.object_properties(i)), key)]
        self._pending_focus = ADDED_SECTION.get(key)
        if key == INPUT_TOUCH:
            self._show_touch.update((id(doc), i) for i in todo)
            self.refresh()
            return
        if key == INPUT_KEYBOARD:
            from ..objprops.input import KeySequenceDialog

            used = sorted({k.get("KEY_SEQ", "") for i in idx for k in doc.input_commands(i)["keys"]})
            seq = KeySequenceDialog.get_sequence(self, doc, "", used)
            if not seq:
                self._pending_focus = None
                return
            self._multi_apply(
                "keyboard command", idx, lambda i: doc.add_input(i, "keyboard", {"KEY_SEQ": seq}) is not None
            )
        else:
            self._multi_apply(
                "add %s" % text.lower(), todo, lambda i: A.add_animation(doc, i, key, default, text)
            )
        QtCore.QTimer.singleShot(0, self, self._refresh_if_stale)

    def _remove_from_all(self: "PropertyPanel", which: str, have: list) -> None:
        self._multi_apply(
            "remove %s" % self.REMOVE_NAMES.get(which, which),
            have,
            lambda i: self._clear_family(i, which),
        )
        QtCore.QTimer.singleShot(0, self, self._refresh_if_stale)

    # -- several copies of one genie -------------------------------------------------------
    def _input_field(self: "PropertyPanel", name: str, use):
        """A field for the genie input ``name``: plain for a text or a setting, else it
        completes equipment or tags."""
        from ...features import genie_uses as GU
        from ..objprops.expression import ExpressionField
        from .sa_pickers import equipment_completer, is_equipment_param

        if use is not None and use.role in (GU.ROLE_TEXT, GU.ROLE_OTHER):
            return self._line("")
        ctx = self._expr_context()
        if is_equipment_param(name):
            ed = self._line("")
            ed.setCompleter(equipment_completer(ctx.project_dir, ed))
            return ed
        ed = ExpressionField(ctx, wizard=("tag",), field_kind="tag")
        ed.set_names(ctx.completion_model())
        return ed

    def _multi_inputs(self: "PropertyPanel", lay, idx: list) -> bool:
        """The inputs of several placed copies of one genie."""
        doc = self._doc
        genies = doc.same_genies(idx)
        if len(genies) < 2:
            return False
        values = {i: dict(doc.genie_all_params(i)) for i in genies}
        names = list(dict.fromkeys(k for v in values.values() for k in v))
        if not names:
            return False
        link = doc.genie_link(genies[0])
        box = self._section("Inputs (%d %s)" % (len(genies), "%s.%s" % link[:2]))
        form = box.form()
        editable = self._editable_of(genies)
        uses = doc.genie_param_uses(genies[0]) or {}
        for name in names:
            ed = self._input_field(name, uses.get(name.lower()))
            self._show_common(ed, [values[i].get(name) or "" for i in genies])
            ed.setProperty("propKey", "@input:" + name)
            ed.setReadOnly(not editable)
            ed.editingFinished.connect(
                lambda e=ed, n=name: self._commit_all(
                    e, "genie inputs", editable, lambda i, v: doc.set_genie_bindings(i, {n: v})
                )
            )
            form.addRow(breakable(name), ed)
        b = QtWidgets.QPushButton("Inputs Table…")
        b.setToolTip("One row per genie and one column per input")
        b.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        b.setEnabled(bool(editable))
        b.clicked.connect(lambda _=False: self.editInputsTable.emit(list(genies)))
        form.addRow(b)
        lay.addWidget(box)
        return True
