"""Edit dBASE III tables and NDX indexes in place, the way the Project Editor does."""

from __future__ import annotations

import datetime as _dt
import io
import os
import struct
from typing import Dict, Iterator, List, NamedTuple, Optional, Sequence, Tuple

from .textcodec import CODEC, UnencodableTextError, encode_field, truncate


def _today() -> _dt.date:
    """A header's last-update date: today (infra/identity: CTG_FIXED_IDENTITY fixes it)."""
    from ..infra import identity

    return identity.today()


PAGE_SIZE = 512
EOF_MARK = b"\x1a"


def _ascii_same() -> bool:
    """The code page stores every ASCII character as its ASCII byte (Dbf.encode_many encodes
    an ASCII value with the C codec then)."""
    try:
        return all(chr(c).encode(CODEC) == bytes([c]) for c in range(0x80))
    except Exception:  # noqa: BLE001  # swallow-ok: a probe; every value takes the codec then
        return False


_ASCII_SAME = _ascii_same()
#: (for the readers of other modules: the page model's field widths)
ASCII_SAME = _ASCII_SAME


class Dbf:
    """A DBF opened for in-place update (``mode='r+b'``) or reading."""

    def __init__(self, path: str, writable: bool = True, fh=None):
        from . import journal

        self.path = path
        # (``fh``: a table in memory)
        self.fh = fh or (journal.open_patch(path) if writable else open(path, "rb"))
        hdr = self.fh.read(32)
        if len(hdr) < 32:
            self.fh.close()
            raise ValueError("%s: not a DBF" % path)
        self.version = hdr[0]
        self.nrec, self.hlen, self.rlen = struct.unpack_from("<IHH", hdr, 4)
        self.fh.seek(32)
        desc = self.fh.read(self.hlen - 32)
        self.fields: List[Tuple[str, int, int]] = []  # (name, offset in record, length)
        pos = 1
        for o in range(0, len(desc) - 31, 32):
            if desc[o] == 0x0D:
                break
            name = desc[o : o + 11].split(b"\0")[0].decode(CODEC)
            ln = desc[o + 16]
            self.fields.append((name, pos, ln))
            pos += ln
        self.fmap = {n.upper(): (o, ln) for n, o, ln in self.fields}
        # name -> [(field index, offset, length)]: an encode walks the row's keys, not every
        # field (a page's register encodes a few keys into 60-field rows)
        self._by_name: Dict[str, List[Tuple[int, int, int]]] = {}
        for i, (n, o, ln) in enumerate(self.fields):
            self._by_name.setdefault(n.upper(), []).append((i, o, ln))
        self.writable = writable

    def close(self, ok: bool = True) -> None:
        """``ok`` False (a ``with`` block that raised): outside a journal
        transaction, this file's writes are rolled back."""
        if self.writable:
            self.fh.close(ok)
        else:
            self.fh.close()

    def __enter__(self):
        return self

    def __exit__(self, et, *exc):
        self.close(ok=et is None)

    # ---------------------------------------------------------------- records
    def _off(self, i: int) -> int:
        return self.hlen + i * self.rlen

    def read(self, i: int) -> bytes:
        self.fh.seek(self._off(i))
        return self.fh.read(self.rlen)

    def field(self, rec: bytes, name: str) -> str:
        """The field's value: its bytes less the space padding (a trailing tab or no-break
        space is part of the value, as the index keys built from it are)."""
        o, ln = self.fmap[name.upper()]
        return rec[o : o + ln].rstrip(b" ").decode(CODEC)

    def decode(self, rec: bytes) -> Dict[str, str]:
        """Every field's value (:meth:`field`)."""
        return {n: rec[o : o + ln].rstrip(b" ").decode(CODEC) for n, o, ln in self.fields}

    def encode(self, row: Dict[str, str], flag: bytes = b" ") -> bytes:
        """A record of ``row``'s values; ``UnencodableTextError`` when a value
        holds a character the code page cannot store (nothing is written)."""
        out = bytearray(b" " * self.rlen)
        out[0:1] = flag
        up = {k.upper(): v for k, v in row.items()}
        hits = []
        for k, v in up.items():
            if v:
                hits.extend((i, o, ln, v) for i, o, ln in self._by_name.get(k, ()))
        hits.sort(key=lambda t: t[0])  # (in field order: the first bad one is named)
        for i, o, ln, v in hits:
            try:
                raw = str(v).encode(CODEC)
            except UnicodeEncodeError:
                # (the message names the field: built only when it is needed -- a page's
                # register encodes thousands of fields)
                raw = encode_field(v, "the %s field of %s" % (self.fields[i][0], os.path.basename(self.path)))
            b = truncate(raw, ln)
            out[o : o + len(b)] = b
        return bytes(out)

    def encode_many(self, rows: Sequence[Dict[str, str]], flag: bytes = b" ") -> List[bytes]:
        """``[self.encode(r, flag) for r in rows]``: the same records and the same error.
        The fields a row's keys fill are worked out once per key list (the rows of one
        table share a few), and an ASCII value goes through the C codec."""
        blank = bytearray(b" " * self.rlen)
        blank[0:1] = flag
        plans: Dict[tuple, list] = {}
        out: List[bytes] = []
        for row in rows:
            keys = tuple(row)
            plan = plans.get(keys)
            if plan is None:
                last: Dict[str, str] = {}
                for k in keys:
                    last[k.upper()] = k  # (encode: the last key of a name wins)
                plan = sorted(
                    ((i, o, ln, k) for up, k in last.items() for i, o, ln in self._by_name.get(up, ())),
                    key=lambda t: t[0],
                )
                plans[keys] = plan
            rec = bytearray(blank)
            for i, o, ln, k in plan:
                v = row[k]
                if not v:
                    continue
                s = str(v)
                if _ASCII_SAME and s.isascii():
                    raw = s.encode("ascii")
                else:
                    try:
                        raw = s.encode(CODEC)
                    except UnicodeEncodeError:
                        raw = encode_field(
                            v, "the %s field of %s" % (self.fields[i][0], os.path.basename(self.path))
                        )
                b = raw if len(raw) <= ln else truncate(raw, ln)
                rec[o : o + len(b)] = b
            out.append(bytes(rec))
        return out

    def find(self, name: str, value: str) -> List[Tuple[int, bytes]]:
        """(record index, record bytes) of every record whose field ``name``
        equals ``value`` case-insensitively (deleted ones included). A value
        the code page cannot store is in no record."""
        o, ln = self.fmap[name.upper()]
        try:
            want = truncate(value.encode(CODEC), ln).lower().ljust(ln)
        except UnicodeEncodeError:
            return []
        rl = self.rlen
        out = []
        per = max(1, (4 << 20) // rl)  # ~4 MB of records per read
        i = 0
        while i < self.nrec:
            k = min(per, self.nrec - i)
            self.fh.seek(self._off(i))
            buf = self.fh.read(k * rl)
            for j in range(len(buf) // rl):
                base = j * rl
                if buf[base + o : base + o + ln].lower() == want:
                    out.append((i + j, buf[base : base + rl]))
            if len(buf) < k * rl:
                break
            i += k
        return out

    def column(self, name: str) -> Iterator[Tuple[bytes, bytes]]:
        """(delete flag, raw bytes of field ``name``) of every record, in order."""
        o, ln = self.fmap[name.upper()]
        row = struct.Struct("c%dx%ds%dx" % (o - 1, ln, self.rlen - o - ln))
        per = max(1, (4 << 20) // self.rlen)
        i = 0
        while i < self.nrec:
            self.fh.seek(self._off(i))
            buf = self.fh.read(min(per, self.nrec - i) * self.rlen)
            n = len(buf) // self.rlen
            if not n:
                break  # (cut short)
            yield from row.iter_unpack(buf[: n * self.rlen])
            i += n

    def write(self, i: int, rec: bytes) -> None:
        assert len(rec) == self.rlen
        self.fh.seek(self._off(i))
        self.fh.write(rec)

    def set_field(self, i: int, name: str, value: str) -> None:
        """Write field ``name`` of record ``i``, its other bytes as they are."""
        o, ln = self.fmap[name.upper()]
        raw = encode_field(value, "the %s field of %s" % (name, os.path.basename(self.path)))
        self.fh.seek(self._off(i) + o)
        self.fh.write(truncate(raw, ln).ljust(ln))

    def delete(self, i: int) -> None:
        self.fh.seek(self._off(i))
        self.fh.write(b"*")

    def append(self, recs: Sequence[bytes]) -> int:
        """Append records; returns the index of the first. Keeps the 0x1A
        terminator and the header count."""
        first = self.nrec
        if not recs:
            return first
        self.fh.seek(self._off(first))
        self.fh.write(b"".join(recs) + EOF_MARK)
        self.nrec += len(recs)
        self.fh.seek(4)
        self.fh.write(struct.pack("<I", self.nrec))
        return first

    def touch(self, when: Optional[_dt.date] = None) -> None:
        """The header's last-update date (YY since 1900, MM, DD)."""
        d = when or _today()
        self.fh.seek(1)
        self.fh.write(bytes((d.year - 1900, d.month, d.day)))

    def flush(self) -> None:
        self.fh.flush()


def _kcmp(a: Tuple[bytes, int], b: Tuple[bytes, int], case: bool = False) -> int:
    """The index's key order: bytes with ASCII letters without case, or with ``case``
    plain bytes (the index's case flag, 0x800 at its creation)."""
    ka, kb = (a[0], b[0]) if case else (a[0].lower(), b[0].lower())
    if ka != kb:
        return -1 if ka < kb else 1
    return (a[1] > b[1]) - (a[1] < b[1])


def _ndx_header(expr: str, klen: int) -> bytes:
    """The header page of a new index on the char field ``expr`` (the Project Editor's own
    layout: entry = 8 + key rounded up to 4, (512 - 8) // entry keys a node, root = page 1)."""
    esize = 8 + ((klen + 3) & ~3)
    h = bytearray(PAGE_SIZE)
    struct.pack_into("<IIIHHHH", h, 0, 1, 2, 0, klen, (PAGE_SIZE - 8) // esize, 0, esize)
    e = expr.encode(CODEC)
    h[24 : 24 + len(e)] = e
    return bytes(h)


def create_ndx(path: str, expr: str, klen: int) -> None:
    """A new, empty index on the char field ``expr`` (an empty leaf for its root)."""
    with open(path, "wb") as fh:
        fh.write(_ndx_header(expr, klen) + bytes(PAGE_SIZE))


class Ndx:
    """A dBASE III index opened for insertion (``writable=False``: for lookups
    only, a plain read handle -- no write access needed, nothing journaled)."""

    #: keys compare with case (see __init__)
    case = False

    def __init__(self, path: str, writable: bool = True, case: bool = False, fh=None):
        from . import journal

        self.path = path
        self.writable = writable
        #: keys compare with case (the index was made with the case flag
        #: 0x800: pglang under [LANGUAGE] CaseSensitive)
        self.case = case
        # (``fh``: an index being built in memory, index_bytes)
        self.fh = fh or (journal.open_patch(path) if writable else open(path, "rb"))
        h = self.fh.read(PAGE_SIZE)
        if len(h) < 24:
            self.fh.close()
            raise ValueError("%s: not an NDX (%d bytes)" % (path, len(h)))
        self.root, self.npages = struct.unpack_from("<II", h, 0)
        self.klen, self.kpn, self.ktype, self.esize = struct.unpack_from("<HHHH", h, 12)
        self.unique = h[23]
        self.expr = h[24 : 24 + 220].split(b"\0")[0].decode(CODEC).strip()
        #: insert_many's pages in memory ({page: (entries, last)}) and the ones it changed
        self._cache: Optional[dict] = None
        self._dirty: set = set()
        if not self.klen or not self.esize or self.kpn < 2:
            self.fh.close()
            raise ValueError("%s: unsupported NDX" % path)

    def close(self, ok: bool = True) -> None:
        if self.writable:
            self.fh.close(ok)
        else:
            self.fh.close()

    def __enter__(self):
        return self

    def __exit__(self, et, *exc):
        self.close(ok=et is None)

    def reload(self) -> None:
        """Read the root and the page count again (:func:`rebuild_ndx` wrote the file)."""
        self.fh.seek(0)
        self.root, self.npages = struct.unpack("<II", self.fh.read(8))

    # ---------------------------------------------------------------- nodes
    def _read(self, pg: int):
        if self._cache is not None and pg in self._cache:
            ents, last = self._cache[pg]
            return list(ents), last
        ents, last = self._read_disk(pg)
        if self._cache is not None:
            self._cache[pg] = (list(ents), last)
        return ents, last

    def _read_disk(self, pg: int):
        self.fh.seek(pg * PAGE_SIZE)
        b = self.fh.read(PAGE_SIZE)
        n = struct.unpack_from("<I", b, 0)[0]
        ents = []
        for i in range(n):
            o = 4 + i * self.esize
            child, rec = struct.unpack_from("<II", b, o)
            ents.append((child, rec, b[o + 8 : o + 8 + self.klen]))
        last = struct.unpack_from("<I", b, 4 + n * self.esize)[0] if 8 + n * self.esize <= PAGE_SIZE else 0
        return ents, last

    def _write(self, pg: int, ents, last: int) -> None:
        if self._cache is not None:
            self._cache[pg] = (list(ents), last)
            self._dirty.add(pg)
            return
        self._write_disk(pg, ents, last)

    def _write_disk(self, pg: int, ents, last: int) -> None:
        b = bytearray(PAGE_SIZE)
        struct.pack_into("<I", b, 0, len(ents))
        for i, (child, rec, key) in enumerate(ents):
            o = 4 + i * self.esize
            struct.pack_into("<II", b, o, child, rec)
            b[o + 8 : o + 8 + self.klen] = key
        if 8 + len(ents) * self.esize <= PAGE_SIZE:
            struct.pack_into("<I", b, 4 + len(ents) * self.esize, last)
        self.fh.seek(pg * PAGE_SIZE)
        self.fh.write(bytes(b))

    def _alloc(self) -> int:
        pg = self.npages
        self.npages += 1
        if self._cache is not None:
            self._cache[pg] = ([], 0)
            self._dirty.add(pg)
            return pg
        self.fh.seek(pg * PAGE_SIZE)
        self.fh.write(bytes(PAGE_SIZE))
        return pg

    def _is_leaf(self, ents, last) -> bool:
        return last == 0 and all(c == 0 for c, _r, _k in ents)

    def key_bytes(self, value: str) -> bytes:
        """The key ``value`` is stored under (``UnencodableTextError`` when
        the code page cannot store it)."""
        return truncate(
            encode_field(value, "the %s index %s" % (self.expr or "key", os.path.basename(self.path))),
            self.klen,
        ).ljust(self.klen)

    # ---------------------------------------------------------------- insert
    def insert(self, value: str, recno: int) -> None:
        """Insert (key, 1-based record number)."""
        key = self.key_bytes(value)
        split = self._ins(self.root, key, recno)
        if split is not None:
            lpg, lkey, lrec = split
            new_root = self._alloc()
            self._write(new_root, [(lpg, lrec, lkey)], self.root)
            self.root = new_root
        self._header()

    def insert_many(self, items) -> None:
        """Insert every (value, 1-based record number) of ``items``, in order: the same
        tree as one insert() each, its pages kept in memory and each written once."""
        items = list(items)
        if not items:
            return
        keys = [(self.key_bytes(v), r) for v, r in items]  # (a bad key fails before a write)
        self._cache, self._dirty = {}, set()
        root0, npages0 = self.root, self.npages
        try:
            for key, rec in keys:
                split = self._ins(self.root, key, rec)
                if split is not None:
                    lpg, lkey, lrec = split
                    new_root = self._alloc()
                    self._write(new_root, [(lpg, lrec, lkey)], self.root)
                    self.root = new_root
            cache, dirty = self._cache, self._dirty
        except BaseException:
            self.root, self.npages = root0, npages0  # (nothing was written)
            raise
        finally:
            self._cache, self._dirty = None, set()
        for pg in sorted(dirty):
            self._write_disk(pg, *cache[pg])
        self._header()

    def _ins(self, pg: int, key: bytes, rec: int):
        ents, last = self._read(pg)
        if self._is_leaf(ents, last) or (not ents and last == 0):
            i = 0
            while i < len(ents) and _kcmp((ents[i][2], ents[i][1]), (key, rec), self.case) <= 0:
                i += 1
            ents.insert(i, (0, rec, key))
            if len(ents) <= self.kpn:
                self._write(pg, ents, 0)
                return None
            mid = (len(ents) + 1) // 2
            left, right = ents[:mid], ents[mid:]
            lpg = self._alloc()
            self._write(lpg, left, 0)
            self._write(pg, right, 0)
            return lpg, left[-1][2], left[-1][1]
        # interior: the first child whose max >= the new key
        i = 0
        while i < len(ents) and _kcmp((ents[i][2], ents[i][1]), (key, rec), self.case) < 0:
            i += 1
        child = ents[i][0] if i < len(ents) else last
        split = self._ins(child, key, rec)
        if split is None:
            return None
        lpg, lkey, lrec = split
        ents.insert(i, (lpg, lrec, lkey))
        if len(ents) <= self.kpn:
            self._write(pg, ents, last)
            return None
        mid = (len(ents) + 1) // 2
        # left keeps entries [0, mid-1) with entry mid-1's child as its trailing child
        lents = ents[: mid - 1]
        llast = ents[mid - 1][0]
        sep = ents[mid - 1]
        rents = ents[mid:]
        lpg2 = self._alloc()
        self._write(lpg2, lents, llast)
        self._write(pg, rents, last)
        return lpg2, sep[2], sep[1]

    def _header(self) -> None:
        self.fh.seek(0)
        self.fh.write(struct.pack("<II", self.root, self.npages))

    # ---------------------------------------------------------------- read
    def find(self, value: str) -> List[int]:
        """Record numbers (1-based) whose key equals ``value`` case-insensitively (with
        case for an index made with the case flag), in index order; only the subtrees whose
        key range can hold it are read."""
        fold = (lambda b: b) if self.case else (lambda b: b.lower())
        try:
            key = fold(self.key_bytes(value))
        except UnencodableTextError:
            return []  # no key can hold it
        out: List[int] = []

        def walk(pg):
            ents, last = self._read(pg)
            if self._is_leaf(ents, last):
                out.extend(r for _c, r, k in ents if fold(k) == key)
                return
            for c, _r, k in ents:
                kl = fold(k)
                if kl >= key:
                    walk(c)
                    if kl > key:
                        return
            if last:
                walk(last)

        walk(self.root)
        return out

    def empty(self) -> bool:
        """The index holds no key at all."""
        return self._read(self.root) == ([], 0)

    def entries(self) -> List[Tuple[bytes, int]]:
        """All (key, record number) in index order."""
        out: List[Tuple[bytes, int]] = []

        def walk(pg):
            ents, last = self._read(pg)
            if self._is_leaf(ents, last):
                out.extend((k, r) for _c, r, k in ents)
                return
            for c, _r, _k in ents:
                walk(c)
            if last:
                walk(last)

        walk(self.root)
        return out

    def unindexed(self, count: int) -> List[int]:
        """The records (1-based) of a table of ``count`` that no entry names."""
        self.fh.seek(0)
        data = self.fh.read()
        entry = struct.Struct("<II%dx" % (self.esize - 8))
        left = set(range(1, count + 1))
        pages = [self.root]
        for _n in range(len(data) // PAGE_SIZE):  # (no more, whatever its pages point at)
            if not pages:
                break
            at = pages.pop() * PAGE_SIZE + 4
            end = at + struct.unpack_from("<I", data, at - 4)[0] * self.esize
            rows = list(entry.iter_unpack(data[at:end]))
            below = [c for c, _r in rows if c]
            last = struct.unpack_from("<I", data, end)[0] if end + 4 <= at - 4 + PAGE_SIZE else 0
            if below or last:
                pages += below + ([last] if last else [])
            else:
                left.difference_update(r for _c, r in rows)
        return sorted(left)

    def flush(self) -> None:
        self.fh.flush()


# ------------------------------------------------------------------------------- pack
def index_order(table: Dbf, path: str, case: bool = False) -> Optional[bool]:
    """How the index ``path`` of ``table`` orders its keys (True: with case), None when it
    does not match the table. It matches when every live record is in it once under its own
    key and nothing else is; a deleted record may be missing (a reindex leaves it out).
    ``case``: the order to name when the keys fit both."""
    try:
        with Ndx(path, writable=False, case=case) as nx:
            if nx.expr.upper() not in table.fmap:
                return None
            entries = nx.entries()
            klen, expr = nx.klen, nx.expr
    except ValueError, struct.error, RecursionError:
        return None  # (cut short, or its pages point nowhere or in a circle)
    fold = (lambda k: k) if case else bytes.lower
    keys = {r: fold(k) for k, r in entries}
    if len(keys) != len(entries):
        return None
    found = 0
    for r, (flag, raw) in enumerate(table.column(expr), 1):
        got = keys.get(r)
        if got is None:
            if flag != b"*":
                return None
        elif got != fold(raw[:klen].ljust(klen)):
            return None
        else:
            found += 1
    if found != len(entries):
        return None

    def ordered(f) -> bool:
        ks = [f(k) for k, _r in entries]
        return all(a <= b for a, b in zip(ks, ks[1:]))

    for want in (case, not case):
        if ordered((lambda k: k) if want else bytes.lower):
            return want
    return None


def index_bytes(header: bytes, items, case: bool = False) -> bytes:
    """A new index with the expression, key length and unique flag of the index whose first
    page is ``header``, holding ``items`` (value, 1-based record number)."""
    klen = struct.unpack_from("<H", header, 12)[0]
    expr = header[24 : 24 + 220].split(b"\0")[0].decode(CODEC).strip()
    page = bytearray(_ndx_header(expr, klen))
    page[23:24] = header[23:24]
    buf = io.BytesIO(bytes(page) + bytes(PAGE_SIZE))
    Ndx("", case=case, fh=buf).insert_many(items)
    return buf.getvalue()


def _index_of(table: Dbf, path: str, case: bool) -> bytes:
    """The index at ``path`` built again from every record of ``table`` (deleted ones too,
    as an index holds them)."""
    with open(path, "rb") as fh:
        header = fh.read(PAGE_SIZE)
    expr = header[24 : 24 + 220].split(b"\0")[0].decode(CODEC).strip()
    if expr.upper() not in table.fmap:
        raise ValueError("its index is on %s, which is no column of the table" % (expr or "nothing"))
    keys = (raw.rstrip(b" ").decode(CODEC) for _flag, raw in table.column(expr))
    return index_bytes(header, ((k, r) for r, k in enumerate(keys, 1)), case)


class Packed(NamedTuple):
    """What :func:`pack_table` did."""

    removed: int  # deleted records removed
    reindexed: bool  # an index that did not match its table was built again


def pack_table(
    path: str,
    indexes: Sequence[str] = (),
    when: Optional[_dt.date] = None,
    case: bool = False,
    keep_records: bool = False,
) -> Packed:
    """Remove the deleted records of a DBF (``keep_records``: none, every record keeps its
    number) and build its indexes again; also an index that does not match its table. The
    table and its indexes change together or not at all."""
    from . import journal
    from .fileio import file_stamp

    stamps = {p: file_stamp(p) for p in (path, *indexes)}
    with journal.transaction("pack %s" % os.path.basename(path)) as txn:
        ready: List[Tuple[str, str]] = []

        def scratch(target: str) -> str:
            ready.append((txn.scratch(target + ".pack"), target))
            return ready[-1][0]

        with Dbf(path, writable=False) as table:
            orders = {p: index_order(table, p, case) for p in indexes}
            flags = [f for f, _raw in table.column(table.fields[0][0])] if table.fields else []
            removed = 0 if keep_records else flags.count(b"*")
            if not removed and None not in orders.values():
                return Packed(0, False)
            source = _write_packed(table, scratch(path), len(flags) - removed, when) if removed else path
            del flags
        with Dbf(source, writable=False) as table:
            for p, order in orders.items():
                if removed or order is None:
                    data = _index_of(table, p, case if order is None else order)
                    with open(scratch(p), "wb") as out:
                        _finish_file(out, data)
        for p, was in stamps.items():
            if file_stamp(p) != was:
                raise ValueError("another program wrote %s meanwhile" % os.path.basename(p))
        for new, target in ready:
            txn.replace(new, target)
    return Packed(removed, None in orders.values())


def replace_table(path: str, data: bytes, indexes: Sequence[str] = (), case: bool = False) -> None:
    """Put the table ``data`` in the place of ``path`` (or where there is none) with its
    ``indexes`` built again from it: all of them or nothing."""
    from . import journal

    with journal.transaction("replace %s" % os.path.basename(path)) as txn:
        ready = [(txn.scratch(path + ".new"), path)]
        with open(ready[0][0], "wb") as out:
            _finish_file(out, data)
        with Dbf(ready[0][0], writable=False) as table:
            for p in indexes:
                ready.append((txn.scratch(p + ".new"), p))
                with open(ready[-1][0], "wb") as out:
                    _finish_file(out, _index_of(table, p, case))
        for new, target in ready:
            (txn.replace if os.path.exists(target) else txn.move)(new, target)


def _finish_file(out, data: bytes) -> None:
    """Write the last of a file and put it on the disk before it takes another's place."""
    out.write(data)
    out.flush()
    os.fsync(out.fileno())


def _write_packed(table: Dbf, path: str, kept: int, when: Optional[_dt.date]) -> str:
    """The records of ``table`` that are not deleted, ``kept`` of them, as a table at
    ``path``."""
    table.fh.seek(0)
    head = bytearray(table.fh.read(table.hlen))
    d = when or _today()
    head[1:4] = bytes((d.year - 1900, d.month, d.day))
    struct.pack_into("<I", head, 4, kept)
    rl = table.rlen
    per = max(1, (4 << 20) // rl)
    with open(path, "wb") as out:
        out.write(bytes(head))
        for i in range(0, table.nrec, per):
            table.fh.seek(table._off(i))
            buf = table.fh.read(min(per, table.nrec - i) * rl)
            flags = buf[::rl]
            out.write(b"".join(buf[j * rl : (j + 1) * rl] for j in range(len(buf) // rl) if flags[j] != 0x2A))
        _finish_file(out, EOF_MARK)
    return path


def rebuild_ndx(dbf: "Dbf", ndx_path: str, case: bool = False) -> None:
    """Build index ``ndx_path`` again from the open table ``dbf`` and write it over the old
    one through the journal. A new index with fewer pages than the old keeps the old page
    count, the pages after its last unused."""
    from . import journal

    old_pages = os.path.getsize(ndx_path) // PAGE_SIZE
    data = bytearray(_index_of(dbf, ndx_path, case))
    pages = len(data) // PAGE_SIZE
    if pages < old_pages:
        data += bytes((old_pages - pages) * PAGE_SIZE)
        struct.pack_into("<I", data, 4, old_pages)
    with journal.open_patch(ndx_path) as fh:
        fh.seek(0)
        fh.write(bytes(data))


# --------------------------------------------------------------------------- new tables
def table_bytes(
    fields: Sequence[Tuple[str, int]], rows: Sequence = (), when: Optional[_dt.date] = None
) -> bytes:
    """A new dBASE III table of character fields."""
    fields = [(str(n), int(w)) for n, w in fields]
    if not fields or len(fields) > 254:
        raise ValueError("a table has 1 to 254 fields")
    desc = bytearray()
    for name, width in fields:
        raw = name.encode("ascii")
        if not 0 < len(raw) <= 10 or not 0 < width <= 254:
            raise ValueError("field %r: names have 1 to 10 letters, widths 1 to 254" % name)
        desc += raw.ljust(11, b"\0") + b"C" + bytes(4) + bytes((width, 0)) + bytes(14)
    hlen = 32 + len(desc) + 1
    rlen = 1 + sum(w for _n, w in fields)
    d = when or _today()
    head = struct.pack("<BBBBIHH20x", 3, d.year - 1900, d.month, d.day, len(rows), hlen, rlen)
    body = bytearray()
    for row in rows:
        if isinstance(row, dict):
            up = {str(k).upper(): v for k, v in row.items()}
            unknown = set(up) - {n.upper() for n, _w in fields}
            if unknown:
                raise ValueError("no such field: %s" % ", ".join(sorted(unknown)))
            vals = [up.get(n.upper(), "") for n, _w in fields]
        else:
            if len(row) > len(fields):
                raise ValueError("a row has %d values, the table has %d fields" % (len(row), len(fields)))
            vals = list(row) + [""] * (len(fields) - len(row))
        body += b" "
        for (name, width), v in zip(fields, vals):
            raw = encode_field("" if v is None else v, "the %s field" % name)
            body += truncate(raw, width).ljust(width, b" ")
    return head + bytes(desc) + b"\x0d" + bytes(body) + EOF_MARK


def create_table(
    path: str,
    fields: Sequence[Tuple[str, int]],
    rows: Sequence = (),
    when: Optional[_dt.date] = None,
    indexes: Sequence[str] = (),
) -> None:
    """Write a new table (:func:`table_bytes`) at ``path``, replacing a file there, and an
    index ``<table>.NDX`` beside it for each field named in ``indexes`` (the Project
    Editor's layout, its keys from the rows; one index per table, so at most one field)."""
    if len(indexes) > 1:
        raise ValueError("one index per table (<table>.NDX)")
    with open(path, "wb") as fh:
        fh.write(table_bytes(fields, rows, when))
    for field in indexes:
        width = dict((str(n).upper(), int(w)) for n, w in fields).get(field.upper())
        if width is None:
            raise ValueError("no such field: %s" % field)
        ndx = os.path.splitext(path)[0] + ".NDX"
        create_ndx(ndx, field.upper(), width)
        with Dbf(path, writable=False) as t:
            data = _index_of(t, ndx, False)
        with open(ndx, "wb") as fh:
            fh.write(data)
