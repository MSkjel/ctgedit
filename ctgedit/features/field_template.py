"""Templates in Find and Replace: Jinja between {{ }} and {% %}, filled with the inputs of the
genie a field belongs to."""

from __future__ import annotations

import json
import re
from typing import Dict, Mapping, NamedTuple

#: what a template can use besides the genie's inputs by their names
RESERVED = frozenset(("inputs", "this", "match", "groups"))

#: the kinds of template: a text, a regular expression (what is filled in stands for itself),
#: and the replacement of one (\1 names a group of the match)
TEXT, PATTERN, EXPAND = "text", "pattern", "expand"


class TemplateError(ValueError):
    """Why a template cannot be filled in for a field."""


class Context(NamedTuple):
    """What a field's templates are filled with."""

    inputs: Mapping[str, str] = {}
    page: str = ""
    genie: str = ""  # library.element


def is_template(text) -> bool:
    return isinstance(text, str) and ("{{" in text or "{%" in text)


#: the words of the template language: an input called one is reached with inputs["name"]
_WORDS = frozenset("and or not in is if else true false none".split()) | RESERVED


def reference(name: str) -> str:
    """The template of the genie input ``name``."""
    if re.fullmatch(r"[^\W\d]\w*", name) and name.lower() not in _WORDS:
        return "{{ %s }}" % name
    return "{{ inputs[%s] }}" % json.dumps(name, ensure_ascii=False)


class _Inputs:
    """The genie's inputs by name, in any case and without spaces at the ends."""

    def __init__(self, inputs: Mapping[str, str]):
        self._exact = {k: "" if v is None else str(v) for k, v in inputs.items()}
        self._low: Dict[str, str] = {}
        for k, v in self._exact.items():
            self._low.setdefault(k.strip().casefold(), v)

    def __getitem__(self, name):
        got = self._exact.get(name)
        return got if got is not None else self._low[str(name).strip().casefold()]

    def __contains__(self, name) -> bool:
        return name in self._exact or str(name).strip().casefold() in self._low

    def __iter__(self):
        return iter(self._exact)

    def __len__(self) -> int:
        return len(self._exact)

    def items(self):
        return self._exact.items()


class _Groups:
    """The groups of a regular expression's match: groups[1], groups["name"]."""

    def __init__(self, match):
        self._match = match

    def __getitem__(self, key):
        return self._match.group(key) or ""


_envs = None


def _environments() -> dict:
    """{kind: its Jinja environment}, made at the first template (Jinja is read then)."""
    global _envs
    if _envs is not None:
        return _envs
    from jinja2 import StrictUndefined
    from jinja2.runtime import Context as JinjaContext
    from jinja2.runtime import missing
    from jinja2.sandbox import ImmutableSandboxedEnvironment

    class Names(JinjaContext):
        def resolve_or_missing(self, key):
            if key not in RESERVED and key not in self.vars:
                inputs = self.parent["inputs"]
                if key in inputs:
                    return inputs[key]
            return super().resolve_or_missing(key)

    class Missing(StrictUndefined):
        __slots__ = ()

        @property
        def _undefined_message(self) -> str:
            name, of = self._undefined_name, self._undefined_obj
            if of is missing and name in RESERVED:
                needs = "a regular expression in Find what" if name == "groups" else "a match"
                return "%s needs %s." % (name, needs)
            if of is missing or isinstance(of, _Inputs):
                return "The genie has no input %s." % name
            if isinstance(of, _Groups):
                return "The match has no group %s." % name
            return 'There is no %s here. A name with a dot or a space: inputs["Name.item"].' % name

    class Env(ImmutableSandboxedEnvironment):
        context_class = Names

    _envs = {}
    for kind in (TEXT, PATTERN, EXPAND):
        env = Env(
            undefined=Missing,
            keep_trailing_newline=True,
            finalize=(lambda v: re.escape(str(v))) if kind == PATTERN else None,
        )
        env.filters["regex_replace"] = _regex_replace
        _envs[kind] = env
    return _envs


