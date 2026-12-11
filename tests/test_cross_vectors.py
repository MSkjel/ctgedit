"""Vectors shared with the Cicode engine."""

import json
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CANDIDATES = (os.path.join(REPO, "external", "cicode-sim", "conformance", "shared"),)


def _load(name):
    for d in CANDIDATES:
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return json.load(open(p, encoding="utf-8"))
    pytest.skip("the engine's conformance/shared vectors are not checked out")


def test_cicode_names_are_the_vectors_ones():
    from ctgedit import cicode_names as cn
    from ctgedit.format.textcodec import CODEC

    bad = []
    for row in _load("cicode_names.json")["bytes"]:
        ch = bytes([row["byte"]]).decode(CODEC)
        if cn.is_start(ch) != row["start"] or cn.is_part(ch) != row["part"]:
            bad.append("0x%02X" % row["byte"])
    assert not bad


def test_the_tokenizers_take_code_page_names():
    """The field tokens, the rest-state evaluator and the association scan cut a name
    by the same rule (a Norwegian tag is one name, not 'R' + 'r_Temp')."""
    from ctgedit import cicode_lex as L
    from ctgedit.io import cicode_rest as C
    from ctgedit.format import supergenie as S

    name = "R\u00f8r_Temp"
    text = name + ".PV + M\u00e5ling(1)"
    toks = [(text[t.start : t.end], t.kind) for t in L.tokenize(text) if t.kind in (L.NAME, L.FUNCTION)]
    assert toks == [(name + ".PV", L.NAME), ("M\u00e5ling", L.FUNCTION)]
    assert C._tokenize(name + " <> 1")[0] == ("id", name)
    assert S._TOKEN.findall("?" + name + "?") == [name]


def test_too_big_numbers_end_where_the_compiler_ends_them():
    """Every E2058 CtCmp32 reported in the engine's recorded compiles: the field tokens mark
    the same characters ('{0x10000000}0': a hex number stops before the digit past 32 bits,
    a decimal, binary or octal one after it)."""
    import glob
    import re

    from ctgedit import cicode_lex as L

    root = os.path.join(REPO, "external", "cicode-sim", "conformance", "compile")
    spans = []
    for p in glob.glob(os.path.join(root, "**", "*.json"), recursive=True):
        d = json.load(open(p, encoding="utf-8"))
        for e in d.get("errors") or [] if isinstance(d, dict) else []:
            m = re.search(r"\{([^{}]*)\}", e.get("context") or "") if e.get("code") == "E2058" else None
            if m:
                spans.append((p, e["context"], m))
    if not spans:
        pytest.skip("the engine's conformance/compile records are not checked out")
    bad = []
    for p, ctx, m in spans:
        text = ctx[: m.start()] + m.group(1) + ctx[m.end() :]
        a, b = m.start(), m.start() + len(m.group(1))
        if not any(t.kind == L.INVALID and (t.start, t.end) == (a, b) for t in L.tokenize(text)):
            bad.append("%s: %s" % (os.path.relpath(p, root), ctx))
    assert not bad


# -- the install model (conformance/shared/install.json; the engine's Project/Install.cs) -------
def _at(root, p):
    """A vector path: one with a drive or a leading \\\\ as it is, else inside root."""
    if (len(p) >= 2 and p[1] == ":") or p.startswith("\\\\"):
        return p
    return os.path.join(root, p.replace("/", "\\"))


