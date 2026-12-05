"""Structural footprints for a bounded set of top-level JavaScript/TypeScript declarations."""

from __future__ import annotations

import hashlib
import json
import posixpath
import re
from collections import defaultdict

from checkwash.change import FileChange
from checkwash.frontends.javascript.bindings import NAME
from checkwash.frontends.javascript.frontend import _code_positions
from checkwash.frontends.javascript.paths import _JEST_EXTENSIONS
from checkwash.frontends.model import ParsedFile, normalize_source
from checkwash.ir.model import IR


_WORD = re.compile(NAME + r"\Z")
_TOKEN = re.compile(NAME + r"|\d[\w.]*|===|!==|>>>|=>|\+\+|--|\*\*|&&|\|\||\?\?|\?\.|"
                    r"[<>=!+*/%&|^-]=|<<|>>|[^\s]")
_CLOSE = {"(": ")", "[": "]", "{": "}"}
_TYPE = {"[", "]", "<", ">", ",", "|", "."}
_START = {"import", "export", "const", "function", "async"}
_BEFORE_PREFIX_UPDATE = {
    "{", "}", "(", "[", ";", ",", ":", "?", "=>", "=", "+", "-", "*", "/", "%", "**", "~",
    "&&", "||", "??", "&", "|", "^", "==", "===", "!=", "!==", "<", ">", "<=", ">=", "<<", ">>", ">>>",
    "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=",
    "case", "delete", "do", "else", "in", "instanceof", "new", "typeof", "void",
}
_CONFIG = re.compile(r"(?:^|[./])(?:jest|vitest|vite|webpack|babel|rollup|playwright|cypress|eslint)"
                     r"\.config(?:\.|$)|(?:^|/)(?:\.mocharc|ava\.config|tap\.config)\.")


def production_path(path: str) -> bool:
    name = path.lower().replace("\\", "/")
    return (name.rpartition(".")[2] in _JEST_EXTENSIONS and "." in name
            and not name.endswith((".d.ts", ".d.mts", ".d.cts"))
            and not _CONFIG.search(name))


