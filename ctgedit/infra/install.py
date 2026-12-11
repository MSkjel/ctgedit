"""Where the Plant SCADA install is. All install lookups go through here."""

from __future__ import annotations

import glob
import ntpath
import os
import re
import threading
from dataclasses import dataclass
from typing import Dict, List, Optional

ENV = "CTG_SCADA_ROOT"
#: the value of CTG_SCADA_ROOT that means 'no install'
NONE = "none"
#: another computer's install folder (Config and User) through a share; CTG_SCADA_ROOT wins
SHARE_ENV = "CTG_SCADA_SHARE"

#: the real installs' citect.ini files (the fall back when the registry names none)
_INI_GLOB = r"C:\ProgramData\AVEVA Plant SCADA*\Config\citect.ini"
#: the real installs' Bin folders, by product family (the first family with a hit wins
#: for :func:`bin_dir`)
_BIN_GLOBS = (
    r"C:\Program Files (x86)\AVEVA Plant SCADA*\Bin",
    r"C:\Program Files (x86)\AVEVA\Plant SCADA*\Bin",
    r"C:\Program Files (x86)\Schneider Electric\Citect SCADA*\Bin",
)
#: the folders the Tools menu also looks in for a program (the 64-bit install)
_TOOL_DIRS = (r"C:\Program Files\AVEVA Plant SCADA\Bin",)
#: the real install's help pages (its HTML topics)
_DOCS = r"C:\ProgramData\AVEVA\Product Documentation\Plant SCADA\content\en"
#: the registry keys whose sub keys carry DefaultINIPath
_REG_KEYS = (
    r"SOFTWARE\WOW6432Node\Citect\SCADA Installs",
    r"SOFTWARE\Citect\SCADA Installs",
    r"SOFTWARE\WOW6432Node\AVEVA\Plant SCADA Installs",
    r"SOFTWARE\AVEVA\Plant SCADA Installs",
)

