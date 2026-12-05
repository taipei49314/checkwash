"""Compare declared JS runner selectors with tracked path names, without loading a project."""

from __future__ import annotations

import fnmatch
import json
import re
from dataclasses import dataclass
from functools import lru_cache

from checkwash.change import EngineError
from checkwash.frontends.javascript.runners import collects
from checkwash.roles import is_artifact


_JEST = re.compile(r"jest\.config\.(?:[cm]?[jt]s|json)\Z")
_VITEST = re.compile(r"vitest\.config\.[cm]?[jt]s\Z")
_MOCHA = re.compile(r"\.mocharc\.(?:[cm]?js|jsonc?|ya?ml)\Z")
_JS = re.compile(r"\.(?:[cm]?[jt]s|[jt]sx)\Z")
_UNKNOWN = object()
_VALID = re.compile(r"[\w./?*{},@ -]+\Z")
_STRING = r'"[^"\\\r\n]*"' + "|" + r"'[^'\\\r\n]*'"
_TOKEN = re.compile(r"\s+|//[^\r\n]*|/\*[\s\S]*?\*/|" + _STRING
                    + r"|[A-Za-z_$][\w$]*|-?\d+(?:\.\d+)?|[{},:.\[\]();=]")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate config key")
        result[key] = value
    return result


def _json(text):
    def invalid_constant(value):
        raise ValueError(value)

    try:
        data = json.loads(text, object_pairs_hook=_unique, parse_constant=invalid_constant)
        return data if isinstance(data, dict) else _UNKNOWN
    except (ValueError, RecursionError):
        return _UNKNOWN


def _js_object(text, runner, *, jsonc=False):
    """Tokenize only declarative object exports. Reject every unconsumed token."""
    tokens = []
    end = 0
    for match in _TOKEN.finditer(text):
        if match.start() != end or len(tokens) >= 4096:
            return _UNKNOWN
        end = match.end()
        token = match.group()
        if not token.isspace() and not token.startswith(("//", "/*")):
            tokens.append(token)
    if end != len(text):
        return _UNKNOWN
    if not jsonc and tokens[-1:] == [";"]:
        tokens.pop()
    if not jsonc:
        imported = (runner == "vitest" and tokens[:5] == ["import", "{", "defineConfig", "}", "from"]
                    and len(tokens) > 5 and tokens[5][1:-1] == "vitest/config")
        if imported:
            tokens = tokens[6:]
            if tokens[:1] == [";"]:
                tokens = tokens[1:]
        if tokens[:2] == ["export", "default"]:
            tokens = tokens[2:]
        elif tokens[:4] == ["module", ".", "exports", "="]:
            tokens = tokens[4:]
        else:
            return _UNKNOWN
        if imported and tokens[:2] == ["defineConfig", "("] and tokens[-1:] == [")"]:
            tokens = tokens[2:-1]
    result = []
    for index, token in enumerate(tokens):
        following = tokens[index + 1] if index + 1 < len(tokens) else ""
        if token == "," and following in {"}", "]"}:
            if not index or tokens[index - 1] in {"[", "{", ","}:
                return _UNKNOWN
            continue
        if token.startswith(("'", '"')):
            if jsonc and token[0] != '"':
                return _UNKNOWN
            token = json.dumps(token[1:-1])
        elif re.fullmatch(r"[A-Za-z_$][\w$]*", token):
            if not jsonc and following == ":":
                token = json.dumps(token)
            elif token not in {"true", "false", "null"}:
                return _UNKNOWN
        result.append(token)
    return _json(" ".join(result))


def _mocha_yaml(text):
    """Only a top-level spec/ignore map with plain or quoted string list items."""
    result = {}
    key = None
    sequence = False
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = re.fullmatch(r"(spec|ignore):[ \t]*(.*)", line)
        if item:
            key, value = item.groups()
            if key in result:
                return _UNKNOWN
            result[key] = []
            sequence = not value
            if not value:
                continue
        else:
            item = re.fullmatch(r"[ ]*-[ ]+(.+)", line)
            if not sequence or item is None:
                return _UNKNOWN
            value = item[1]
        if value[:1] in {"'", '"'} and value[-1:] == value[:1]:
            value = value[1:-1]
        elif not re.fullmatch(r"[A-Za-z0-9_.@/][\w.?*/{},@ -]*", value):
            return _UNKNOWN
        result[key].append(value)
    return result