class _Module:
    """Literal-preserving tokens and delimiter pairs. Only supported module statements are admitted."""

    def __init__(self, text: str):
        literals: dict[int, int] = {}
        code = _code_positions(text, literals=literals)
        mask = [char if code[i] else " " for i, char in enumerate(text)]
        for start in literals:
            mask[start] = "@"
        self.words: list[str] = []
        self.breaks: set[int] = set()
        self.pairs: dict[int, int] = {}
        self.control_heads: set[int] = set()
        self.valid = True
        stack: list[tuple[int, str]] = []
        previous = 0
        for i, token in enumerate(_TOKEN.finditer("".join(mask))):
            start = token.start()
            end = literals.get(start, token.end())
            word = text[start:end]
            self.words.append(word)
            if "\n" in text[previous:start]:
                self.breaks.add(i)
            previous = end
            if word.startswith("`") and "${" in word:
                self.valid = False  # nested template interpolation needs a full lexer
            if word == "<" and i and self.word(i - 1) in {"return", "=>", "(", "=", "[", ":", "?", "&&", "||"}:
                self.valid = False  # JSX and angle-bracket casts require a different expression grammar
            if word in _CLOSE:
                stack.append((i, _CLOSE[word]))
            elif word in _CLOSE.values():
                if not stack or stack[-1][1] != word:
                    self.valid = False
                    break
                opening, _ = stack.pop()
                self.pairs[opening] = i
                if (word == ")" and opening > 0 and self.word(opening - 1) in {"if", "while", "for", "with"}
                        and (opening == 1 or self.word(opening - 2) not in {".", "?."})):
                    self.control_heads.add(i)
        self.valid = self.valid and not stack
        self.words.append("")

    def word(self, i: int) -> str:
        return self.words[i] if i < len(self.words) else ""

    def end(self, first: int) -> int:
        """End of an initializer or import, with ordinary inter-declaration ASI."""
        i = first
        while self.word(i) and self.word(i) != ";":
            if i != first and i in self.breaks:
                prefix = self.word(i - 1)
                word = self.word(i)
                if word in _START or (
                    word != "from" and _WORD.fullmatch(word) and prefix != "async"
                    and (prefix in (")", "]", "}") or prefix[:1].isalnum() or prefix[:1] in ("'", '"', "`"))
                ):
                    break
            i = self.pairs.get(i, i) + 1
        return i

    def body(self, opening: int) -> int:
        if self.word(opening) != "(":
            return -1
        i = self.pairs[opening] + 1
        if self.word(i) == ":":
            i += 1
            while _WORD.fullmatch(self.word(i)) or self.word(i) in _TYPE:
                i += 1
        return i

    def fingerprint(self, start: int, end: int) -> str:
        # Preserve token boundaries, literal contents, and restricted line breaks.
        # Spaces, indentation and comments between ordinary tokens are immaterial.
        tokens = []
        for i in range(start, end):
            if i > start and i in self.breaks and (
                self.word(i - 1) in {"return", "yield", "throw", "break", "continue", "async"}
                or (self.word(i) in {"++", "--"} and self.could_end_update_target(i - 1))
            ):
                tokens.append("\n")
            tokens.append(self.word(i))
        return hashlib.sha256(json.dumps(tokens, ensure_ascii=True).encode()).hexdigest()

    def could_end_update_target(self, i: int) -> bool:
        # A line break before an update matters when the preceding operand
        # could take the postfix operator. After a control head a statement begins.
        word = self.word(i)
        if word == ")":
            return i not in self.control_heads
        if i and self.word(i - 1) in {".", "?.", "#"}:
            return True
        return word not in _BEFORE_PREFIX_UPDATE

    def callable(self, first: int, end: int) -> bool:
        if self.word(first) == "async" and first + 1 in self.breaks:
            return False
        i = first + (self.word(first) == "async")
        if self.word(i) == "function":
            i += 1
            i += bool(_WORD.fullmatch(self.word(i)))
            body = self.body(i)
            return body >= 0 and self.word(body) == "{" and self.pairs[body] + 1 == end
        arrow = self.body(i) if self.word(i) == "(" else i + 1
        if arrow < 0 or self.word(arrow) != "=>" or arrow + 1 >= end:
            return False
        if self.word(i) != "(" and not _WORD.fullmatch(self.word(i)):
            return False
        return self.word(arrow + 1) != "{" or self.pairs[arrow + 1] + 1 == end


def parse_production(data: bytes) -> ParsedFile:
    module = _Module(normalize_source(data))
    unknown = ParsedFile(parse_ok=True)
    if not module.valid:
        return unknown
    symbols: dict[str, str] = {}
    exports: dict[str, str] = {}
    declared: set[str] = set()
    i = 0
    while module.word(i):
        if module.word(i) == ";":
            i += 1
            continue
        if module.word(i) == "import" and module.word(i + 1) not in {"(", "."}:
            end = module.end(i)
            specifier = module.word(end - 1)
            if (specifier[:1] not in {"'", '"'} or specifier[-1] != specifier[0]
                    or (end != i + 2 and module.word(end - 2) != "from")):
                return unknown
            i = end
            continue
        exported = module.word(i) == "export"
        i += exported
        default = exported and module.word(i) == "default"
        i += default
        if exported and not default and module.word(i) == "{":
            end = module.pairs[i]
            i += 1
            while i < end:
                local = module.word(i)
                name = local
                if module.word(i + 1) == "as":
                    name = module.word(i + 2)
                    i += 2
                if not _WORD.fullmatch(local) or not _WORD.fullmatch(name) or name in exports:
                    return unknown
                exports[name] = local
                i += 1
                if i < end and module.word(i) != ",":
                    return unknown
                i += i < end
            i = end + 1
            continue
        first = i
        if module.word(i) == "async" and i + 1 in module.breaks:
            return unknown
        i += module.word(i) == "async"
        declaration = module.word(i)
        name = module.word(i + 1)
        if declaration == "function":
            anonymous = default and name == "("
            name = "default" if anonymous else name
            body = module.body(i + (1 if anonymous else 2))
            if body < 0 or module.word(body) != "{":
                return unknown
            i = module.pairs[body] + 1
            fingerprint = module.fingerprint(first, i)
        elif declaration == "const" and first == i and not default and module.word(i + 2) == "=":
            first = i + 3
            i = module.end(first)
            if i == first or any(module.word(j) == "," for j in _top_level(module, first, i)):
                return unknown
            fingerprint = module.fingerprint(first, i) if module.callable(first, i) else None
            if fingerprint is None and not (i == first + 1 and (
                module.word(first) in {"true", "false", "null"}
                or module.word(first)[:1] in {"'", '"', "`"}
                or module.word(first)[:1].isdigit()
            )):
                return unknown
        else:
            return unknown
        if not _WORD.fullmatch(name) or name in declared:
            return unknown
        declared.add(name)
        if fingerprint is not None:
            symbols[name] = fingerprint
        if exported:
            alias = "default" if default else name
            if alias in exports:
                return unknown
            exports[alias] = name
    return ParsedFile(parse_ok=True, symbols=symbols,
                      js_exports={alias: name for alias, name in exports.items() if name in symbols})


