"""Sufficient conditions for adding a second name for inert data to a Git tree."""

from __future__ import annotations

import ast
from fnmatch import fnmatchcase
import json
from pathlib import PurePosixPath
import re
import warnings

from checkwash.arrival_collection import _Unknown, _arguments, _conftest_ignores, _load
from checkwash.collection_inventory import _calls, _prose, _runner
from checkwash.config import CONFIG_DIRS, load_config
from checkwash.gitio.snapshot import MAX_BATCH_BYTES, MAX_SOURCE_BYTES, _PYTEST_CONFIG_NAMES, _matters_under_a_second_name, _run
from checkwash.pytest_collection import _pytest_arguments


# These are ordinary resource types in the supported Python collector.
# In particular, a JSON module, a package manifest and an executable are not data here.
_DATA_SUFFIXES = {".cer", ".crt", ".csv", ".dat", ".der", ".gif", ".jpeg", ".jpg", ".key",
                  ".md", ".pem", ".png", ".rst", ".txt"}
_DATA_NAMES = {"LICENSE", "COPYING"}
_SIMPLE_OPTIONS = {"-q", "-v", "-x", "--quiet", "--verbose", "--disable-warnings", "--strict-markers",
                   "--doctest-modules"}
_PASSIVE_SETTINGS = {"testpaths", "python_files", "python_classes", "python_functions", "norecursedirs",
                     "addopts", "filterwarnings", "markers", "minversion", "xfail_strict", "doctest_optionflags"}
_JS_SUFFIXES = (".js", ".jsx", ".cjs", ".mjs", ".ts", ".tsx", ".cts", ".mts")
_ENTRY_PATH = re.compile(r"[\w./-]+")


def bounded_blobs(snapshot, paths):
    """Read a finite proof input without spending a relaxed analysis allowance."""
    items = []
    total = 0
    for path in sorted(paths):
        mode, oid, size = snapshot._tree_entries[path]
        total += size
        if mode not in (b"100644", b"100755") or size > MAX_SOURCE_BYTES or total > MAX_BATCH_BYTES:
            return None
        items.append((path, oid, size))
    return snapshot._read_objects(items)


def _pytest_settings(name, data):
    """Return extra filename patterns, or None for an unmodelled collector."""
    try:
        settings = _load(name, data) or {}
        if settings.keys() - _PASSIVE_SETTINGS:
            return None
        if "addopts" in settings and set(_arguments(*settings["addopts"])) - _SIMPLE_OPTIONS:
            return None
        if "python_files" in settings:
            return _arguments(*settings["python_files"])
    except (_Unknown, UnicodeError):
        return None
    return ()


def _default_js_collection(data):
    """Unconfigured JS sources and documentation packages introduce no custom data collector."""
    try:
        manifest = json.loads(data)
    except (ValueError, UnicodeError, RecursionError):
        return False
    if not isinstance(manifest, dict) or any(key in manifest for key in ("jest", "vitest", "ava", "mocha",
                                                                         "imports", "exports", "bin", "loader")):
        return False
    scripts = manifest.get("scripts", {})
    if not isinstance(scripts, dict):
        return False
    return all(isinstance(cmd, str) and
               (not any(word in (key + " " + cmd).lower() for word in ("test", "jest", "mocha", "vitest", "ava "))
                or cmd.strip() in {"jest", "vitest", "vitest run", "node --test", "mocha"})
               for key, cmd in scripts.items())


def _javascript_names(source):
    """Literal module names visible to JS imports, or None for an indeterminate loader."""
    from checkwash.frontends.javascript.literals import operand_tokens

    if not re.search(rb"\b(?:import|require|from|eval|Function)\b", source):
        return set()
    try:
        tokens = operand_tokens(source.decode("utf-8-sig"))
    except UnicodeError:
        return None
    if tokens is None:
        return None
    names = set()
    for i, token in enumerate(tokens):
        if token in {"eval", "Function"} or (token == "import" and tokens[i + 1:i + 2] == ["."]):
            return None
        if token == "require" or (token == "import" and tokens[i + 1:i + 2] == ["("]):
            if tokens[i + 1:i + 2] != ["("] or tokens[i + 3:i + 4] != [")"] or tokens[i + 2][:1] not in {"'", '"'}:
                return None
        if token[:1] in {"'", '"'}:
            if "\\" in token:
                return None
            names.update(token[1:-1].split("/"))
    return names