def _document(path, runner, data):
    if data is None:
        return {}
    if len(data) > 64_000:
        return _UNKNOWN
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return _UNKNOWN
    if path.endswith((".yaml", ".yml")):
        return _mocha_yaml(text)
    if path.endswith(".json"):
        config = _json(text)
        if config is _UNKNOWN and path == ".mocharc.json":
            return _js_object(text, runner, jsonc=True)
        return config
    return _js_object(text, runner, jsonc=path.endswith(".jsonc"))


def _expand(pattern):
    if pattern.startswith("<rootDir>/"):
        pattern = pattern[10:]
    pattern = pattern.removeprefix("./")
    if (len(pattern) > 256 or not _VALID.fullmatch(pattern)
            or any(p in {"", ".", ".."} or ("**" in p and p != "**") for p in pattern.split("/"))):
        return None
    brace = re.search(r"\{([\w-]+(?:,[\w-]+)+)\}", pattern)
    if brace:
        if any(c in pattern[:brace.start()] + pattern[brace.end():] for c in "{}"):
            return None
        options = brace[1].split(",")
        if len(options) > 16:
            return None
        return [pattern[:brace.start()] + value + pattern[brace.end():] for value in options]
    return None if "{" in pattern or "}" in pattern else [pattern]


def _patterns(value, runner):
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or len(value) > 32:
        return _UNKNOWN
    out = []
    for entry in value:
        if not isinstance(entry, str) or (runner != "jest" and entry.startswith("<rootDir>/")):
            return _UNKNOWN
        if runner == "mocha" and not any(c in entry for c in "*?{") and not _JS.search(entry):
            # Mocha can expand a literal directory argument into files.
            return _UNKNOWN
        expanded = _expand(entry)
        if expanded is None:
            return _UNKNOWN
        out.extend(expanded)
    return tuple(out) if len(out) <= 64 else _UNKNOWN


@dataclass(frozen=True)
class _Selection:
    include: tuple[str, ...] | None = None
    exclude: tuple[str, ...] = ()


def _selection(runner, config):
    keys = {"jest": ("testMatch", None), "vitest": ("include", "exclude"), "mocha": ("spec", "ignore")}
    other = {
        "jest": {"automock", "clearMocks", "restoreMocks", "resetMocks", "testEnvironment",
                 "setupFiles", "setupFilesAfterEnv", "verbose", "collectCoverage"},
        "vitest": {"globals", "clearMocks", "restoreMocks", "setupFiles", "testTimeout"},
        "mocha": {"timeout", "reporter", "color"},
    }
    if not isinstance(config, dict):
        return _UNKNOWN
    if runner == "vitest":
        if set(config) - {"test"}:
            return _UNKNOWN
        config = config.get("test", {})
    inc, exc = keys[runner]
    if not isinstance(config, dict) or set(config) - {inc, exc} - other[runner]:
        return _UNKNOWN
    config = {key: value for key, value in config.items() if key in {inc, exc}}
    if runner != "mocha" and any(not isinstance(value, list) for value in config.values()):
        return _UNKNOWN
    if runner == "jest" and any(not isinstance(p, str) or not p.startswith(("**/", "<rootDir>/"))
                                for p in config.get(inc, [])):
        # Jest matches full paths. Other relative spellings cannot be anchored
        # without the actual runner's configuration and working directory.
        return _UNKNOWN
    include = None if inc not in config else _patterns(config[inc], runner)
    exclude = _patterns(config[exc], runner) if exc in config else ()
    if include is _UNKNOWN or exclude is _UNKNOWN:
        return _UNKNOWN
    return _Selection(include, exclude)


def _matches(pattern, path):
    """Match slash-separated globs. Only a whole ** segment crosses directories."""
    parts = path.split("/")
    positions = {0}
    for part in pattern.split("/"):
        if not positions:
            return False
        if part == "**":
            positions = set(range(min(positions), len(parts) + 1))
        else:
            positions = {i + 1 for i in positions if i < len(parts) and fnmatch.fnmatchcase(parts[i], part)}
    return len(parts) in positions


def _selected(selection, runner, path):
    if selection.include is None:
        included = collects(runner, path)
        if runner == "mocha":
            included = included and path.startswith("test/") and path.count("/") == 1
    else:
        included = any(_matches(pattern, path) for pattern in selection.include)
    return included and not any(_matches(pattern, path) for pattern in selection.exclude)