def _build_install_tree(root, tree):
    import datetime
    import struct

    from ctgedit.format.dbf import Dbf

    def write_dbf(path, fields, rows):
        desc = b"".join(
            n.encode("ascii").ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([ln]) + b"\0" * 15
            for n, ln in fields
        )
        d = datetime.date.today()
        head = struct.pack(
            "<BBBBIHH20x",
            3,
            d.year - 1900,
            d.month,
            d.day,
            0,
            32 + len(desc) + 1,
            1 + sum(ln for _n, ln in fields),
        )
        with open(path, "wb") as fh:
            fh.write(head + desc + b"\x0d" + b"\x1a")
        with Dbf(path) as t:
            t.append([t.encode(r) for r in rows])

    for d in tree.get("dirs", []):
        os.makedirs(_at(root, d), exist_ok=True)
    for rel, text in tree.get("files", {}).items():
        p = _at(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(text.replace("{root}", root).encode("cp1252"))
    for rel, rows in tree.get("master", {}).items():
        user = _at(root, rel)
        os.makedirs(user, exist_ok=True)
        write_dbf(
            os.path.join(user, "MASTER.DBF"),
            [("NAME", 64), ("PATH", 200)],
            [{"NAME": n, "PATH": p.replace("{root}", root)} for n, p in rows],
        )
    for rel, names in tree.get("include", {}).items():
        d = _at(root, rel)
        os.makedirs(d, exist_ok=True)
        write_dbf(os.path.join(d, "include.dbf"), [("NAME", 40)], [{"NAME": n} for n in names])


def _k(p):
    return None if p is None else os.path.normcase(os.path.abspath(p))


def test_the_install_model_resolves_as_the_vectors_say(tmp_path):
    """Each case of install.json, built in a folder of its own and resolved as a folder
    install (infra/install.resolve_folder): the engine's tests run the same cases."""
    from ctgedit.format.projects import include_search_dirs
    from ctgedit.infra import install as I

    bad = []
    for n, c in enumerate(_load("install.json")["cases"]):
        root = str(tmp_path / ("case%d" % n))
        os.makedirs(root)
        _build_install_tree(root, c["tree"])
        maps = I.PathMap(I.PathRule.of(f, _at(root, t)) for f, t in c["install"]["maps"])
        inst = I.resolve_folder(_at(root, c["install"]["folder"]), maps)
        want, name = c["expect"], c["name"]
        ini = None if want["ini"] is None else _at(root, want["ini"])
        if _k(inst.ini) != _k(ini):
            bad.append("%s: ini %s (want %s)" % (name, inst.ini, ini))
        user = None if want["user"] is None else _at(root, want["user"])
        if _k(inst.user_dir) != _k(user):
            bad.append("%s: user %s (want %s)" % (name, inst.user_dir, user))
        got = [(_k(r.src), _k(r.dst)) for r in inst.maps.rules]
        exp = [(_k(f), _k(_at(root, t))) for f, t in want["maps"]]
        if got != exp:
            bad.append("%s: maps %s (want %s)" % (name, got, exp))
        if "registered" in want and inst.user_dir:
            reg = {p.name.lower(): p for p in inst.registered(inst.user_dir)}
            if len(reg) != len(want["registered"]):
                bad.append("%s: %d registered (want %d)" % (name, len(reg), len(want["registered"])))
            for low, (written, folder) in want["registered"].items():
                p = reg.get(low)
                if p is None:
                    bad.append("%s: %s is not registered" % (name, low))
                    continue
                if p.written != written.replace("{root}", root):
                    bad.append("%s: %s written %s (want %s)" % (name, low, p.written, written))
                if _k(p.folder) != _k(_at(root, folder)):
                    bad.append("%s: %s folder %s (want %s)" % (name, low, p.folder, folder))
        for proj, incs in want.get("includes", {}).items():
            got = [_k(p) for p in include_search_dirs(_at(root, proj), inst)]
            exp = [_k(_at(root, x)) for x in incs]
            if got != exp:
                bad.append("%s: includes of %s: %s (want %s)" % (name, proj, got, exp))
    assert not bad, "\n".join(bad)


def test_paths_map_as_the_vectors_say():
    from ctgedit.infra import install as I

    v = _load("install.json")["local"]
    m = I.PathMap(I.PathRule.of(f, t) for f, t in v["maps"])
    bad = ["%s: %s (want %s)" % (a, m.local(a), b) for a, b in v["pairs"] if m.local(a) != b]
    assert not bad, "\n".join(bad)