def _regex_replace(value, pattern: str, replacement: str = "") -> str:
    return re.sub(pattern, replacement, str(value), flags=re.IGNORECASE)


def _parse(env, text: str):
    """The tree of ``text``. A backslash in a quoted text is one, as in a path or in "\\d", where
    Jinja reads "\\n" as a new line; only a quote and a backslash are escaped with it."""

    def tag(m) -> str:
        return re.sub(r"\\([\\'\"])|\\", lambda b: b.group() if b.group(1) else "\\\\", m.group())

    return env.parse(re.sub(r"\{\{.*?\}\}|\{%.*?%\}", tag, text, flags=re.DOTALL))


def _tree(text: str, kind: str):
    """The parsed template; in an EXPAND one the text outside the braces has its groups
    filled in (\\1, \\g<name>)."""
    from jinja2 import nodes

    env = _environments()[kind]
    tree = _parse(env, text)
    if kind == EXPAND:
        for out in tree.find_all(nodes.Output):
            for k, part in enumerate(out.nodes):
                if isinstance(part, nodes.TemplateData) and "\\" in part.data:
                    call = nodes.Call(nodes.Name("_expand", "load"), [nodes.Const(part.data)], [], None, None)
                    out.nodes[k] = call.set_lineno(part.lineno).set_environment(env)
    return tree


#: the templates compiled: (text, kind) -> the template, or why it is not one
_COMPILED: Dict[tuple, object] = {}


def _compiled(text: str, kind: str):
    got = _COMPILED.get((text, kind))
    if got is None:
        from jinja2 import TemplateSyntaxError

        try:
            got = _environments()[kind].from_string(_tree(text, kind))
        except TemplateSyntaxError as e:
            got = TemplateError(str(e.message or "not a template").rstrip(".") + ".")
        if len(_COMPILED) > 256:
            _COMPILED.clear()
        _COMPILED[(text, kind)] = got
    if isinstance(got, TemplateError):
        raise got
    return got


def problem(text: str) -> str:
    """Why ``text`` is not a template ('' = it is one, or plain text)."""
    if is_template(text):
        try:
            _compiled(text, TEXT)
        except TemplateError as e:
            return str(e).rstrip(".")
    return ""


def fill(text: str, context: Context, kind: str = TEXT, match=None) -> str:
    """``text`` filled in with ``context``; ``match``: what the replacement takes the place of
    (a text or a regular expression's match). Raises TemplateError."""
    if not is_template(text):
        return text
    names = {
        "inputs": _Inputs(context.inputs),
        "this": {"page": context.page, "genie": context.genie},
    }
    if isinstance(match, re.Match):
        names.update(match=match.group(), groups=_Groups(match))
        names["_expand"] = lambda part: _expand(match, part)
    elif match is not None:
        names["match"] = match
    template = _compiled(text, kind)
    try:
        return template.render(names)
    except Exception as e:  # noqa: BLE001 -- swallow-ok: what a template can raise is the user's to read
        raise TemplateError(str(e).strip() or type(e).__name__) from None


def _expand(match, part: str) -> str:
    try:
        return match.expand(part)
    except re.error, IndexError:
        return part  # (as a replacement without a template: as it was typed)


def skeleton(text: str, regex: bool) -> str:
    """A regular expression of the text every filled-in ``text`` holds: what is outside its
    braces, '.*' for the rest."""
    from jinja2 import nodes

    try:
        tree = _parse(_environments()[TEXT], text)
    except Exception:  # noqa: BLE001 -- swallow-ok: not a template: nothing is known
        return ".*"
    out = []
    for node in tree.body:
        for part in node.nodes if isinstance(node, nodes.Output) else (None,):
            if isinstance(part, nodes.TemplateData):
                out.append(part.data if regex else re.escape(part.data))
            else:
                out.append(".*")
    return "".join(out)


from ..infra import caches as _caches  # noqa: E402

_caches.register("field_template.compiled", _COMPILED, on=("tests",))
