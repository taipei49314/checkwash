"""Read same-package return signatures from bounded, side-correct Go source snapshots."""

from __future__ import annotations

from collections import defaultdict
from functools import cache

from checkwash.change import EngineError
from checkwash.frontends.go.integers import WIDTHS
from checkwash.frontends.go.tokens import MAX_BYTES, ScanGap, Tokens, filename_requires_target, string_value


_SCALARS = frozenset("""
    bool string byte rune int int8 int16 int32 int64 uint uint8 uint16 uint32 uint64 uintptr
    float32 float64 complex64 complex128
""".split())
_MAX_FILES = 32
_MAX_PACKAGE_BYTES = 1_048_576


def _declarations(path: str, data: bytes):
    text = data.decode("utf-8-sig")
    if "\x00" in text or "\ufeff" in text:
        raise ScanGap("invalid Go source character")
    tokens = Tokens(text)
    words = tokens.words
    rows = tokens.parts(0, len(words), ";")
    if next(rows, None) != (0, 2) or words[0] != "package" or not words[1].isidentifier():
        raise ScanGap("unreadable Go package")
    conditional = tokens.build_constrained or filename_requires_target(path)
    bindings = {}
    imports = set()
    for start, end in rows:
        kind = words[start]
        if kind == "func":
            name = words[start + 1] if start + 1 < end else ""
            if name == "(":  # Method names are outside the package block.
                continue
            result = None
            if words[start + 2:start + 4] == ["(", ")"] and words[end - 1] == "}":
                result_start = start + 4
                if ((words[result_start] in {"error", "float64"} or words[result_start] in WIDTHS)
                        and words[result_start + 1] == "{"):
                    result = words[result_start]
                elif (words[result_start] == "*" and words[result_start + 1] in _SCALARS
                      and words[result_start + 2] == "{"):
                    result = "*" + words[result_start + 1]
            bindings[name] = result if name not in bindings else None
        elif kind in {"var", "type", "const", "import"} and end - start >= 2:
            if words[start + 1] == "(":
                specs = tokens.parts(start + 2, tokens.close[start + 1], ";")
            else:
                specs = [(start + 1, end)]
            for first, last in specs:
                if kind == "import":
                    import_path = string_value(words[last - 1])
                    conditional |= import_path == "C"
                    if import_path:
                        imports.add(words[first] if last - first > 1 else import_path.rsplit("/", 1)[-1])
                    continue
                # Also account for grouped declarations and multi-name var/const specs.
                bindings[words[first]] = None
                while first + 2 < last and words[first + 1] == ",":
                    first += 2
                    bindings[words[first]] = None
        else:
            raise ScanGap("unreadable Go declaration")
    # A target-specific declaration or a file-local import cannot establish
    # that the spelling of a return type denotes the predeclared Go type.
    for name, result in bindings.items():
        if conditional or result and result.lstrip("*") in imports:
            bindings[name] = None
    return words[1], bindings


def package_return_types(changes, list_paths, read):
    """Lazily index a test's directory once, only if a comparison needs type evidence."""
    @cache
    def inventory():
        try:
            paths = list_paths() if list_paths else None
        except (EngineError, OSError):
            return None
        if not isinstance(paths, (tuple, list)) or len(paths) > 200_000:
            return None
        by_dir = defaultdict(set)
        before, after = {}, {}
        unavailable = set()
        opaque = set()

        def record(path):
            directory, _, name = path.rpartition("/")
            if name.endswith(".go") and not name.startswith(("_", ".")):
                by_dir[directory].add(path)

        for path in paths:
            if not isinstance(path, str):
                return None
            if path.endswith("/"):
                opaque.add(path[:-1])
            else:
                record(path)
        for change in changes:
            if change.synthetic:
                continue
            old, new = change.old_path or change.path, change.path
            if not (old.endswith(".go") or new.endswith(".go")):
                continue
            record(old)
            record(new)
            if change.status != "added":
                before[old] = change.before
            if change.status != "deleted":
                after[new] = change.after
            if old != new or change.status == "added":
                before.setdefault(new, None)
            if old != new or change.status == "deleted":
                after.setdefault(old, None)
            if change.unread or change.links:
                unavailable.update(path.rpartition("/")[0] for path in (old, new) if path.endswith(".go"))
        return by_dir, before, after, unavailable, opaque

    @cache
    def directory_types(directory):
        indexed = inventory()
        if indexed is None:
            return {}
        by_dir, before, after, unavailable, opaque = indexed
        ancestor = directory
        while ancestor:
            if ancestor in opaque:
                return {}
            ancestor = ancestor.rpartition("/")[0]
        paths = by_dir.get(directory, ())
        if directory in unavailable or len(paths) > _MAX_FILES:
            return {}
        packages = [{}, {}]
        names = [defaultdict(dict), defaultdict(dict)]
        total = 0
        for path in sorted(paths):
            if path in before and path in after:
                old, new = before[path], after[path]
            else:
                old = new = read(path)
                if not isinstance(old, bytes):
                    return {}  # A listed, unchanged source could not be read.
            previous = None
            for side, data in enumerate((old, new)):
                if data is None:
                    continue
                if side == 0 or data != old:
                    total += len(data)
                    if len(data) > MAX_BYTES or total > _MAX_PACKAGE_BYTES:
                        return {}
                    previous = _declarations(path, data)
                package, bindings = previous
                packages[side][path] = package
                table = names[side][package]
                for name, result in bindings.items():
                    table[name] = result if name not in table else None
        common = {}
        for package in names[0].keys() & names[1].keys():
            old, new = names[0][package], names[1][package]
            if "nil" in old or "nil" in new:
                continue
            common[package] = {
                name: result for name, result in old.items()
                if result and new.get(name) == result
                and result.lstrip("*") not in old and result.lstrip("*") not in new
            }
        return {path: common[package] for path, package in packages[0].items()
                if package in common and packages[1].get(path) == package}

    def lookup(path):
        if list_paths is None or read is None:
            return {}
        try:
            return directory_types(path.rpartition("/")[0]).get(path, {})
        except (EngineError, OSError, UnicodeError, ScanGap):
            # Optional context missing: the frontend retains its comparison gap.
            return {}

    return lookup
