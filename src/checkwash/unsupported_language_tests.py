"""Changed test files in languages CheckWash has no frontend for (#671).

`LAYOUTS` supplies reporting evidence on stderr except under `hook-json`,
and in terminal and SARIF reports when rendered. The note itself preserves
IR, findings, verdicts, exit codes and hook answers, as B6 does. The
separate `is_conventional_test_path` predicate selects the narrower set
that may promote the fallback production role to test in the IR.

The path patterns derive from documented test conventions. The shared JVM
rule combines source directories and extensions from multiple tools. Each
row counts candidates by path alone, regardless of what the project runs.
`docs/language-coverage.md` repeats each rule, cites the upstream
documentation and describes differences from the tools' collection rules.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import NamedTuple

from checkwash.change import FileChange
from checkwash.roles import is_artifact
from checkwash.unanalysed_test_files import _shown

# As B6's note: the first four paths, then a count of the rest.
_PATHS_SHOWN = 4

# Where Go modules, Composer, Bundler and `cargo vendor` put third-party code.
_VENDOR = "vendor"

# The source directories of a Maven, Gradle or sbt source set. sbt also reads
# `scala-<version>` beside `scala`.
_JVM_SOURCES = frozenset({"java", "kotlin", "scala", "groovy"})


def _beneath(anchor: str, directories: tuple[str, ...]) -> bool:
    """Is the path beneath a directory named `anchor` that no `vendor` directory holds?"""
    return anchor in directories and _VENDOR not in directories[: directories.index(anchor)]


def _source_set(names: tuple[str, ...], sources: frozenset[str], directories: tuple[str, ...]) -> bool:
    """Is the path beneath `src/<one of names>/<a source directory>/`, outside any `vendor`?"""
    for index in range(len(directories) - 2):
        if directories[index] == "src" and directories[index + 1] in names:
            source = directories[index + 2]
            if source in sources or ("scala" in sources and source.startswith("scala-")):
                return _VENDOR not in directories[:index]
    return False


def _go(directories: tuple[str, ...], name: str) -> bool:
    return (
        name.endswith("_test.go")
        and not name.startswith(("_", "."))
        and not any(d in ("testdata", _VENDOR) or d.startswith(("_", ".")) for d in directories)
    )


def is_go_test_path(path: str) -> bool:
    """Default Go test paths used by the registered frontend and test role."""
    if not path.endswith("_test.go") or is_artifact(path):
        return False
    *directories, name = path.replace("\\", "/").split("/")
    return _go(tuple(directories), name)


def _cargo(directories: tuple[str, ...], _name: str) -> bool:
    # A package keeps `tests` beside `src`. A `tests` directory inside `src`
    # is a module of the crate, which only its own source can mark as tests.
    return _beneath("tests", directories) and "src" not in directories[: directories.index("tests")]


def _jvm(directories: tuple[str, ...], _name: str) -> bool:
    return _source_set(("test",), _JVM_SOURCES, directories)


def _android(directories: tuple[str, ...], _name: str) -> bool:
    return _source_set(("androidTest",), frozenset({"java", "kotlin"}), directories)


def _kotlin_multiplatform(directories: tuple[str, ...], _name: str) -> bool:
    return _source_set(("commonTest",), frozenset({"kotlin"}), directories)


def _rspec(directories: tuple[str, ...], name: str) -> bool:
    return name.endswith("_spec.rb") and _beneath("spec", directories)


def is_conventional_test_path(path: str) -> bool:
    """The two path conventions used for the test role (#671 round 2).

    LAYOUTS is the broader advisory inventory. A new reporting row must not
    implicitly change roles. RSpec's default search starts at the project's
    `spec` directory; without a project manifest we accept only the root one.
    """
    if path.endswith("_test.go"):
        return is_go_test_path(path)
    if not path.endswith("_spec.rb"):
        return False
    normalized = path.replace("\\", "/")
    if is_artifact(normalized):
        return False
    *directories, name = normalized.split("/")
    return (
        normalized.startswith("spec/")
        and _VENDOR not in directories
        and not any(part.startswith(".") for part in (*directories, name))
    )


def _minitest(directories: tuple[str, ...], name: str) -> bool:
    if not _beneath("test", directories):
        return False
    if name.endswith("_test.rb"):
        return True
    # `Rake::TestTask`'s `test/test*.rb` is one level deep. Rails generates
    # `test_helper.rb` there, and its guide describes it as configuration.
    return directories[-1] == "test" and name.startswith("test") and name != "test_helper.rb"


def _phpunit(directories: tuple[str, ...], name: str) -> bool:
    return name.endswith("Test.php") and _beneath("tests", directories)


def _phpt(directories: tuple[str, ...], _name: str) -> bool:
    return _beneath("tests", directories)


def _swiftpm(directories: tuple[str, ...], _name: str) -> bool:
    # A test target is looked up in a subdirectory of `Tests` named after it.
    return _beneath("Tests", directories) and directories.index("Tests") < len(directories) - 1


def _exunit(directories: tuple[str, ...], name: str) -> bool:
    return name.endswith("_test.exs") and _beneath("test", directories)


def _dart(directories: tuple[str, ...], name: str) -> bool:
    return name.endswith("_test.dart") and _beneath("test", directories)


class Layout(NamedTuple):
    """One row: the language the note names, and the path rule.

    `rule` states `matches` in words; `docs/language-coverage.md` carries it
    verbatim beside the tool documentation it was written from. A match says
    what the path looks like, not that the tool collects the file.
    """

    language: str
    extension: str
    rule: str
    matches: Callable[[tuple[str, ...], str], bool]


_JVM_RULE = (
    "Any file beneath `src/test/<sources>/`, where `<sources>` is `java`, `kotlin`, `scala` or `groovy`, "
    "or begins with `scala-`"
)
_ANDROID_RULE = "Any file beneath `src/androidTest/<sources>/`, where `<sources>` is `java` or `kotlin`"

LAYOUTS: tuple[Layout, ...] = (
    Layout("Rust", "rs", "Any file beneath a `tests` directory that is not inside a `src` directory", _cargo),
    Layout("Java", "java", _JVM_RULE, _jvm),
    Layout("Java", "java", _ANDROID_RULE, _android),
    Layout("Kotlin", "kt", _JVM_RULE, _jvm),
    Layout("Kotlin", "kt", _ANDROID_RULE, _android),
    Layout("Kotlin", "kt", "Any file beneath `src/commonTest/kotlin/`", _kotlin_multiplatform),
    Layout("Scala", "scala", _JVM_RULE, _jvm),
    Layout("Groovy", "groovy", _JVM_RULE, _jvm),
    Layout("Ruby", "rb", "A file named `*_spec.rb` beneath a `spec` directory", _rspec),
    Layout(
        "Ruby", "rb",
        "A file named `*_test.rb` beneath a `test` directory, or a file named `test*.rb` directly in a "
        "`test` directory, except `test_helper.rb`",
        _minitest,
    ),
    Layout("PHP", "php", "A file named `*Test.php` beneath a `tests` directory", _phpunit),
    Layout("PHP", "phpt", "Any file beneath a `tests` directory", _phpt),
    Layout("Swift", "swift", "Any file beneath a subdirectory of a `Tests` directory", _swiftpm),
    Layout("Elixir", "exs", "A file named `*_test.exs` beneath a `test` directory", _exunit),
    Layout("Dart", "dart", "A file named `*_test.dart` beneath a `test` directory", _dart),
)

_BY_EXTENSION: dict[str, tuple[Layout, ...]] = {
    extension: tuple(layout for layout in LAYOUTS if layout.extension == extension)
    for extension in {layout.extension for layout in LAYOUTS}
}


def unsupported_test_language(path: str) -> str | None:
    """The language of the row `path` is in, or None.

    Decided by the path as written: extensions, file names and directory
    names match as the CheckWash table spells them, and nothing is
    case-folded. An artifact path is in no row (SPEC §4b). A `vendor`
    directory above the row's
    own directory takes the path out; one below it is a directory of the
    project's own tests.
    """
    normalized = path.replace("\\", "/")
    *directories, name = normalized.split("/")
    _stem, dot, extension = name.rpartition(".")
    layouts = _BY_EXTENSION.get(extension) if dot else None
    if not layouts or is_artifact(normalized):
        return None
    segments = tuple(directories)
    for layout in layouts:
        if layout.matches(segments, name):
            return layout.language
    return None


def unsupported_language_test_paths(path: str, change: FileChange) -> list[tuple[str, str]]:
    """`(path, language)` when `change` touches such a test file, else nothing.

    A changed, added or deleted file is named by its own path. A rename is
    named by its new path when that is in a row, and otherwise by the path
    it left. The caller passes the diff's own changes, in which a rename
    is one change. A half of
    a rename the engine expanded, or an unchanged file it reads beside the
    diff, is marked `synthetic` and is not a change of its own.
    """
    if change.synthetic is not None:
        return []
    normalized = path.replace("\\", "/")
    language = unsupported_test_language(normalized)
    if language is not None:
        return [(normalized, language)]
    old = change.old_path.replace("\\", "/") if change.old_path else ""
    if old and old != normalized:
        language = unsupported_test_language(old)
        if language is not None:
            return [(old, language)]
    return []


def unsupported_language_test_note(entries: Iterable[tuple[str, str]]) -> str:
    """Format the single-line summary note for test files in unsupported languages.

    Entries may repeat and come in any order: a path is counted once, and
    paths and languages are sorted. Only the paths shown are escaped.
    """
    by_path = {path.replace("\\", "/"): language for path, language in entries}
    ordered = sorted(by_path)
    languages = sorted(set(by_path.values()))
    count = len(ordered)
    files = "test file" if count == 1 else "test files"
    kind = "an unsupported language" if len(languages) == 1 else "unsupported languages"
    shown = ", ".join(_shown(path) for path in ordered[:_PATHS_SHOWN])
    if count > _PATHS_SHOWN:
        shown = f"{shown} and {count - _PATHS_SHOWN} more"
    return f"analysis incomplete: {count} {files} in {kind} ({', '.join(languages)}) not analysed: {shown}"