class LinkPolicy:
    def __init__(self, snapshot, base_config):
        self.snapshot = snapshot
        self.configs = [base_config]
        self.patterns = [("", ("test*.txt",))]
        self.unknown_scopes = set()
        self.entry_names = set()
        self.has_entry_controls = False
        self.checked_imports = False
        self.imports = None
        self.known = self._read_controls()

    def _read_controls(self):
        entries = self.snapshot._tree_entries
        config_path = next((f"{d}/config.toml" for d in CONFIG_DIRS if f"{d}/config.toml" in entries), None)
        if config_path:
            selected = bounded_blobs(self.snapshot, (config_path,))
            if selected is None:
                return False
            config, error, messages = load_config(selected[config_path], config_path)
            if error or messages:
                return False
            self.configs.append(config)
        js_sources = {p for p in entries if p.lower().endswith(_JS_SUFFIXES)}
        controls = {p for p in entries if not _prose(p) and
                    (_runner(p) or any(c.role_of(p) == "ci" for c in self.configs))}
        names = js_sources | controls | {
            p for p in entries if p.rsplit("/", 1)[-1] in _PYTEST_CONFIG_NAMES | {"conftest.py", "package.json"}
        }
        # An external/custom collector can assign semantics to arbitrary data.
        # The finite qualification here covers Python's built-in collection.
        if any(p.lower().endswith(".pth") or p.rsplit("/", 1)[-1].startswith(
            ("jest.config.", "vitest.config.", "vite.config.", ".mocharc", "ava.config.")) for p in entries):
            return False
        if _run(self.snapshot.repo, ["grep", "-Il", "-F", "-e", "pytest_plugins", "-e", "pytest11",
                                     self.snapshot._rev(), "--", "*.py", "*.toml", "*.cfg"], no_matches=True):
            return False
        sources = bounded_blobs(self.snapshot, names)
        if sources is None:
            return False
        for path, data in sources.items():
            name = path.rsplit("/", 1)[-1]
            scope = path.rpartition("/")[0]
            if path in js_sources:
                names_seen = _javascript_names(data)
                if names_seen is None:
                    return False
                self.entry_names.update(names_seen)
            if (path in controls or name == "package.json") and data.strip():
                # Explicit operands in a CI command or a package entry can give
                # a data file executable meaning even when its mode is 100644.
                self.has_entry_controls = True
                names_seen = _ENTRY_PATH.findall(data.decode("utf-8-sig", errors="replace"))
                self.entry_names.update(word.rsplit("/", 1)[-1] for word in names_seen)
            if name == "package.json" and not _default_js_collection(data):
                return False
            if name == "conftest.py" and _conftest_ignores(data) is None:
                self.unknown_scopes.add(scope)
            if name in _PYTEST_CONFIG_NAMES:
                patterns = _pytest_settings(name, data)
                if patterns is None or b"pytest11" in data:
                    self.unknown_scopes.add(scope)
                elif patterns:
                    self.patterns.append((scope, patterns))
            if _runner(path) and not _prose(path):
                calls = _calls(path, data)
                if calls is None or any(
                    word not in _SIMPLE_OPTIONS and word not in self.snapshot._trees
                    and not (word.endswith(".py") and word in entries)
                    for call in calls for word in _pytest_arguments(call)
                ):
                    return False
        return True

    def _module_names(self):
        """Namespace directory names that the supported Python imports can observe."""
        if not self.checked_imports:
            self.checked_imports = True
            sources = {p for p in self.snapshot._tree_entries if p.endswith(".py")}
            blobs = bounded_blobs(self.snapshot, sources)
            if blobs is None:
                return None
            names = set()
            for path, data in blobs.items():
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", SyntaxWarning)
                        tree = ast.parse(data, filename=path)
                except (SyntaxError, UnicodeError, ValueError, RecursionError):
                    return None
                for node in ast.walk(tree):
                    if isinstance(node, (ast.Import, ast.ImportFrom)):
                        for alias in node.names:
                            names.update(alias.name.split("."))
                        if isinstance(node, ast.ImportFrom) and node.module:
                            names.update(node.module.split("."))
                    if isinstance(node, ast.Name) and node.id in {"__import__", "import_module"}:
                        return None
                    if isinstance(node, ast.Attribute) and node.attr == "import_module":
                        return None
            self.imports = names
        return self.imports

    def permits_path(self, path, *, directory):
        if not self.known:
            return False
        name = PurePosixPath(path)
        # A missing basename is evidence only for spellings the control
        # scanner can read whole. Quoting or escaping a space varies across
        # shell scripts, CI files and package manifests.
        if self.has_entry_controls and not _ENTRY_PATH.fullmatch(name.name):
            return False
        scopes = {"", *(str(parent) for parent in name.parents)}
        if (self.unknown_scopes & scopes or path in self.unknown_scopes or name.name in self.entry_names
                or any(part.startswith(".") or "\\" in part or ":" in part for part in name.parts)
                or any(c.role_of(path) in {"guardrail", "ci", "lockfile", "conftest", "snapshot"}
                       for c in self.configs)
                or _runner(path)):
            return False
        if directory:
            if not name.name.isidentifier():
                return True
            names = self._module_names()
            return names is not None and name.name not in names
        return ((name.suffix.lower() in _DATA_SUFFIXES or name.name in _DATA_NAMES)
                and not _matters_under_a_second_name(path, b"100644")
                and not any(fnmatchcase(name.name, pat) or fnmatchcase(path, pat)
                            for root, patterns in self.patterns if root in scopes for pat in patterns))

    def same_roles(self, alias, target):
        return all(config.role_of(alias) == config.role_of(target) for config in self.configs)