_USER_RE = re.compile(r"^\s*USER\s*=\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)

#: path mappings: 'from>to|from>to' (the engine's --map takes the same text)
MAP_ENV = "CTG_PATH_MAP"
ARROW, BETWEEN = ">", "|"


def mode() -> str:
    """'real' (the machine's own install), 'fake' (CTG_SCADA_ROOT = a folder), 'none'
    (CTG_SCADA_ROOT = none) or 'shared' (CTG_SCADA_SHARE: another computer's install
    through a share). No disk access: a share that is offline still reads as 'shared'."""
    v = (os.environ.get(ENV) or "").strip()
    if v:
        return "none" if v.lower() == NONE else "fake"
    return "shared" if share_root() else "real"


def is_overridden() -> bool:
    """Is the install another than the machine's own (a fake install, none, a share)?"""
    return mode() != "real"


def is_shared() -> bool:
    """Is the install another computer's, through a share (:data:`SHARE_ENV`)?"""
    return mode() == "shared"


#: why a part that needs Plant SCADA on this computer is off in the shared mode
SHARED_NOT_LOCAL = (
    "This needs Plant SCADA installed on this computer. The install in use is a shared "
    "folder (Settings > Pages and libraries > Shared install)."
)


def share_root() -> Optional[str]:
    """The shared install's folder (CTG_SCADA_SHARE, normalised), or None."""
    v = (os.environ.get(SHARE_ENV) or "").strip().strip('"')
    return os.path.normpath(v) if v else None


def _fake_root() -> str:
    return os.path.abspath(os.environ[ENV].strip())


# -- path mappings (conformance/shared/install.json; the engine's Project/Install.cs) ------------
def normal(path: str) -> str:
    """A path as paths are compared and mapped: '/' as '\\', '.' and '..' applied, no
    trailing separator but a drive root's ('C:\\')."""
    p = ntpath.normpath(path or ".")
    drive, rest = ntpath.splitdrive(p)
    r = rest.rstrip("\\")
    if not r and rest and len(drive) == 2:
        return drive + "\\"
    return drive + r


def inside(path: str, folder: str) -> Optional[str]:
    """The part of ``path`` inside ``folder`` (both :func:`normal`): '' for the folder itself,
    None when it is outside (no case, whole folder names)."""
    p, f = path.lower(), folder.lower()
    if p == f:
        return ""
    prefix = f if f.endswith("\\") else f + "\\"
    return path[len(prefix) :] if p.startswith(prefix) else None


@dataclass(frozen=True)
class PathRule:
    """A folder as an install's files name it (``src``), and the folder this computer reaches
    it as (``dst``); ``automatic``: made by the install, not given."""

    src: str
    dst: str
    automatic: bool = False

    @staticmethod
    def of(src: str, dst: str, automatic: bool = False) -> "PathRule":
        return PathRule(normal(src), normal(dst), automatic)

    def text(self) -> str:
        return self.src + ARROW + self.dst


class PathMap:
    """The path mappings of an install: the rule whose ``src`` is the longest folder prefix of
    a path wins, the given rules before the automatic one; a path no rule takes is kept."""

    def __init__(self, rules=()):
        rules = list(rules)
        given = [r for r in rules if not r.automatic]
        auto = [r for r in rules if r.automatic]
        self.rules = tuple(sorted(given, key=lambda r: -len(r.src)) + sorted(auto, key=lambda r: -len(r.src)))

    @staticmethod
    def rule(text: str) -> PathRule:
        """One 'from>to' rule; ValueError when it is not one."""
        parts = text.split(ARROW)
        if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
            raise ValueError("A path mapping is a folder, then %s, then a folder: %s" % (ARROW, text))
        return PathRule.of(parts[0].strip(), parts[1].strip())

    @classmethod
    def parse(cls, text: Optional[str]) -> "PathMap":
        """The text form 'from>to|from>to' (ValueError on a bad rule)."""
        return cls(cls.rule(t) for t in (text or "").split(BETWEEN) if t.strip())

    def text(self) -> str:
        """The given rules as text."""
        return BETWEEN.join(r.text() for r in self.rules if not r.automatic)

    def given(self) -> List[PathRule]:
        return [r for r in self.rules if not r.automatic]

    def local(self, path: str) -> str:
        """The path this computer reaches ``path`` (as an install's file names it) as."""
        p = normal(path)
        for r in self.rules:
            rest = inside(p, r.src)
            if rest is not None:
                return normal(ntpath.join(r.dst, rest)) if rest else r.dst
        return p

    def given_rule_takes(self, path: str) -> bool:
        p = normal(path)
        return any(not r.automatic and inside(p, r.src) is not None for r in self.rules)

    def with_rule(self, rule: PathRule) -> "PathMap":
        return PathMap(self.rules + (rule,))

    def __bool__(self) -> bool:
        return bool(self.rules)


def path_maps() -> PathMap:
    """The given path mappings (CTG_PATH_MAP); a rule that cannot be read is left out (the
    settings check each rule as it is typed)."""
    rules = []
    for t in (os.environ.get(MAP_ENV) or "").split(BETWEEN):
        if not t.strip():
            continue
        try:
            rules.append(PathMap.rule(t))
        except ValueError:  # swallow-ok: a garbled environment rule is left out
            continue
    return PathMap(rules)


@dataclass(frozen=True)
class RegisteredProject:
    """One MASTER.DBF row: the project's name, PATH as written (what the compiler and the
    runtime use) and the folder this computer reaches it as."""

    name: str
    written: str
    folder: str


def master_of(user_dir: str) -> Optional[str]:
    """MASTER.DBF of a folder (any case), or None."""
    try:
        names = os.listdir(user_dir)
    except OSError:
        return None
    for n in names:
        if n.lower() == "master.dbf":
            return os.path.join(user_dir, n)
    return None


def _key(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


@dataclass(frozen=True)
class Install:
    """The install projects are read from (conformance/shared/install.json; the engine's
    Project/Install.cs is the same model): its mode, folder, citect.ini, User folder and path
    mappings, and MASTER.DBF read through them."""

    mode: str  # real, fake, shared or none
    folder: Optional[str]
    ini: Optional[str]
    user_dir: Optional[str]
    maps: PathMap

    @property
    def is_folder(self) -> bool:
        """A folder install (a copy or a share), not this computer's own."""
        return self.mode in ("fake", "shared")

    def local(self, written: str) -> str:
        return self.maps.local(written)

    def row_folder(self, user_dir: str, name: str, written: str) -> str:
        """A MASTER.DBF row's folder: a blank PATH is User\\NAME, a relative one is inside
        User; then mapped."""
        p = (written or "").strip() or (name or "").strip()
        return self.local(ntpath.join(user_dir, p))

    def registered(self, user_dir: str) -> List[RegisteredProject]:
        """MASTER.DBF of ``user_dir``, the first row of a name, in row order ([] when it is
        absent or cannot be read)."""
        from ..format.projects import read_dbf_rows

        path = master_of(user_dir)
        if path is None:
            return []
        out, seen = [], set()
        for row in read_dbf_rows(path):
            name = (row.get("NAME") or "").strip()
            if not name or name.lower() in seen:
                continue
            seen.add(name.lower())
            written = (row.get("PATH") or "").strip()
            out.append(RegisteredProject(name, written, self.row_folder(user_dir, name, written)))
        return out

    def master_projects(self, user_dir: str) -> Dict[str, str]:
        """Lower-case NAME -> the folder of each MASTER.DBF row of ``user_dir``."""
        return {p.name.lower(): p.folder for p in self.registered(user_dir)}

    def other_user_dirs(self, user_dir: str) -> List[str]:
        """The User folders of the installs beside the one of ``user_dir`` (found from its own
        folder: a share's are the server's, never this computer's)."""
        from ..format.projects import sibling_install_user_dirs

        return sibling_install_user_dirs(user_dir)

    def registers_here(self, project_dir: str) -> bool:
        """Does this install's MASTER.DBF register the folder ``project_dir``?"""
        if not self.user_dir:
            return False
        k = _key(project_dir)
        return any(_key(p.folder) == k for p in self.registered(self.user_dir))

    def user_dir_of(self, project_dir: str) -> Optional[str]:
        """The User folder whose MASTER.DBF names the project's includes: the folder that
        holds it when that is a User folder, else this install's when it registers the
        project; None when neither."""
        parent = os.path.dirname(os.path.abspath(project_dir))
        if master_of(parent):
            return parent
        return self.user_dir if self.registers_here(project_dir) else None

    def unit_user_dir(self, project_dir: str) -> Optional[str]:
        """The User folder whose MASTER.DBF compiles the project: the folder that holds it
        when that is a User folder, else this install's."""
        parent = os.path.dirname(os.path.abspath(project_dir))
        return parent if master_of(parent) else self.user_dir

    def user_dirs_for(self, project_dir: str) -> List[str]:
        """The User folders a project's include names are looked up in, in order: the folder
        that holds it, the installs beside it, and this install's User folder when it
        registers a project outside every User folder."""
        parent = os.path.dirname(os.path.abspath(project_dir))
        out = [parent] + self.other_user_dirs(parent)
        if not master_of(parent) and self.user_dir and self.registers_here(project_dir):
            if all(_key(u) != _key(self.user_dir) for u in out):
                out.append(self.user_dir)
        return out

    def request(self) -> dict:
        """What the engine is started with for this install (its --install / --map; the
        engine's discovery entry holds the same): {folder, maps: [[from, to]]}."""
        return {
            "folder": self.folder if self.is_folder else None,
            "maps": [[r.src, r.dst] for r in self.maps.given()],
        }


def _ini_user_raw(ini_path: str) -> Optional[str]:
    """The ``[CtEdit] USER=`` folder of one citect.ini as written, or None."""
    from ..format.textcodec import CODEC

    try:
        with open(ini_path, encoding=CODEC, errors="replace") as fh:
            text = fh.read()
    except OSError:
        return None
    # section headers only on their own line: a comment may name [CtEdit]
    section = None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            section = s[1:-1].strip().lower()
            continue
        if section == "ctedit":
            m = _USER_RE.match(line)
            if m:
                path = m.group(1).strip().strip('"')
                return path or None
    return None


def resolve_folder(folder: str, maps: PathMap, mode_name: str = "shared") -> Install:
    """The install of a folder that holds Config and User (a copy, or another computer's
    install through a share): its ini's USER= through the rules, plus the automatic rule
    (the folder above USER= -> ``folder``) when no given rule takes USER= and ``folder`` has
    a folder of its name; else ``folder``\\User."""
    folder = os.path.abspath(folder)
    cand = os.path.join(folder, "Config", "citect.ini")
    ini = cand if os.path.isfile(cand) else None
    raw = _ini_user_raw(ini) if ini else None
    if raw:
        user = normal(raw)
        above = ntpath.dirname(user)
        if (
            not maps.given_rule_takes(user)
            and above
            and above.lower() != normal(folder).lower()
            and os.path.isdir(os.path.join(folder, ntpath.basename(user)))
        ):
            maps = maps.with_rule(PathRule.of(above, folder, automatic=True))
    user_dir = None
    if raw and os.path.isdir(maps.local(raw)):
        user_dir = maps.local(raw)
    if user_dir is None:
        cand = os.path.join(folder, "User")
        user_dir = cand if os.path.isdir(cand) else None
    return Install(mode_name, folder, ini, user_dir, maps)


def resolve_machine(maps: PathMap) -> Install:
    """This computer's own install (the registry's citect.ini, else the newest one), its
    USER= and MASTER.DBF read through ``maps``."""
    ini = _registry_ini()
    user = None
    if ini:
        raw = _ini_user_raw(ini)
        if raw and os.path.isdir(maps.local(raw)):
            user = maps.local(raw)
    if user is None:
        found = []
        for cand in glob.glob(_INI_GLOB):
            raw = _ini_user_raw(cand)
            u = maps.local(raw) if raw else None
            if u and os.path.isdir(u):
                try:
                    mtime = os.path.getmtime(cand)
                except OSError:
                    mtime = 0
                found.append((mtime, u))
        if found:
            found.sort(reverse=True)  # the newest config wins
            user = found[0][1]
    if not ini and user:
        cand = os.path.join(os.path.dirname(user), "Config", "citect.ini")
        ini = cand if os.path.isfile(cand) else None
    folder = os.path.dirname(os.path.dirname(ini)) if ini else (os.path.dirname(user) if user else None)
    return Install("real", folder, ini, user, maps)


_CURRENT: Dict[tuple, Install] = {}
_CURRENT_LOCK = threading.Lock()


def _stamp(path: Optional[str]) -> tuple:
    if not path:
        return ()
    try:
        st = os.stat(path)
        return (path, st.st_mtime_ns, st.st_size)
    except OSError:
        return (path, None)


def current() -> Install:
    """The install of this process (:func:`mode`): read again when the environment or its
    citect.ini changes."""
    m = mode()
    maps = path_maps()
    if m == "none":
        return Install("none", None, None, None, maps)
    if m in ("fake", "shared"):
        folder = _fake_root() if m == "fake" else share_root() or ""
        key = (m, folder, maps.text(), _stamp(os.path.join(folder, "Config", "citect.ini")))
    else:
        reg = _registry_ini()
        if not reg:
            return resolve_machine(maps)  # (the newest-config fall back: not kept)
        key = (m, "", maps.text(), _stamp(reg))
    with _CURRENT_LOCK:
        hit = _CURRENT.get(key)
    if hit is not None:
        return hit
    inst = resolve_folder(folder, maps, m) if m in ("fake", "shared") else resolve_machine(maps)
    with _CURRENT_LOCK:
        _CURRENT.clear()
        _CURRENT[key] = inst
    return inst


def map_path(path: str) -> str:
    """One path an install's file names, as this computer reaches it (:meth:`Install.local`)."""
    return current().local(path)


def _registry_ini() -> Optional[str]:
    """The real active install's citect.ini from the registry (``DefaultINIPath`` under
    ``HKLM\\SOFTWARE\\[WOW6432Node\\]Citect\\SCADA Installs\\<ver>``), or None."""
    try:
        import winreg
    except ImportError:
        return None
    for base in _REG_KEYS:
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base)
        except OSError:
            continue
        try:
            n = winreg.QueryInfoKey(key)[0]
            for i in range(n):
                ver = winreg.EnumKey(key, i)
                try:
                    sub = winreg.OpenKey(key, ver)
                    path, _t = winreg.QueryValueEx(sub, "DefaultINIPath")
                    winreg.CloseKey(sub)
                    if path and os.path.isfile(path):
                        return path
                except OSError:
                    continue
        finally:
            winreg.CloseKey(key)
    return None


def registry_ini() -> Optional[str]:
    """The citect.ini the install itself names as active: the registry's in the real mode,
    ``<folder>\\Config\\citect.ini`` of a fake or shared install, None with no install."""
    m = mode()
    if m == "none":
        return None
    if m in ("fake", "shared"):
        return current().ini
    return _registry_ini()


def candidate_inis() -> List[str]:
    """Every citect.ini that may be the active one when the registry names none (the real
    installs' Config folders; the fake or shared install's own; none)."""
    m = mode()
    if m == "none":
        return []
    if m in ("fake", "shared"):
        p = registry_ini()
        return [p] if p else []
    return glob.glob(_INI_GLOB)


def ini_user(ini_path: str) -> Optional[str]:
    """The ``[CtEdit] USER=`` folder of one citect.ini, through the path mappings, or None."""
    raw = _ini_user_raw(ini_path)
    return current().local(raw) if raw else None


def user_dir() -> Optional[str]:
    """The active install's User folder, or None."""
    return current().user_dir


def active_ini() -> Optional[str]:
    """The active install's citect.ini (the one :func:`registry_ini` names, else the Config
    folder next to the User folder), or None."""
    ini = current().ini
    return ini if ini and os.path.isfile(ini) else None


def root() -> Optional[str]:
    """The install's data folder (the one holding Config and User), or None."""
    return current().folder


def bin_dirs() -> List[str]:
    """The Plant SCADA / Citect Bin folders, oldest first by name (CTG_SCADA_BIN: that one
    only; a fake install: its Bin folder when it has one)."""
    env = os.environ.get("CTG_SCADA_BIN")
    if env:
        return [env]
    m = mode()
    if m == "none":
        return []
    if m == "fake":
        b = os.path.join(_fake_root(), "Bin")
        return [b] if os.path.isdir(b) else []
    # real and shared: this machine's own Bin folders (a share holds no Bin)
    out: List[str] = []
    for pat in _BIN_GLOBS:
        out.extend(sorted(p for p in glob.glob(pat) if os.path.isdir(p)))
    return out


def bin_dir() -> Optional[str]:
    """THE Bin folder (the compiler's, the runtime's): CTG_SCADA_BIN, a fake install's, else
    the newest of the first product family installed; None when there is none."""
    env = os.environ.get("CTG_SCADA_BIN")
    if env:
        return env
    m = mode()
    if m in ("fake", "none"):
        dirs = bin_dirs()
        return dirs[-1] if dirs else None
    for pat in _BIN_GLOBS:
        hits = [p for p in glob.glob(pat) if os.path.isdir(p)]
        if hits:
            return sorted(hits)[-1]
    return None


def bin_dirs_newest_first() -> List[str]:
    """The Bin folders to search, best first: CTG_SCADA_BIN first when set; then, in the
    real mode, every install by product family (the family order of :func:`bin_dir`, so
    AVEVA Plant SCADA before Citect SCADA) and the newest first within each family. In
    the real mode CTG_SCADA_BIN does not hide the installs: they stay the fall back."""
    env = os.environ.get("CTG_SCADA_BIN")
    out: List[str] = [env] if env else []
    if mode() in ("fake", "none"):
        return out or list(reversed(bin_dirs()))
    for pat in _BIN_GLOBS:
        out += [p for p in sorted(glob.glob(pat), reverse=True) if os.path.isdir(p) and p not in out]
    return out


def tool_dirs() -> List[str]:
    """The folders a Tools menu program is looked for in (each one level down too): the Bin
    folders, best first (:func:`bin_dirs_newest_first`), and in the real mode the 64-bit
    install's."""
    out = bin_dirs_newest_first()
    if mode() in ("real", "shared"):
        out += [d for d in _TOOL_DIRS if d not in out]
    return out


def docs_dir() -> Optional[str]:
    """The install's help pages folder (CTG_AVEVA_HELP wins; a fake install's Docs), or
    None with no install."""
    env = os.environ.get("CTG_AVEVA_HELP")
    if env:
        return env
    m = mode()
    if m == "none":
        return None
    if m == "fake":
        return os.path.join(_fake_root(), "Docs")
    return _DOCS


def zlib_dll() -> Optional[str]:
    """The install's classic zlib (``Bin\\Bin (x64)\\zlib.dll``: the deflate CtDraw's .ctF
    files are written with), best install first (:func:`bin_dirs_newest_first`), or None."""
    for b in bin_dirs_newest_first():
        p = os.path.join(b, "Bin (x64)", "zlib.dll")
        if os.path.isfile(p):
            return p
    return None


def func0_dbf() -> Optional[str]:
    """FUNC0.DBF of the Bin folders (best first: :func:`bin_dirs_newest_first`), or None."""
    for b in bin_dirs_newest_first():
        for name in ("FUNC0.DBF", "func0.dbf"):
            p = os.path.join(b, name)
            if os.path.isfile(p):
                return p
    return None


from . import caches as _caches  # noqa: E402

_caches.register("install.current", _CURRENT, clear=lambda: _clear_current(), on=("refresh", "tests"))


def _clear_current() -> None:
    with _CURRENT_LOCK:
        _CURRENT.clear()
