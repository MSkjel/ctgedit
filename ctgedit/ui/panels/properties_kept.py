"""The object forms the Properties panel keeps: a selection that comes back to an object shows its form again."""

from __future__ import annotations

import contextlib
from dataclasses import dataclass, replace
from PySide6 import QtCore, QtWidgets

from ...model.document import ObjectKind
from .properties_parts import (
    FIELD_CLASSES,
    FieldKeys,
    PanelSection,
    collapsed_sections,
    geometry_reference,
    lock_aspect,
    panel_fold_key,
    panel_is_field,
)


@dataclass
class ObjectTarget:
    """The object a form's Geometry, Appearance and Text sections edit (another one when
    :meth:`KeptForms._take_controls` hands them on)."""

    index: int


@dataclass
class ObjectControls:
    """A form's Geometry, Appearance and Text sections, which an object of the same
    :attr:`signature` can take."""

    signature: tuple
    target: ObjectTarget
    geometry: PanelSection
    appearance: PanelSection
    text: PanelSection | None

    def sections(self):
        yield self.geometry
        yield self.appearance
        if self.text is not None:
            yield self.text


class KeptForms:
    """The object forms the Properties panel keeps (mixed into PropertyPanel)."""

    def _control_key(self, index, obj):
        """What the object's Geometry, Appearance and Text sections are made from besides
        its geometry, colours and caption: objects with the same key can share them. None
        when they are not shared (read only, a group, another kind of object)."""
        if (
            self._ro_reason
            or obj.raw.get("_type_code") == 0x08
            or obj.kind
            not in (
                ObjectKind.RECTANGLE,
                ObjectKind.ELLIPSE,
                ObjectKind.POLYGON,
                ObjectKind.TEXT,
                ObjectKind.NUMBER,
            )
        ):
            return None
        return (
            obj.kind,
            replace(obj.style, text="", line_colour=None, fill_colour=None, text_colour=None),
            bool(obj.style.text) or obj.kind in (ObjectKind.TEXT, ObjectKind.NUMBER),
            self._shows_value(index, obj),
            self._class_has(index, "effects"),
            obj.kind is ObjectKind.RECTANGLE and self._has_corner_radius(index),
            geometry_reference(),
            lock_aspect(),
        )

    def _take_controls(self, signature, lay):
        """The sections of a kept form of ``signature``, moved into ``lay``, and that form
        dropped with its other sections; None when no kept form fits. Only when the kept
        forms are full and no search is shown, and not from a form whose sections are
        folded otherwise than they are now."""
        if signature is None or len(self._kept_forms) < self.KEPT_FORMS or self.search.text():
            return None
        folded = collapsed_sections()
        for key, (old, state) in self._kept_forms.items():
            controls = getattr(old, "_controls", None)
            if controls is None or controls.signature != signature or old.property("ctgSearched"):
                continue
            if any(sec.folded() != (panel_fold_key(sec.title()) in folded) for sec in controls.sections()):
                continue
            self._kept_forms.pop(key)
            old._controls = None
            self._geom = state[0]
            self._geom_ref = geometry_reference()
            self._sync_kept(())
            try:
                for sec in controls.sections():
                    lay.addWidget(sec)
                return controls
            finally:
                self._drop_root(old)
        return None

    def _sync_kept(self, sections) -> None:
        """A kept form shown again: its aspect lock and folded ``sections`` as the settings
        say now (another form may have changed them)."""
        chain = self._geom.get("chain") if self._geom else None
        with contextlib.suppress(RuntimeError):
            if chain is not None and chain.isChecked() != lock_aspect():
                chain.blockSignals(True)
                try:
                    chain.setChecked(lock_aspect())
                finally:
                    chain.blockSignals(False)
            folded = collapsed_sections()
            for sec in sections:
                want = panel_fold_key(sec.title()) in folded
                if sec.folded() != want:
                    sec.set_folded(want, remember=False)

    def _kept_state(self, key):
        """What every kept form depends on besides its selection: the document and its
        change counters (the build key without the selection, the read-only verdict and the
        tool), the theme and the label layout. None: nothing is kept."""
        if key is None or len(key) != 11 or self._doc is None:
            return None
        from ..style import theme

        return (key[0], key[2:8], key[9], theme.generation(), self._label_mode)

    def _kept_form(self, key):
        """The kept form of build key ``key`` (taken out of the kept ones), or None. The
        kept forms are dropped when what they depend on changed."""
        state = self._kept_state(key)
        if state is None or state != self._kept_for:
            self.drop_kept_forms()
            self._kept_for = state
            return None
        ent = self._kept_forms.pop(key, None)
        if ent is None:
            return None
        try:
            ent[0].isHidden()
        except RuntimeError:
            return None
        return ent

    def _keep_or_drop(self, root, key, state) -> None:
        """The object form no longer shown: kept for its selection when nothing it shows
        changed since it was built and no field holds an edit not made; else dropped."""
        was = self._kept_state(key)
        keep = (
            bool(root.property("ctgObjectForm"))
            and was is not None
            and was == self._kept_state(self._built_key)
        )
        if keep:
            from ..style.theme import is_invalid

            with contextlib.suppress(RuntimeError):
                for cls in FIELD_CLASSES:
                    if any(
                        panel_is_field(w) and (FieldKeys.modified(w) or is_invalid(w))
                        for w in root.findChildren(cls)
                    ):
                        keep = False
                        break
        if not keep:
            self._drop_root(root)
            return
        if self._kept_for != was:
            self.drop_kept_forms()
            self._kept_for = was
        with contextlib.suppress(RuntimeError):
            if self._stack.currentWidget() is root:
                self._stack.forget_current()
            root.hide()
        old = self._kept_forms.pop(key, None)
        if old is not None and old[0] is not root:
            self._drop_root(old[0])
        self._kept_forms[key] = (root, state)
        while len(self._kept_forms) > self.KEPT_FORMS:
            first = next(iter(self._kept_forms))
            self._drop_root(self._kept_forms.pop(first)[0])

    def drop_kept_forms(self) -> None:
        """Forget the kept object forms (a setting may have changed what a form shows)."""
        forms, self._kept_forms = self._kept_forms, {}
        self._kept_for = None
        for root, _state in forms.values():
            self._drop_root(root)

    def kept_form_count(self) -> int:
        """How many object forms are kept (tests)."""
        return len(self._kept_forms)

    def _restyle(self, root) -> None:
        """A kept form shown again: laid out for the label layout and the width now."""
        with contextlib.suppress(RuntimeError):
            for form in root.findChildren(QtWidgets.QFormLayout):
                self.style_form(form)
            if self.isVisible():
                root.setMaximumWidth(max(1, self.viewport().width()))

    def changeEvent(self, e) -> None:  # noqa: N802 -- Qt API
        # (a dialog opened, or another program: a setting, the palette or a library may
        # change what a form shows; the kept forms go)
        if e.type() == QtCore.QEvent.ActivationChange and self._kept_forms:
            self.drop_kept_forms()
        super().changeEvent(e)