def _settings_changes_at(name, before_data, after_data, *, include_defaults=False):
    if name == "package.json":
        before = _document(name, "", before_data)
        after = _document(name, "", after_data)
        rows = []
        for runner in ("jest", "mocha"):
            if not any(isinstance(side, dict) and runner in side for side in (before, after)):
                continue
            old, new = [side.get(runner, {}) if isinstance(side, dict) else _UNKNOWN for side in (before, after)]
            try:
                equal = old == new
            except RecursionError:
                equal = False
            if include_defaults or not equal:
                prior, following = _selection(runner, old), _selection(runner, new)
                if include_defaults or prior is _UNKNOWN or prior != following:
                    rows.append((runner, prior, following))
        return rows
    for runner, names in (("jest", _JEST), ("vitest", _VITEST), ("mocha", _MOCHA)):
        if names.fullmatch(name):
            prior, following = (_selection(runner, _document(name, runner, data))
                                for data in (before_data, after_data))
            return [(runner, prior, following)] if include_defaults or prior is _UNKNOWN or prior != following else []
    return []


def settings_changes(change):
    path = change.path.replace("\\", "/")
    old_path = (change.old_path or path).replace("\\", "/")
    directory, _, name = path.rpartition("/")
    if old_path == path:
        return [(path, *row) for row in _settings_changes_at(name, change.before, change.after)]

    # Only the selector at its own snapshot's filename is active. In particular,
    # a regular JSON file contributes no old Jest settings when renamed into use.
    old_directory, _, old_name = old_path.rpartition("/")
    # Default selectors still have a root when the config exists on that side.
    removed = {r: old for r, old, _ in _settings_changes_at(old_name, change.before, None, include_defaults=True)}
    added = {r: new for r, _, new in _settings_changes_at(name, None, change.after, include_defaults=True)}
    rows = []
    for runner in sorted(removed.keys() | added.keys()):
        if runner in removed and runner in added and old_directory != directory:
            rows.append((path, runner, _UNKNOWN, _UNKNOWN))
            continue
        old, new = removed.get(runner, _Selection()), added.get(runner, _Selection())
        if old is _UNKNOWN or old != new:
            rows.append((path if runner in added else old_path, runner, old, new))
    return rows


def inventory_reader(path_lister, changes):
    # A file added, deleted or moved in this diff cannot witness a selector-only loss.
    unstable = {p for c in changes if c.status != "modified" or c.old_path for p in (c.path, c.old_path) if p}

    @lru_cache(maxsize=1)
    def read():
        try:
            paths = path_lister() if path_lister else None
        except EngineError:
            return None
        if not isinstance(paths, (tuple, list)) or len(paths) > 200_000:
            return None
        out = []
        for path in paths:
            if not isinstance(path, str):
                return None
            if (path not in unstable and _JS.search(path) and not is_artifact(path)
                    and not any(p.startswith(".") or p in {"node_modules", "dist", "coverage"}
                                for p in path.split("/"))):
                out.append(path)
                if len(out) > 4096:
                    return None
        return sorted(set(out))
    return read


def collection_note(rows, inventory):
    """Describe the settings' effect only. The project may invoke another config or pass CLI options."""
    notes = []
    for path, runner, old, new in rows:
        if old is _UNKNOWN or new is _UNKNOWN:
            notes.append(f"{runner} collection could not be compared statically")
            continue
        if old == new:
            continue
        paths = inventory()
        if paths is None:
            notes.append(f"{runner} collection selectors changed; tracked path comparison unavailable")
            continue
        directory, separator, _ = path.rpartition("/")
        prefix = directory + separator
        lost = [p for p in paths if p.startswith(prefix) and _selected(old, runner, p[len(prefix):])
                and not _selected(new, runner, p[len(prefix):])]
        if lost:
            shown = [p if p.isprintable() else repr(p) for p in lost[:3]]
            notes.append(f"{runner} selectors no longer match {len(lost)} tracked JS/TS path(s), "
                         + ", ".join(shown) + (" …" if len(lost) > 3 else ""))
        else:
            notes.append(f"{runner} collection selectors changed; no eligible tracked JS/TS path lost a match")
    return "; ".join(notes) or None