def _top_level(module: _Module, start: int, end: int):
    while start < end:
        yield start
        start = module.pairs.get(start, start) + 1


def import_path(test_path: str, specifier: str) -> str | None:
    """An explicit relative filename with no loader aliases or extension inference."""
    if not specifier.startswith(("./", "../")) or any(c in specifier for c in "\\?#:%"):
        return None
    path = posixpath.normpath(posixpath.join(posixpath.dirname(test_path), specifier))
    return path if not path.startswith("../") and production_path(path) else None


def _exports_by_symbol(parsed: ParsedFile) -> dict[str, set[str]]:
    by_symbol: dict[str, set[str]] = defaultdict(set)
    for alias, name in (parsed.js_exports or {}).items():
        by_symbol[name].add(alias)
    return by_symbol


def attach_footprints(ir: IR, before: dict[str, ParsedFile], after: dict[str, ParsedFile],
                      changes: list[FileChange], shadow_paths: set[str]) -> None:
    """Intersect each test side's static calls with explicit exports on that same side."""
    candidates = {change.path.replace("\\", "/") for change in changes
                  if not change.synthetic and change.old_path in (None, change.path)}
    targets: tuple[set[tuple[str, str]], set[tuple[str, str]]] = (set(), set())
    empty = ParsedFile(parse_ok=True, js_exports={})
    for file in ir.files:
        if file.role != "prod" or file.path not in candidates or file.path in shadow_paths:
            continue
        old = empty if file.status == "added" else before.get(file.path)
        new = empty if file.status == "deleted" else after.get(file.path)
        if old is None or new is None or old.js_exports is None or new.js_exports is None:
            continue
        file.language = ("typescript" if file.path.lower().endswith((".ts", ".tsx", ".cts", ".mts"))
                         else "javascript")
        old_exports = _exports_by_symbol(old)
        new_exports = _exports_by_symbol(new)
        changes_for_file = []
        for name in sorted(old.symbols.keys() | new.symbols.keys()):
            changed_body = old.symbols.get(name) != new.symbols.get(name)
            previous = old_exports.get(name, set())
            current = new_exports.get(name, set())
            if not changed_body and previous == current:
                continue
            status = "added" if name not in old.symbols else "deleted" if name not in new.symbols else "modified"
            changes_for_file.append({"name": name, "change": status,
                                     "exports_before": sorted(previous), "exports_after": sorted(current)})
            targets[0].update((file.path, alias) for alias in (previous if changed_body else previous - current))
            targets[1].update((file.path, alias) for alias in (current if changed_body else current - previous))
        if changes_for_file:
            file.js_production_symbols = changes_for_file
    for parsed_files, changed_exports in zip((before, after), targets):
        if not changed_exports:
            continue
        for path, parsed in parsed_files.items():
            for unit in parsed.units:
                links = set()
                for specifier, alias in unit.js_import_calls:
                    imported = import_path(path, specifier)
                    if imported is not None and (imported, alias) in changed_exports:
                        links.add((imported, alias))
                if links:
                    unit.side.js_changed_exports = [{"path": target, "export": alias} for target, alias in sorted(links)]
