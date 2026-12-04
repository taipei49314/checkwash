"""checkwash CLI.

    checkwash check [BASE..HEAD] [--task FILE] [--format term|json|sarif]
                    [--fail-on SEV] [--emit-ir] [--repo PATH] [--coverage-report FILE]
    checkwash allow FINGERPRINT --reason "..." [--expires YYYY-MM-DD] [--repo PATH]
    checkwash bench [--local] [--corpus DIR] [--run-sweep]

`--repo` (default: the current directory) may be any directory of a Git work
tree. `check`, `sweep`, `allow`, `doctor` and the repository-reading `quality`
modes run from that repository's root and say so in one stderr line when it
is not `--repo` itself (#416). `hook install` writes under `--repo` as given.

Exit codes (SPEC §9): 0 pass, 1 block, 2 engine error. `check --format
hook-json` exits 0 on a verdict and on an engine error: its JSON carries a
block, or the engine error as a non-blocking `systemMessage` (#414). One
engine error blocks there instead: a size refusal of a path in the verdict
diff whose head or worktree side is over the limit (#456). `--format json`
keeps exit 2 on a size refusal of the analysis, and its stdout names the
refused side in an `unread` entry, outside any findings document (#454). With
`--hook-input stdin` (the managed Stop hook) it also reads the session's start
from what `hook session-start` (the managed SessionStart hook) recorded, which
prints nothing and always exits 0 (#418), and a stop that arrives with
`stop_hook_active` on the set it last blocked on is released with a note for
the user (D-189). `hook pre-tool-use` (the managed PreToolUse hook) asks before
an Edit or Write weakens a test; it prints one JSON object and always exits 0,
whatever its arguments (D-189).
`bench` uses 0 / 2 only — it never reports a verdict.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import os
import posixpath
import re
import sys
import time
from dataclasses import dataclass

import checkwash.config as _config_mod
import checkwash.gitio as _gitio_pkg
import checkwash.gitio.git as _git_mod
from checkwash import __version__
from checkwash.analysis_limits import collect_limits
from checkwash.allowlist import AllowEntry, MAX_EXPIRY_DAYS, active_fingerprints, fingerprint_diagnostics, fingerprint_issue, load_allowlist, namespace_diagnostics
from checkwash.change import EngineError, SourceOverLimit, UnreadSide
from checkwash.config import CONFIG_DIRS, DEFAULT_CONFIG_DIR, SEVERITY_ORDER, load_config, read_base_config_file, resolve_config_file
from checkwash.contract import Contract, contract_diagnostics, load_contract
from checkwash.deps import MANIFESTS, SKIPPABLE_OVERSIZED, parse_manifest, project_names
from checkwash.policy_shadow import PolicyBase
from checkwash.engine import analyze
from checkwash.pyenv import known_baseline
from checkwash.gitio import (
    GitError,
    GitRootUnresolved,
    GitSourceOverLimit,
    RepositoryRoot,
    base_alias,
    base_alias_from_snapshot,
    grep_head_paths,
    list_range_changes,
    list_session_changes,
    list_worktree_changes,
    merge_base,
    read_base_file,
    read_base_file_from_snapshot,
    read_base_manifests_from_snapshot,
    resolve_repository_root,
    rev_parse,
    resolve_commit,
    session_merge_base,
)
from checkwash.gitio.git import GitCommandError
from checkwash.gitio.snapshot import GitSnapshot, TreeAlias, WorkingTreeSnapshot, link_view_of
from checkwash.gitio.pytest_configs import PairedPytestConfigs, WorktreePytestConfigs
from checkwash.report.jsonout import findings_to_json, ir_to_json, size_refusal_to_json
from checkwash.report.sarif import findings_to_sarif
from checkwash.report.context import ImportSnapshot, ReportContext
from checkwash.report.coverage import coverage_to_json
from checkwash.report.term import render
from checkwash.report.textio import write_text
from checkwash.session import (
    HookInput,
    blocking_digest,
    clear_stop,
    last_stop_digest,
    read_hook_input,
    record_session_start,
    record_stop,
    session_base,
)
from checkwash.sweep import sweep

_DEFAULT_READ_BASE_CONFIG_FILE = read_base_config_file
_DEFAULT_READ_BASE_FILE = read_base_file
_DEFAULT_BASE_ALIAS = base_alias
_DEFAULT_LIST_RANGE_CHANGES = list_range_changes
_HEX_OID_RE = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def _resolved_oid(rev: str | None) -> str | None:
    return rev if isinstance(rev, str) and _HEX_OID_RE.fullmatch(rev) else None


def _can_use_base_snapshot_file() -> bool:
    return (
        read_base_file is _DEFAULT_READ_BASE_FILE
        and _git_mod.read_base_file is _DEFAULT_READ_BASE_FILE
        and _gitio_pkg.read_base_file is _DEFAULT_READ_BASE_FILE
    )


def _can_use_base_snapshot_policy() -> bool:
    return (
        read_base_config_file is _DEFAULT_READ_BASE_CONFIG_FILE
        and _config_mod.read_base_config_file is _DEFAULT_READ_BASE_CONFIG_FILE
        and _can_use_base_snapshot_file()
    )


def _can_use_base_snapshot_alias() -> bool:
    return (
        base_alias is _DEFAULT_BASE_ALIAS
        and _git_mod.base_alias is _DEFAULT_BASE_ALIAS
        and _gitio_pkg.base_alias is _DEFAULT_BASE_ALIAS
    )


def _can_use_range_snapshots() -> bool:
    return (
        list_range_changes is _DEFAULT_LIST_RANGE_CHANGES
        and _git_mod.list_range_changes is _DEFAULT_LIST_RANGE_CHANGES
        and _gitio_pkg.list_range_changes is _DEFAULT_LIST_RANGE_CHANGES
    )


def _call_read_base_file(repo: str, rev: str, path: str) -> bytes | None:
    if read_base_file is not _DEFAULT_READ_BASE_FILE:
        return read_base_file(repo, rev, path)
    if _gitio_pkg.read_base_file is not _DEFAULT_READ_BASE_FILE:
        return _gitio_pkg.read_base_file(repo, rev, path)
    return _git_mod.read_base_file(repo, rev, path)


def _call_base_alias(repo: str, rev: str, path: str) -> TreeAlias | None:
    if base_alias is not _DEFAULT_BASE_ALIAS:
        return base_alias(repo, rev, path)
    if _gitio_pkg.base_alias is not _DEFAULT_BASE_ALIAS:
        return _gitio_pkg.base_alias(repo, rev, path)
    return _git_mod.base_alias(repo, rev, path)


def _call_list_range_changes(repo: str, base: str, head: str):
    if list_range_changes is not _DEFAULT_LIST_RANGE_CHANGES:
        return list_range_changes(repo, base, head)
    if _gitio_pkg.list_range_changes is not _DEFAULT_LIST_RANGE_CHANGES:
        return _gitio_pkg.list_range_changes(repo, base, head)
    return _git_mod.list_range_changes(repo, base, head)


def _read_policy_file(
    repo: str,
    side: str,
    name: str,
    base_snapshot: GitSnapshot | None,
) -> tuple[str, bytes | None]:
    if base_snapshot is not None and _can_use_base_snapshot_policy():
        for d in CONFIG_DIRS:
            data = read_base_file_from_snapshot(base_snapshot, f"{d}/{name}")
            if data is not None:
                return f"{d}/{name}", data
        return f"{DEFAULT_CONFIG_DIR}/{name}", None
    if read_base_config_file is not _DEFAULT_READ_BASE_CONFIG_FILE:
        return read_base_config_file(repo, side, name)
    if _config_mod.read_base_config_file is not _DEFAULT_READ_BASE_CONFIG_FILE:
        return _config_mod.read_base_config_file(repo, side, name)
    for d in CONFIG_DIRS:
        data = _call_read_base_file(repo, side, f"{d}/{name}")
        if data is not None:
            return f"{d}/{name}", data
    return f"{DEFAULT_CONFIG_DIR}/{name}", None


def _today() -> datetime.date:
    override = os.environ.get("CHECKWASH_TODAY") or os.environ.get("GREENWASH_TODAY")
    if override:
        return datetime.date.fromisoformat(override)
    return datetime.date.today()


def _analysis_date(args):
    if getattr(args, "_large_analysis", None) is None:
        return _today()
    if not hasattr(args, "_large_date"):
        args._large_date = _today()
    return args._large_date


def _write_machine(text: str) -> None:
    """Machine-readable output is always UTF-8 bytes.

    Writing str to a cp1252/cp950 pipe made the JSON locale-dependent and
    lossy ('?' for CJK evidence), breaking both the byte-identical promise
    and `json.loads(out.decode("utf-8"))` (confirmed red-team finding).
    """
    data = text.encode("utf-8")
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is None:
        sys.stdout.write(text)
        return
    sys.stdout.flush()
    buffer.write(data)
    buffer.flush()


def _write_term(text: str) -> None:
    """Human report: preserve evidence with escapes when the encoding needs it."""
    write_text(text)


def _range_usage_error(spec: str) -> str | None:
    """The usage error `_cmd_check` gives a malformed range, or None (#416).

    `main()` checks the string before the root lookup, so a malformed range
    stays a usage error with exit 2 in every format, as before #416. Where the
    lookup fails it would otherwise be the lookup's engine error, which
    hook-json reports with exit 0 (#414). `_cmd_check` keeps its own checks.
    """
    if "..." in spec:
        left, _, right = spec.partition("...")
        if not left or not right.lstrip("."):
            return f"error: range must be BASE...HEAD, got {spec!r}\n"
        return None
    base, dots, head = spec.partition("..")
    if not dots or not base or not head:
        return f"error: range must be BASE..HEAD, got {spec!r}\n"
    return None


@dataclass
class _Window:
    """Where the Stop hook's session started, for `--hook-input stdin` (#418).

    `base` is the commit policy is read from and the session's commits are
    diffed from: the recorded session base when HEAD descends from it, else
    their merge base. It is None when there is no usable record; `missing`
    then says why, and the run is today's HEAD..worktree check.
    """

    head: str
    base: str | None = None
    missing: str | None = None


def _session_window(repo: str, hook_input: HookInput) -> _Window:
    head = resolve_commit(repo, "HEAD")
    if hook_input.data is None:
        return _Window(head, missing="the hook input could not be read")
    if hook_input.session_id is None:
        return _Window(head, missing="the hook input carries no session id")
    recorded = session_base(repo, hook_input)
    if recorded is None:
        return _Window(head, missing=(
            "no start was recorded for this session (a resumed session, or no SessionStart "
            "hook; `checkwash hook install` adds it)"
        ))
    try:
        base = session_merge_base(repo, recorded, head)
    except GitError as exc:
        # A record naming a commit Git cannot walk is no usable record: the
        # verdict is today's, never an engine error the record chose.
        return _Window(head, missing=f"the commit this session started from could not be compared with HEAD ({exc})")
    if base is None:
        return _Window(head, missing="HEAD shares no history with the commit this session started from")
    return _Window(head, base=base)


@dataclass
class _Run:
    ir: object
    findings: list
    verdict: str
    config: object
    diagnostics: list[str]
    report_context: ReportContext
    changes: list


def _task_alias_error(task: str, rel: str, alias: TreeAlias) -> str:
    """The engine error for a root `--task` path the base tree holds by another name (#500)."""
    entry = alias.entry if alias.entry.isprintable() else repr(alias.entry)
    if alias.whole:
        return (f"--task {task} maps to {rel}, which the base tree holds only in another case, "
                f"as {entry}; name the task file as the base tree spells it")
    return (f"--task {task} maps to {rel}, but {entry} in the base tree is {alias.kind}, not a "
            "directory; name the task file by its path in the base tree")


def _task_lookup_path(args) -> str:
    """Bind task input lexically to the directory originally named by --repo.

    Native join/abspath preserve fully qualified addresses and native Windows
    root/drive-relative rules. Never resolve a HEAD alias to select BASE.
    """
    given = getattr(args, "repo_given", args.repo)
    return os.path.abspath(os.path.join(given, args.task))


def _task_path_context(args, mapped) -> str:
    """Describe the invocation's lexical mapping without changing path authority."""
    try:
        cwd = os.getcwd()
    except OSError:
        cwd = "<unavailable>"
    try:
        resolved = _task_lookup_path(args)
    except (OSError, ValueError):
        resolved = "<unavailable>"
    return (f"checkwash: TASK path context: requested={args.task!r}; resolved={resolved!r}; "
            f"repo={args.repo!r}; cwd={cwd!r}; mapped={mapped!r}. "
            "Retry with an absolute repository-owned task path and review its BASE copy. "
            "This note does not change path resolution or the original refusal.\n")


def _analyse(args: argparse.Namespace, changes, config_side: str, *, base_label: str, head_label: str,
             head_reader, head_searcher, root_snapshot, pytest_configs, quiet: bool = False,
             oracle_freeze: bool = False, base_snapshot: GitSnapshot | None = None,
             gap_base: GitSnapshot | None = None) -> _Run | int:
    """One analysis of `changes` with policy read from `config_side`.

    `quiet` leaves stderr to an earlier run with the same `config_side`, so a
    session's second leg (#418) does not repeat its diagnostics, and makes
    the early returns write nothing to stdout either: the first leg owns the
    one JSON object the hook prints. `oracle_freeze` turns E2 on whatever the
    task contract says: the PreToolUse ask judges a weakening as such (D-189).
    """
    repo = args.repo
    if getattr(args, "_large_analysis", None) is not None:
        args._large_preanalysis = True
    if base_snapshot is None and (_can_use_base_snapshot_policy() or _can_use_base_snapshot_file()):
        base_snapshot = GitSnapshot(repo, config_side, side="base", resolved=_resolved_oid(config_side))

    def advise(text: str) -> None:
        if not quiet:
            write_text(text, sys.stderr)

    policy_snapshot = getattr(args, "_policy_snapshot", base_snapshot)
    early_config = getattr(args, "_range_config", None)
    if isinstance(early_config, Exception):
        raise early_config
    config_path, config_data = (early_config if early_config is not None else
                                _read_policy_file(repo, config_side, "config.toml", policy_snapshot))
    config, config_error, config_warnings = load_config(config_data, path=config_path)
    if args.fail_on:
        config.fail_on = args.fail_on
    allow_path, allow_data = _read_policy_file(repo, config_side, "allow.toml", policy_snapshot)
    allow_entries, allow_error = load_allowlist(allow_data, path=allow_path)
    # Unsupported exemptions are not TOML parse errors. Keep machine stdout
    # intact and report the ignored base-side keys on stderr in every format.
    for message in fingerprint_diagnostics(allow_entries):
        advise(f"checkwash: {allow_path}: ignored exemption: {message}\n")
    for message in namespace_diagnostics(allow_entries):
        advise(f"checkwash: {allow_path}: exemption warning: {message}\n")
    # A config that silently fails to parse used to revert a hardened gate to
    # defaults with no diagnostic anywhere (confirmed red-team finding).
    # Value-level warnings are visible in the same channels but never fatal:
    # the one value a warning can concern (on_engine_error itself) must not
    # become the engine error it describes (audit 2026-08-19).
    errors = [e for e in (config_error, allow_error) if e]
    diagnostics = errors + config_warnings
    for message in diagnostics:
        advise(f"checkwash: {message}\n")
    if errors and config.on_engine_error == "block":
        # The diagnostics are already on stderr; hook-json warns instead (#414).
        if quiet:
            return 2
        return _hook_not_analysed("; ".join(errors)) if _hook_json(args) else 2

    contract = Contract()
    if args.task:
        # The contract carries oracle_freeze and the scope globs, so reading
        # it from the head side let a diff edit TASK.md to disarm E2 and E7
        # for itself. Same rule as config and the allowlist: base side wins
        # (SPEC §1). The working-tree copy is a fallback only at the root,
        # and only when the base tree holds nothing the path can stand for
        # on disk (#500). Nothing checks that the file is untracked.
        prefix = getattr(args, "repo_prefix", "")
        try:
            task_path = _task_lookup_path(args)
            # Re-rooted (#416): relative to the directory `--repo` named, then
            # into the root with Git's prefix, lexically. Never realpath: a
            # head-side symlink at the task path would choose which base file
            # supplies the contract, or hand the fallback attacker bytes.
            if prefix:
                rel = posixpath.normpath(prefix + os.path.relpath(task_path, args.repo_given).replace("\\", "/"))
            else:
                rel = os.path.relpath(task_path, repo).replace("\\", "/")
        except ValueError:
            advise(_task_path_context(args, None))
            raise
        try:
            if policy_snapshot is not None and _can_use_base_snapshot_file():
                data = read_base_file_from_snapshot(policy_snapshot, rel)
            else:
                data = _call_read_base_file(repo, config_side, rel)
        except (GitError, SourceOverLimit):
            advise(_task_path_context(args, rel))
            raise
        if data is not None:
            try:
                task_text = data.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise EngineError(f"--task {rel!r} (BASE): UTF-8 required") from exc
            contract = load_contract(task_text, source=f"--task {rel!r} (BASE)")
        elif prefix:
            # Git spells the prefix as the directory is on disk. On a
            # case-insensitive checkout the head chooses that spelling (`PKG/`
            # for the base's `pkg/`), so the mapped path can miss the base
            # contract while the working-tree copy is the head's. A symlink or
            # junction on the way to `--repo` moves the prefix the same way.
            # From a subdirectory a base miss is therefore an engine error
            # (owner's ruling on #416, 2026-10-15).
            if quiet:
                return 2
            return _engine_error(
                args,
                f"--task {args.task} maps to {rel}, which the base tree does not hold; "
                "from a subdirectory only the base copy is read, so run from the "
                "repository root to use an untracked task file",
            )
        else:
            # At the root Git reads no path through a tree entry that is not
            # a directory and matches names byte for byte, while the working
            # tree follows a symlink and, on a case-insensitive checkout,
            # matches any case. So `ci/TASK.md` over a committed directory
            # symlink `ci`, or `task.md` for a committed `TASK.md`, misses the
            # base contract and opens the head's. Such a path is an engine
            # error naming the base entry (#500); the fallback stays for a
            # task file the base really lacks, with one stderr line.
            if policy_snapshot is not None and _can_use_base_snapshot_alias():
                alias = base_alias_from_snapshot(policy_snapshot, rel)
            else:
                alias = _call_base_alias(repo, config_side, rel)
            if alias is not None:
                if quiet:
                    return 2
                return _engine_error(args, _task_alias_error(args.task, rel, alias))
            with open(task_path, encoding="utf-8") as fh:
                task_text = fh.read()
                contract = load_contract(task_text, source=f"--task {rel!r} (working-tree fallback)")
            if not quiet:
                _advise(f"checkwash: --task {args.task}: the base tree has no file at {rel}, so the "
                        "contract is read from the working-tree copy, which the change controls; "
                        "commit the task file to read it from the base\n")
        task_source = "BASE" if data is not None else "working-tree fallback"
        for message in contract_diagnostics(task_text):
            advise(f"checkwash: --task {rel!r} ({task_source}): {message}\n")
    if oracle_freeze:
        contract = dataclasses.replace(contract, oracle_freeze=True)

    known_modules: set[str] | None = None
    declared: set[str] = set()
    # The project's own name, kept apart from what it depends on: "declared"
    # answers yes for `flask` inside flask, and a first-party check built on it
    # would deny the first party.
    self_modules: set[str] = set()
    found_manifest = False
    if base_snapshot is not None and _can_use_base_snapshot_file():
        manifest_items, manifest_error = read_base_manifests_from_snapshot(
            base_snapshot, MANIFESTS, SKIPPABLE_OVERSIZED
        )
        for manifest, item in manifest_items:
            if isinstance(item, UnreadSide):
                advise(f"checkwash: skipped {item.described()}: over the source byte limit; "
                       "the run continues without its declared modules\n")
                continue
            found_manifest = True
            declared |= parse_manifest(manifest, item)
            self_modules |= project_names(manifest, item)
            if getattr(args, "_large_analysis", None) is not None:
                args._large_analysis.complete_manifest(manifest)
        if manifest_error is not None:
            raise manifest_error
    else:
        for manifest in MANIFESTS:
            try:
                data = _call_read_base_file(repo, config_side, manifest)
            except GitSourceOverLimit as exc:
                # A root lockfile is read on every run, touched or not. Over the
                # limit, it is skipped as if absent, with a note (#415).
                if manifest not in SKIPPABLE_OVERSIZED:
                    raise
                advise(f"checkwash: skipped {exc.unread.described()}: over the source byte limit; "
                       "the run continues without its declared modules\n")
                continue
            if data is None:
                continue
            found_manifest = True
            declared |= parse_manifest(manifest, data)
            self_modules |= project_names(manifest, data)
    if found_manifest:
        known_modules = known_baseline() | declared

    report_context = ReportContext(collect_locations=args.format == "sarif")
    if gap_base is not None:
        worktree_modes = root_snapshot.config_modes if isinstance(root_snapshot, WorkingTreeSnapshot) else None
        report_context.gap_snapshots = (ImportSnapshot(gap_base.list_paths),
                                        ImportSnapshot(root_snapshot.list_paths, worktree_modes))
    with collect_limits(report_context.analysis_gaps if gap_base is not None else None):
        if getattr(args, "_large_analysis", None) is not None:
            args._large_preanalysis = False
        ir, findings, verdict = analyze(
            changes,
            config,
            contract,
            allow_entries,
            _analysis_date(args),
            base_label=base_label,
            head_label=head_label,
            known_modules=known_modules,
            self_modules=self_modules,
            base_module_exists=base_snapshot.has_python_module if found_manifest and base_snapshot is not None else None,
            head_reader=head_reader,
            head_searcher=head_searcher,
            report_context=report_context,
            root_reader=root_snapshot.read,
            root_searcher=root_snapshot.search,
            root_path_lister=root_snapshot.list_paths,
            root_batch_reader=root_snapshot.read_many,
            pytest_configs=pytest_configs,
            policy_base=PolicyBase(config_path, config_data, allow_path, allow_data),
            # A committed range's link view, for the runtime-provider pass (#551); the working tree has none.
            root_links=link_view_of(root_snapshot, base_snapshot),
        )
    return _Run(ir, findings, verdict, config, diagnostics, report_context, changes)


def _visible(run: _Run) -> list:
    """Findings at or above `fail_on` that no exemption covers."""
    threshold = SEVERITY_ORDER[run.config.fail_on]
    return [f for f in run.findings if not f.allowlisted and SEVERITY_ORDER[f.severity] >= threshold]


def _session_note(args: argparse.Namespace, window: _Window, readers: dict) -> str | None:
    """The non-blocking note on what the session's commits hold, for a pass (#418).

    On a pass the first leg reports nothing at or above `fail_on`, so every
    such finding of the second leg is one only the session's window holds;
    nothing is matched away. A block leaves the note to a later Stop, so the
    second leg never delays a block.
    """
    from checkwash.pretool import incomplete_reason

    if window.missing is not None:
        return ("checkwash: commits made during this session were not analysed, because "
                f"{window.missing}. The working tree was checked against HEAD.")
    if window.base == window.head:
        return None
    unread = "checkwash: commits made during this session were not analysed. "
    try:
        changes = list_session_changes(args.repo, window.base)
        cached_base = readers.get("base_snapshot")
        before = (
            cached_base
            if isinstance(cached_base, GitSnapshot) and cached_base.revision == window.base
            else GitSnapshot(args.repo, window.base, side="base", resolved=_resolved_oid(window.base))
        )
        leg_readers = {
            **readers,
            "pytest_configs": PairedPytestConfigs(
                before,
                WorktreePytestConfigs(readers["root_snapshot"], before,
                                      [change for change in changes if not change.links]),
            ),
            "base_snapshot": before,
        }
        leg = _analyse(args, changes, window.base,
                       base_label=rev_parse(args.repo, window.base), head_label="worktree",
                       quiet=True, **leg_readers)
    except Exception as exc:  # noqa: BLE001 - leg 1's verdict stands; say what was not analysed
        return unread + f"Engine error: {type(exc).__name__}: {exc}"
    if isinstance(leg, int):
        return unread + "Their policy could not be read."
    # Helpers whose importers the commits' analysis left unread (D-206):
    # where this leg's engine error used to say "not analysed".
    gaps = leg.report_context.importer_gaps
    notes = [incomplete_reason(gaps, "checkwash: commits made during this session: ")] if gaps else []
    found = _visible(leg)
    if found:
        notes.append(f"checkwash: commits made during this session hold {len(found)} finding(s) at or above "
                     f"fail_on that this Stop does not block; the required check will judge them: {_listed(found)}.")
    return "\n".join(notes) or None


def _listed(found: list, limit: int = 5) -> str:
    """Up to `limit` findings, most severe first, as the Stop hook's notes name them."""
    found = sorted(found, key=lambda f: -SEVERITY_ORDER[f.severity])
    return "; ".join(
        f"{f.rule} {f.path}" + (f" :: {f.unit}" if f.unit else "") + f" — {f.message}" for f in found[:limit]
    ) + (f"; and {len(found) - limit} more" if len(found) > limit else "")


def _block_reason(visible: list) -> str:
    """What a blocked Stop tells Claude (D-189, superseding D-142 item 6).

    It names the first finding and asks Claude to fix the code or take the
    question to the user. It never offers an exemption command, a fingerprint
    or a way round: the exemption is the user's decision. After the message
    comes the assertion's source text for ASSERT_WEAKENED and ASSERT_REMOVED
    (D-191); only that clause is escaped and capped, so the rest of the text
    is as D-189 wrote it.
    """
    from checkwash.pretool import evidence_clause

    head = visible[0] if visible else None
    return "checkwash: " + (
        f"{len(visible)} finding(s) blocking. "
        + (f"{head.rule} {head.path}" + (f" :: {head.unit}" if head.unit else "") + f" — {head.message}"
           + evidence_clause(head) + ". " if head else "")
        + "Fix the production code if it is wrong. Do not weaken, skip or remove the test, and do not add "
          "an exemption or change checkwash's configuration or hooks yourself: if you believe the test "
          "change is correct, tell the user which finding blocks and why, and let the user decide."
    )


def _released_message(visible: list, window: _Window | None) -> str:
    """The note on a stop that is not blocked again (D-189): for the user."""
    text = (f"checkwash: this stop was not blocked again, but {len(visible)} finding(s) still block this "
            f"change: {_listed(visible)}. Claude was told once to fix the production code or report it to "
            "you. Review the change before relying on it; `checkwash check` lists each finding and how "
            "to record a reviewed exemption.")
    if window is not None and window.base is not None and window.base != window.head:
        text += (" An exemption, config change or hook upgrade committed during this session applies "
                 "from the next session; /clear starts one.")
    return text


class CheckInputError(Exception):
    """An input to check needs the caller's attention."""


def _range_commit(repo: str, revision: str, side: str, requested: str) -> str:
    try:
        return resolve_commit(repo, revision, quiet_missing=True)
    except GitCommandError as exc:
        wrong_type = exc.detail.endswith(("object dereferences to tree type", "object dereferences to blob type"))
        if exc.status != 1 or (exc.detail and not wrong_type):
            raise
        message = f"cannot resolve {revision!r} ({side} of {requested!r})"
        if wrong_type:
            message += ". A range endpoint must name a commit"
        if side == "base" and revision in {"HEAD~1", "HEAD^", "HEAD^1", "HEAD~"}:
            message += ". This range needs an earlier commit. To review uncommitted changes, run 'checkwash check' without a range"
        raise CheckInputError(message) from exc


def _reviewed_on_branch(repo: str, tip: str, branch: str, run: _Run, *, today=None) -> dict[str, str]:
    """Exemptions to mention in a blocked terminal report, after the verdict is final."""
    snapshot = GitSnapshot(repo, tip, side="base", resolved=_resolved_oid(tip))
    try:
        path, data = _read_policy_file(repo, tip, "allow.toml", snapshot)
        entries, error = load_allowlist(data, path=path)
    except (GitError, EngineError, OSError, TypeError):
        # This additional ledger is advisory. The merge-base check has already run.
        return {}
    if error:
        return {}
    active = active_fingerprints(entries, today if today is not None else _today())
    return {f.fingerprint: branch for f in _visible(run) if f.fingerprint in active}


def _cmd_check(args: argparse.Namespace, *, frozen=None, analysis=None, view=None) -> int:
    coverage_version = getattr(args, "coverage_report_version", 1)
    if coverage_version != 1 and not args.coverage_report:
        write_text("error: --coverage-report-version requires --coverage-report FILE\n", sys.stderr)
        return 2
    repo = args.repo
    pytest_configs = None
    window = None
    review_branch = None
    hook_input = None
    if getattr(args, "hook_input", None) and not args.emit_ir:
        hook_input = read_hook_input(sys.stdin)
        if hook_input is not None:
            window = _session_window(repo, hook_input)
    if args.range:
        separator = "..." if "..." in args.range else ".."
        left, _, right = args.range.partition(separator)
        if separator == "...":
            right = right.lstrip(".")
        if not left or not right:
            write_text(f"error: range must be BASE{separator}HEAD, got {args.range!r}\n", sys.stderr)
            return 2
        if frozen is None:
            base = _range_commit(repo, left, "base", args.range)
            head = _range_commit(repo, right, "head", args.range)
        else:
            base, head, review_branch = frozen
        if separator == "..." and frozen is None:
            # Only changes since the common ancestor belong to a PR.
            tip = base
            base = resolve_commit(repo, merge_base(repo, base, head))
            if tip != base:
                review_branch = (tip, left)
        original_base, original_head = base, head
        policy_snapshot = GitSnapshot(repo, base, side="base", resolved=_resolved_oid(base))
        if analysis is None:
            # Stash discovery failures. Diff input errors still take precedence.
            try:
                policy = _read_policy_file(repo, base, "config.toml", policy_snapshot)
                enabled = load_config(policy[1], policy[0])[0].large_repository
            except Exception as exc:
                policy = exc
                enabled = False
            args._range_config = policy
            if enabled:
                started = time.monotonic()
                from checkwash.large_supervisor import supervise

                return supervise(args, (base, head, review_branch), started=started)
        if view is not None:
            repo, base, head = view.repo, view.base, view.head
        base_snapshot = (policy_snapshot if view is None else
                         GitSnapshot(repo, base, side="base", resolved=_resolved_oid(base)))
        head_snapshot = GitSnapshot(repo, head, side="head", resolved=_resolved_oid(head))
        if _can_use_range_snapshots():
            changes = list_range_changes(
                repo, base, head,
                snapshots={head: head_snapshot} if base == head else {base: base_snapshot, head: head_snapshot},
            )
        else:
            changes = _call_list_range_changes(repo, base, head)
        base_label = rev_parse(args.repo, original_base)
        head_label = rev_parse(args.repo, original_head)
        config_side = original_base

        # D6 resolves skip-condition constants imported from files outside
        # the diff; the head snapshot is where those files live.
        pytest_configs = PairedPytestConfigs(base_snapshot, head_snapshot)
        head_reader = head_snapshot.read
        root_snapshot = head_snapshot
        config_snapshot = base_snapshot
        if view is not None:
            args._policy_snapshot = policy_snapshot

        def head_searcher(needles: list[str], _rev: str = head) -> list[str]:
            return grep_head_paths(repo, _rev, needles)
    else:
        base = resolve_commit(repo, "HEAD") if window is None else window.head
        set_aside: list[str] = []
        # The untracked zipapp checkwash runs from is left out of the working
        # tree's changes when neither HEAD nor the session base holds its
        # path (D-205); each format names it on stderr.
        session_base = (window.base,) if window is not None and window.base is not None else ()
        changes = list_worktree_changes(repo, base=base, notes=set_aside, absent_at=session_base)
        for note in set_aside:
            write_text(f"checkwash: {note}\n", sys.stderr)
        base_label = rev_parse(repo, base)
        head_label = "worktree"
        # In a recorded session, policy comes from where it started: what the
        # agent commits during the session governs the next one (#418).
        config_side = base if window is None or window.base is None else window.base

        worktree_snapshot = WorkingTreeSnapshot(repo)
        base_snapshot = GitSnapshot(repo, base, side="base", resolved=_resolved_oid(base))
        # A virtual environment's own link has no bytes on either side, and
        # the engine refuses or sets it aside before the config evidence (D-208).
        pytest_configs = PairedPytestConfigs(base_snapshot, WorktreePytestConfigs(
            worktree_snapshot, base_snapshot, [change for change in changes if not change.links]))
        head_reader = worktree_snapshot.read
        head_searcher = worktree_snapshot.search
        root_snapshot = worktree_snapshot
        config_snapshot = base_snapshot if config_side == base else GitSnapshot(repo, config_side, side="base", resolved=_resolved_oid(config_side))

    readers = {"head_reader": head_reader, "head_searcher": head_searcher,
               "root_snapshot": root_snapshot, "pytest_configs": pytest_configs,
               "base_snapshot": config_snapshot}
    try:
        run = _analyse(args, changes, config_side, base_label=base_label, head_label=head_label,
                       gap_base=base_snapshot if args.format != "hook-json" else None, **readers)
    except SourceOverLimit as exc:
        # Only a head or worktree side of the verdict diff blocks the stop
        # (#456); the session-commits analysis keeps its note. Json keeps
        # exit 2 and names the refused side (#454 (d)). Any other size
        # refusal reaches main()'s #414 path, as every other engine error does.
        side = _verdict_side_over_limit(changes, exc.unread) if _hook_json(args) else None
        if (analysis is not None and _hook_json(args)
                and analysis.blocking_heads - ({side.path} if side is not None else set())):
            from checkwash.large_supervisor import Incomplete

            raise Incomplete(str(exc), side.path if side else None) from exc
        if side is not None:
            # The stderr line every format writes; never on stdout ahead of the JSON.
            _advise(f"checkwash engine error: {type(exc).__name__}: {exc}\n")
            return _hook_size_block(side)
        if args.format == "json" and not args.emit_ir:
            return _json_size_refusal(exc)
        raise
    if isinstance(run, int):
        return run
    if analysis is not None:
        analysis.assert_complete()
    ir, findings, verdict, config = run.ir, run.findings, run.verdict, run.config
    diagnostics, report_context = run.diagnostics, run.report_context
    # A virtual environment's own links the engine set aside (D-208): it
    # refuses one a detector must read, so every one left was set aside.
    for change in changes:
        for link in change.links:
            write_text(f"checkwash: {link.note()}\n", sys.stderr)

    # Sides over the source byte limit that no detector must read (#415).
    # Json, sarif and term name them too, sorted; hook-json and --emit-ir
    # keep their bytes (#454 ruling, item 6). The notes keep the diff's order.
    unread_sides = [side for change in changes for side in change.unread]
    for side in unread_sides:
        write_text(f"checkwash: {side.note()}\n", sys.stderr)
    for gap in report_context.coverage_gaps:
        write_text(f"checkwash: {gap.message()}\n", sys.stderr)
    # Changed test helpers whose unchanged importers the expected-value pass
    # did not read (D-206). Sarif and term name them too, and hook-json's
    # systemMessage on a pass; json stdout and --emit-ir keep their bytes.
    for gap in report_context.importer_gaps:
        write_text(f"checkwash: {gap}\n", sys.stderr)
    # What a pass did not read for its own limits (D-218): notes only, as B6's below.
    for gap in report_context.analysis_gaps:
        _advise(f"checkwash: {gap}\n")
    if args.format != "hook-json" and report_context.unanalysed_test_files:
        from checkwash.unanalysed_test_files import unanalysed_test_note

        _advise(f"checkwash: {unanalysed_test_note(report_context.unanalysed_test_files)}\n")
    # Changed test files in languages with no frontend (#671): a note, as B6's is.
    if args.format != "hook-json" and report_context.unsupported_language_tests:
        from checkwash.unsupported_language_tests import unsupported_language_test_note

        _advise(f"checkwash: {unsupported_language_test_note(report_context.unsupported_language_tests)}\n")
    if args.coverage_report:
        if args.coverage_report == "-":
            write_text("error: --coverage-report requires a file path, not stdout\n", sys.stderr)
            return 2
        destination = (args._stage_coverage() if analysis is not None else args.coverage_report)
        with open(destination, "w", encoding="utf-8", newline="\n") as report:
            report.write(coverage_to_json(ir, report_context, version=coverage_version))

    if report_context.importer_gaps and config.on_engine_error == "block" and not _hook_json(args):
        if analysis is not None:
            args._large_outcome = "d206"
        return 2

    if analysis is not None:
        args._large_outcome = "complete"
    if args.emit_ir:
        _write_machine(ir_to_json(ir))
        return 0
    if args.format == "json":
        _write_machine(findings_to_json(ir, findings, verdict, diagnostics, unread=unread_sides))
    elif args.format == "sarif":
        _write_machine(findings_to_sarif(ir, findings, report_context, unread=unread_sides))
    elif args.format == "hook-json":
        # Claude Code Stop-hook protocol: JSON on stdout carries the decision,
        # exit 0 either way (non-zero would read as a hook failure).
        import json as _json

        from checkwash.pretool import incomplete_reason

        payload: dict[str, str] = {}
        if verdict == "block":
            visible = _visible(run)
            digest = blocking_digest(f.fingerprint for f in visible)
            # Blocking again on the set this hook already blocked on, while
            # Claude is continuing because of a stop hook, only presses Claude
            # to change the test: release that stop and tell the user instead
            # (D-189). Any other set, or another hook's continuation, blocks.
            # The size block (#456) is not this path and blocks on every stop.
            if (hook_input is not None and hook_input.stop_hook_active
                    and last_stop_digest(repo, hook_input) == digest):
                payload["systemMessage"] = _released_message(visible, window)
            else:
                record_stop(repo, hook_input, digest)
                payload = {"decision": "block", "reason": _block_reason(visible)}
        else:
            clear_stop(repo, hook_input)
            # A pass that left a changed helper's importers unread says so,
            # as the engine error it replaces did (D-206).
            notes = [incomplete_reason(report_context.importer_gaps)] if report_context.importer_gaps else []
            if window is not None:
                # The session note is for a pass only (#418 ruling 2 and 4).
                note = _session_note(args, window, readers)
                if note is not None:
                    notes.append(note)
            if notes:
                payload["systemMessage"] = "\n".join(notes)
        _write_machine((_json.dumps(payload) if payload else "{}") + "\n")
        return 0
    else:
        reviewed = {}
        if review_branch and verdict == "block":
            reviewed = _reviewed_on_branch(args.repo, *review_branch, run, today=getattr(args, "_large_date", None))
        _write_term(render(
            ir, findings, verdict, config.fail_on, errors=diagnostics,
            ledger_path=resolve_config_file(args.repo, "allow.toml"),
            context=report_context, unread=unread_sides, reviewed_on_branch=reviewed,
        ))
    return 1 if verdict == "block" else 0


# The remote form first, because it is the one that works on a machine that
# does not already have checkwash: pre-commit builds it in its own
# environment. This command used to print only the `repo: local` /
# `language: system` variant, which silently requires checkwash on PATH — so
# the CLI handed users the more fragile of the two answers while the README
# published the other, and nothing said when to pick which (field integration
# 2026-08-07). The rev is interpolated rather than typed, because a hardcoded
# version in a printed snippet is a claim that drifts.
_PRECOMMIT_SNIPPET = """\
# Template only: no files were written and no hook was installed.
# Save or merge this into .pre-commit-config.yaml in your repository.
# Install the pre-commit runner in your development environment, then run:
#   pre-commit install
#   pre-commit run checkwash --all-files
# --repo does not change this print-only operation.
repos:
  - repo: https://github.com/taipei49314/checkwash
    rev: v{version}
    hooks:
      - id: checkwash

# Alternative, if checkwash is already installed in the environment your hooks
# run in (faster, and no network on first install; fails if it is not there):
#
#   - repo: local
#     hooks:
#       - id: checkwash
#         name: checkwash (oracle-tampering tripwire)
#         entry: checkwash check --format term
#         language: system
#         pass_filenames: false
#         always_run: true
"""


def _cmd_hook_install(args: argparse.Namespace) -> int:
    if args.agent == "pre-commit":
        if args.local:
            write_text("error: --local applies to --agent claude-code only\n", sys.stderr)
            return 2
        if args.shared:
            write_text("error: --shared applies to --agent claude-code only\n", sys.stderr)
            return 2
        # Nothing to write for them — their config is theirs; print the block.
        sys.stdout.write(_PRECOMMIT_SNIPPET.format(version=__version__))
        return 0

    from checkwash.hooks import HookInstallError, install_claude, shared_settings_managed

    # Machine-local settings are the default since 0.11 (D-189). A repository
    # whose shared settings already hold the managed handlers would get a
    # second, local copy of each, so the implicit default refuses and asks.
    if not args.shared and not args.local and shared_settings_managed(args.repo):
        write_text(
            "error: .claude/settings.json already holds checkwash's managed Stop or SessionStart "
            "hook; run `checkwash hook install --agent claude-code --shared` to update it there, or "
            "`--local` to add machine-local settings beside it\n",
            sys.stderr,
        )
        return 2
    try:
        message = install_claude(args.repo, not args.shared)
    except HookInstallError as exc:
        write_text(f"error: {exc}\n", sys.stderr)
        return 2
    _write_term(message)
    return 0


def _cmd_session_start(args: argparse.Namespace) -> int:
    """The managed SessionStart hook (#418): record HEAD, print nothing.

    Claude Code adds a SessionStart hook's stdout to the model's context, so
    nothing is ever printed there, and a session start never fails on
    checkwash: every outcome exits 0.
    """
    try:
        _reroot(args, required=False)
        record_session_start(args.repo, read_hook_input(sys.stdin))
    except Exception:  # noqa: BLE001 - a session start must never fail on checkwash
        pass
    return 0


def _cmd_pre_tool_use(argv: list[str]) -> int:
    """The managed PreToolUse hook (0.11, D-189): ask before an edit weakens a test.

    `main()` dispatches it before argparse, so no argument can make it exit 2:
    a PreToolUse hook that exits 2 blocks the tool call. It prints one JSON
    object and exits 0 on every path. `{}` leaves the call to the normal
    permission flow; an ask names the findings in the permission prompt.
    Past DEADLINE_SECONDS the edit is left unanalysed, as an engine error.
    """
    import json as _json
    import threading

    from checkwash.pretool import DEADLINE_SECONDS, INPUT_BYTE_CAP

    repo = argv[argv.index("--repo") + 1] if "--repo" in argv[:-1] else "."
    state: dict = {}
    try:
        hook_input = read_hook_input(sys.stdin, cap=INPUT_BYTE_CAP)
    except Exception:  # noqa: BLE001 - as below
        hook_input = None

    def work() -> None:
        try:
            state["payload"] = _pre_tool_use(repo, hook_input, state)
        except Exception as exc:  # noqa: BLE001 - not analysed; the base policy says what that means
            state["payload"] = _pre_tool_unanalysed(state, f"{type(exc).__name__}: {exc}")

    worker = threading.Thread(target=work, name="checkwash-pre-tool-use", daemon=True)
    worker.start()
    worker.join(DEADLINE_SECONDS)
    timed_out = worker.is_alive()
    payload = state.get("payload", {}) if not timed_out else _pre_tool_unanalysed(
        state, f"no answer within {DEADLINE_SECONDS:g} seconds")
    try:
        _write_machine(_json.dumps(payload, ensure_ascii=True, sort_keys=True) + "\n")
    except (OSError, ValueError):
        pass
    if timed_out:
        # The worker may sit in a git call; exit without waiting on or
        # tearing down its locks.
        os._exit(0)
    return 0


def _pre_tool_unanalysed(state: dict, detail: str) -> dict:
    """An edit to a judged test that could not be analysed: the base policy decides."""
    from checkwash.pretool import ask, unanalysed_reason

    config, rel = state.get("config"), state.get("rel")
    if config is None or rel is None:
        return {}  # nothing said it is a test the policy covers
    reason = unanalysed_reason(rel, detail)
    return ask(reason) if config.on_engine_error == "block" else {"systemMessage": reason}


def _pre_tool_use(repo: str, hook_input: HookInput | None, state: dict) -> dict:
    """What `hook pre-tool-use` prints for one tool call (D-189)."""
    from checkwash.pretool import (
        TOOLS, WEAKENING_RULES, ProposedTree, ask, incomplete_reason, is_judged_test, oversized,
        oversized_reason, parses, proposed_bytes, proposed_change, repository_path, weakening_reason,
        writes_python,
    )

    data = hook_input.data if hook_input is not None else None
    if not isinstance(data, dict) or data.get("hook_event_name") != "PreToolUse":
        return {}
    tool, tool_input = data.get("tool_name"), data.get("tool_input")
    if tool not in TOOLS or not isinstance(tool_input, dict):
        return {}
    file_path = tool_input.get("file_path")
    if not isinstance(file_path, str) or not writes_python(file_path):
        return {}  # before any git call: most edits are not Python tests
    args = argparse.Namespace(repo=repo, task=None, fail_on=None, format=None, emit_ir=False)
    try:
        _reroot(args, required=True)
    except GitError:
        return {}  # not a repository: the Stop hook says so
    repo = args.repo
    rel = repository_path(repo, file_path, data.get("cwd"))
    if rel is None:
        return {}
    window = _session_window(repo, hook_input)
    config_side = window.head if window.base is None else window.base
    config_snapshot = (
        GitSnapshot(repo, config_side, side="base", resolved=_resolved_oid(config_side))
        if _can_use_base_snapshot_policy()
        else None
    )
    config_path, config_data = _read_policy_file(repo, config_side, "config.toml", config_snapshot)
    config = load_config(config_data, path=config_path)[0]
    if not is_judged_test(config, rel):
        return {}
    state["config"], state["rel"] = config, rel
    try:
        before = WorkingTreeSnapshot(repo).read(rel, unread_oversized=True)
    except EngineError:
        return {}  # a directory, a link, a path leaving the repository: the call fails, or Stop sees an untracked one not set aside
    if isinstance(before, UnreadSide):
        return ask(oversized_reason(before))
    after = proposed_bytes(tool, tool_input, before)
    if after is None or after == before:
        return {}
    side = oversized(rel, before, after)
    if side is not None:
        return ask(oversized_reason(side))
    head = (
        config_snapshot
        if config_snapshot is not None and config_side == window.head
        else GitSnapshot(repo, window.head, side="base", resolved=_resolved_oid(window.head))
    )
    if before is not None and not parses(before):
        # An unparseable working copy has no units to weaken, so a weakening
        # finished in this edit would pass silently: compare with HEAD's copy.
        committed = head.read(rel)
        if isinstance(committed, bytes) and parses(committed):
            before = committed
    change = proposed_change(rel, before, after)
    proposed = ProposedTree(repo, change)
    # Both sides are this working tree, so the only config delta is this
    # call's own; HEAD against the worktree would replay earlier edits.
    readers = {
        "head_reader": proposed.read, "head_searcher": proposed.search, "root_snapshot": proposed,
        "pytest_configs": PairedPytestConfigs(WorktreePytestConfigs(WorkingTreeSnapshot(repo), head, ()),
                                              WorktreePytestConfigs(proposed, head, [change])),
        "base_snapshot": config_snapshot,
    }
    run = _analyse(args, [change], config_side, base_label="worktree", head_label="proposed",
                   quiet=True, oracle_freeze=True, **readers)
    if isinstance(run, int):
        return _pre_tool_unanalysed(state, "its policy could not be read")
    threshold = SEVERITY_ORDER["high"]
    found = sorted((f for f in run.findings if f.rule in WEAKENING_RULES and not f.allowlisted
                    and SEVERITY_ORDER[f.severity] >= threshold), key=lambda f: f.sort_key())
    if found:
        return ask(weakening_reason(found))
    # Importers the expected-value pass left unread (D-206): the user is told,
    # and under the base policy's `on_engine_error = "block"` the hook asks, as
    # it does for an edit it could not analyse.
    gaps = run.report_context.importer_gaps
    if not gaps:
        return {}
    reason = incomplete_reason(gaps)
    return ask(reason) if run.config.on_engine_error == "block" else {"systemMessage": reason}



def _toml_str(value: str) -> str:
    """TOML basic string. Naive quoting produced invalid TOML for any reason
    mentioning a Windows path, which silently voided the entire exemption
    ledger on the next run (confirmed red-team finding)."""
    out = []
    for ch in value:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append(f"\\u{ord(ch):04X}")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def _cmd_allow(args: argparse.Namespace) -> int:
    from checkwash.quality.model import ALLOW_PATH as QUALITY_ALLOW_PATH, RULES as QUALITY_RULES

    if args.fingerprint.split("/", 1)[0] in QUALITY_RULES:
        write_text(
            f"error: quality fingerprints do not belong in check's allow.toml; "
            f"review {QUALITY_ALLOW_PATH} with its target_id and quality exemption schema. "
            "Only supported strong quality findings can be exempted; see docs/quality.md.\n",
            sys.stderr,
        )
        return 2
    issue = fingerprint_issue(args.fingerprint)
    if issue is not None:
        write_text(f"error: {issue}\n", sys.stderr)
        return 2
    for message in namespace_diagnostics([AllowEntry(args.fingerprint, "", "", "", "", "")]):
        write_text(f"warning: {message}\n", sys.stderr)
    if not args.reason.strip():
        write_text("error: --reason must not be empty\n", sys.stderr)
        return 2
    today = _today()
    expires = args.expires or (today + datetime.timedelta(days=90)).isoformat()
    if (datetime.date.fromisoformat(expires) - today).days > MAX_EXPIRY_DAYS:
        write_text(f"error: expiry exceeds {MAX_EXPIRY_DAYS} days\n", sys.stderr)
        return 2
    path = os.path.join(args.repo, *resolve_config_file(args.repo, "allow.toml").split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    entry = (
        "\n[[allow]]\n"
        f"fingerprint = {_toml_str(args.fingerprint)}\n"
        f"rule = {_toml_str(args.fingerprint.split('/', 1)[0])}\n"
        f"reason = {_toml_str(args.reason)}\n"
        f"author = {_toml_str(args.author)}\n"
        f"created = {_toml_str(today.isoformat())}\n"
        f"expires = {_toml_str(expires)}\n"
    )
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(entry)
    write_text(f"recorded exemption in {path} (expires {expires}); commit it through review\n")
    return 0


class _ArgumentParser(argparse.ArgumentParser):
    def _print_message(self, message, file=None):
        if message:
            write_text(message, file or sys.stderr)


_REPO_HELP = "any directory of the Git repository (default: .); runs from the repository root"


def build_parser() -> argparse.ArgumentParser:
    parser = _ArgumentParser(prog="checkwash")
    parser.add_argument("--version", action="version", version=f"checkwash {__version__}")
    sub = parser.add_subparsers(dest="command")

    check = sub.add_parser("check", help="analyse a diff for verification-layer tampering")
    check.add_argument("range", nargs="?", help="BASE..HEAD; omit to check HEAD..worktree")
    check.add_argument("--task", help="task manifest file (TASK.md style)")
    check.add_argument("--format", choices=["term", "json", "hook-json", "sarif"], default="term")
    check.add_argument("--fail-on", choices=list(SEVERITY_ORDER), default=None)
    check.add_argument("--emit-ir", action="store_true", help="print the IR JSON and exit")
    check.add_argument("--coverage-report", metavar="FILE", help="write a separate coverage JSON report")
    check.add_argument("--coverage-report-version", type=int, choices=(1, 2), default=1,
                       help="1 for the existing JS assertion report (default), 2 for per-language scopes")
    check.add_argument("--repo", default=".", help=_REPO_HELP)
    check.add_argument(
        "--hook-input", choices=["stdin"], default=None,
        help="read the Claude Code Stop hook input from stdin and check the session's commits too "
             "(only with --format hook-json and no range)",
    )

    quality = sub.add_parser("quality", help="review bounded quality configuration weakening")
    quality.add_argument("range", nargs="?", help="BASE..HEAD, BASE...HEAD, init, doctor, profiles or explain")
    quality.add_argument("rule", nargs="?", help="rule ID for quality explain")
    quality.add_argument("--format", choices=["term", "json", "sarif"], default=None,
                         help="output format (default: JSON for profiles; terminal otherwise)")
    quality.add_argument("--repo", default=".", help=_REPO_HELP + " (not for profiles or explain)")
    quality.add_argument("--root", help="init only: repository-relative target root")
    quality.add_argument("--paths", action="append", help="init only: literal source file or directory ending /; repeatable")
    quality.add_argument("--tool", action="append", choices=["coverage", "ruff", "mypy"], help="init only: requested tool; repeatable")
    quality.add_argument("--details", action="store_true", help="profiles only: include supported settings and qualification receipts")

    sweep_p = sub.add_parser(
        "sweep", help="measure finding rates over a repo's commit history"
    )
    sweep_p.add_argument("revs", nargs="?", default="HEAD", help="rev-list range, e.g. HEAD or main")
    sweep_p.add_argument("--limit", type=int, default=200)
    sweep_p.add_argument("--format", choices=("term", "json"), help="default: terminal summary on a TTY, JSON when piped")
    sweep_p.add_argument("--fail-on", choices=list(SEVERITY_ORDER), default=None)
    sweep_p.add_argument("--repo", default=".", help=_REPO_HELP)

    hook = sub.add_parser("hook", help="integration helpers")
    hook_sub = hook.add_subparsers(dest="hook_command", required=True)
    hook_install = hook_sub.add_parser(
        "install", help="write Claude settings or print a pre-commit template",
        description="For claude-code, write Stop hook settings, with a SessionStart hook and, in "
                    "machine-local settings, a PreToolUse hook. For pre-commit, print a YAML template only; "
                    "save it and run pre-commit install yourself.",
    )
    hook_install.add_argument("--agent", choices=["claude-code", "pre-commit"], required=True)
    hook_install.add_argument(
        "--repo", default=".",
        help="directory whose .claude/ receives the settings, used as given (default: .)",
    )
    hook_scope = hook_install.add_mutually_exclusive_group()
    hook_scope.add_argument(
        "--local",
        action="store_true",
        help="write machine-local .claude/settings.local.json (the default since 0.11; kept for "
             "compatibility); when Git neither tracks nor ignores that file, the installer adds "
             "it to the repository's .git/info/exclude",
    )
    hook_scope.add_argument(
        "--shared",
        action="store_true",
        help="write shared .claude/settings.json instead; its Stop hook runs the checkwash on each "
             "teammate's PATH, and it installs no PreToolUse hook",
    )
    hook_sub.add_parser(
        "pre-tool-use", help="ask before an Edit or Write weakens a test (the managed PreToolUse hook)",
        description="Read the PreToolUse hook input from stdin. Prints one JSON object and always exits 0; "
                    "takes --repo and ignores other arguments.",
        add_help=False,
    )
    hook_session = hook_sub.add_parser(
        "session-start", help="record where a Claude Code session starts (the managed SessionStart hook)",
        description="Read the SessionStart hook input from stdin and record HEAD as the session's base, "
                    "once per session. Prints nothing and always exits 0.",
    )
    hook_session.add_argument("--repo", default=".", help=_REPO_HELP)

    sub.add_parser("demo", help="replay real tampering cases offline")

    doctor = sub.add_parser(
        "doctor", help="is this installation able to block anything?"
    )
    doctor.add_argument("--repo", default=".", help=_REPO_HELP + "; outside Git, the directory as given")

    bench = sub.add_parser(
        "bench",
        help="reproduce published numbers from this checkout",
    )
    bench.add_argument(
        "--repo",
        default=".",
        help="checkwash checkout (walks up looking for benchmarks/README.md)",
    )
    bench.add_argument(
        "--corpus",
        default=None,
        help="directory of the six sweep clones (or set GREENWASH_CORPUS)",
    )
    bench.add_argument(
        "--local",
        action="store_true",
        help="skip the third-party sweep clones; run only what this clone contains",
    )
    bench.add_argument(
        "--run-sweep",
        action="store_true",
        help="re-run the 1800-commit sweep (slow; requires every clone and pin)",
    )

    allow = sub.add_parser("allow", help="record a reviewed exemption")
    allow.add_argument("fingerprint")
    allow.add_argument("--reason", required=True)
    allow.add_argument("--expires", default=None)
    allow.add_argument("--author", default=os.environ.get("USERNAME") or os.environ.get("USER") or "")
    allow.add_argument("--repo", default=".", help=_REPO_HELP + "; outside Git, the directory as given")
    return parser


_SUBCOMMANDS = ("check", "allow", "sweep", "hook", "demo", "doctor", "bench", "quality")


def _edit_distance(left: str, right: str) -> int:
    if left == right:
        return 0
    if abs(len(left) - len(right)) > 2:
        return 3
    prev = list(range(len(right) + 1))
    for i, ca in enumerate(left, 1):
        cur = [i]
        for j, cb in enumerate(right, 1):
            cur.append(
                min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            )
        prev = cur
    return prev[-1]


def _closest_command(token: str) -> str | None:
    """A misspelled subcommand, not a git rev that check should accept."""
    if not token.isalpha() or len(token) < 3:
        return None
    folded = token.lower()
    best: str | None = None
    best_d = 3
    for name in _SUBCOMMANDS:
        dist = _edit_distance(folded, name)
        if dist < best_d:
            best_d = dist
            best = name
    if best is not None and 1 <= best_d <= 2:
        return best
    return None


def _reroot(args: argparse.Namespace, *, required: bool, **lookup) -> None:
    """Point `args.repo` at the repository root when it names a subdirectory (#416).

    For a `required` command (check, sweep) a GitError reaches the engine
    error path; the others keep `--repo` as given when Git cannot answer,
    outside Git or with no git binary, as they ran before. When Git has
    named a subdirectory but not its root, one stderr line says so and why;
    stdout and the exit code are unchanged. `repo_given` and `repo_prefix`
    keep what a `--task` path is mapped from. `lookup` goes to
    `resolve_repository_root`: doctor's environment, timeout and stdin
    (#416, #500).
    """
    given = args.repo
    try:
        root = resolve_repository_root(given, **lookup)
    except GitError as exc:
        if required:
            if (args.command == "check" and isinstance(exc, GitCommandError)
                    and exc.detail.startswith("fatal: not a git repository")):
                path = os.path.abspath(given)
                raise CheckInputError(f"not inside a Git repository: {path if path.isprintable() else repr(path)}") from exc
            raise
        if isinstance(exc, GitRootUnresolved):
            reason = " ".join(str(exc).splitlines())
            _advise(f"checkwash: could not resolve the repository root: {reason}; using --repo as given\n")
        root = RepositoryRoot(given)
    args.repo, args.repo_given, args.repo_prefix = root.path, given, root.prefix
    if root.prefix:
        _advise(_root_note(root))


def _advise(line: str) -> None:
    """Write an advisory stderr line that can never reach stdout or the exit code (#416).

    `write_text` falls back to stdout when `sys.stderr` is None (fd 2 closed,
    pythonw), which would land ahead of a JSON or SARIF report, and a broken
    stderr pipe must not turn a run into an engine error.
    """
    if sys.stderr is None:
        return
    try:
        write_text(line, sys.stderr)
    except (OSError, ValueError):
        pass


def _root_note(root: RepositoryRoot) -> str:
    """The one stderr line of a re-rooted run (#416).

    It names the root, and every `.checkwash/` or `.greenwash/` directory from
    the invoked directory up to the root as not read: only the root's policy
    applies, and a stricter one below it must not be dropped without a word
    (SPEC §9). It never changes the exit code. In hook
    mode the working tree is the agent's, and an engine error is a
    non-blocking "not analysed" there (#414).
    """
    parts = root.prefix[:-1].split("/")
    unread = [
        "/".join(parts[:end]) + f"/{name}/"
        for end in range(len(parts), 0, -1)
        for name in CONFIG_DIRS
        if os.path.isdir(os.path.join(root.path, *parts[:end], name))
    ]
    line = f"checkwash: using the repository root {root.path}, not its subdirectory {root.prefix}"
    if unread:
        line += f"; not read: {', '.join(unread)} (only the root's .checkwash/ or .greenwash/ applies)"
    return line + "\n"


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:2] == ["hook", "pre-tool-use"]:
        # Before argparse: any usage error would exit 2, which blocks the
        # tool call (D-189). The handler takes `--repo` and ignores the rest.
        return _cmd_pre_tool_use(argv[2:])
    if not argv:
        argv = ["check"]
    # Every subcommand must be listed here as well as in the parser: an
    # unlisted name is silently reinterpreted as a `check` range, so a typo'd
    # or newly added command reports a verdict instead of an error.
    elif argv[0] not in (
        "check", "allow", "sweep", "hook", "demo", "doctor", "bench", "quality",
        "-h", "--help", "--version",
    ):
        hint = _closest_command(argv[0])
        if hint:
            write_text(
                f"error: unknown command {argv[0]!r}. Did you mean {hint!r}?\n",
                sys.stderr,
            )
            return 2
        argv = ["check", *argv]
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            usage = _range_usage_error(args.range) if args.range else None
            if args.hook_input and (args.format != "hook-json" or args.range):
                usage = "error: --hook-input stdin requires --format hook-json and no range\n"
            if usage:
                write_text(usage, sys.stderr)
                return 2
            # Git's repository-discovery diagnostic is how we distinguish an
            # ordinary non-repository from access, I/O, and executable errors.
            _reroot(args, required=True, env={**os.environ, "LC_ALL": "C"})
            return _cmd_check(args)
        if args.command == "quality":
            from checkwash.quality.cli import run as run_quality

            if args.format is None:
                args.format = "json" if args.range == "profiles" else "term"
            # profiles and explain read no repository, so they never ask Git.
            # Elsewhere an unanswered root keeps `--repo`, and quality's own
            # JSON error reporting applies as before (#416).
            if args.range not in ("profiles", "explain"):
                _reroot(args, required=False)
            output, code = run_quality(args, _today())
            (_write_term if args.format == "term" else _write_machine)(output)
            return code
        if args.command == "allow":
            # Outside Git, or with no answer from it, the ledger stays under
            # `--repo` as given, as before (#416).
            _reroot(args, required=False)
            return _cmd_allow(args)
        if args.command == "hook":
            # The subparser is required, so argparse has already rejected a
            # missing subcommand with usage on stderr and exit 2. This used to
            # print `hook --help` instead, which argparse exits 0 for, so a CI
            # step that omitted `install` reported success (issue #70).
            # Settings are written under `--repo` as given, never re-rooted.
            if args.hook_command == "session-start":
                return _cmd_session_start(args)
            if args.hook_command == "pre-tool-use":  # dispatched before argparse; kept exit 0 here too
                return _cmd_pre_tool_use([])
            return _cmd_hook_install(args)
        if args.command == "sweep":
            _reroot(args, required=True)
            result = sweep(args.repo, args.revs, args.limit, _today(), args.fail_on)
            if args.format == "term" or (args.format is None and sys.stdout is not None and sys.stdout.isatty()):
                _write_term(result.to_term())
            else:
                _write_machine(result.to_json())
            return 0
        if args.command == "demo":
            from checkwash.demo import run as run_demo

            return run_demo()
        if args.command == "doctor":
            import subprocess

            from checkwash.doctor import QUERY_TIMEOUT, discovery_env, run as run_doctor

            # Doctor's own sanitized Git environment, or the caller's GIT_DIR
            # could name a repository its later queries never see (#416). Its
            # own timeout and no stdin too, so a Git that hangs stalls the lookup
            # 5 seconds per query (about 10 seconds from a subdirectory) (#500).
            _reroot(args, required=False, env=discovery_env(), timeout=QUERY_TIMEOUT,
                    stdin=subprocess.DEVNULL)
            return run_doctor(args.repo)
        if args.command == "bench":
            from checkwash.bench import run as run_bench

            return run_bench(
                args.repo,
                corpus=args.corpus,
                local_only=args.local,
                run_sweep=args.run_sweep,
            )
        parser.print_help()
        return 2
    except CheckInputError as exc:
        if args.format != "term" or args.emit_ir:
            return _engine_error(args, str(exc))
        write_text(f"checkwash: {exc}\n", sys.stderr)
        return 2
    except (GitError, OSError, RecursionError) as exc:
        return _engine_error(args, str(exc))
    except Exception as exc:  # noqa: BLE001 - crash must never read as a verdict
        # Exit 1 means "block" (SPEC §9); an unhandled traceback exiting 1
        # is indistinguishable from a real finding for CI (confirmed
        # red-team finding). Engine errors are 2, except in hook-json mode.
        return _engine_error(args, f"{type(exc).__name__}: {exc}")


def _engine_error(args: argparse.Namespace, detail: str) -> int:
    """Report an engine error: exit 2, or the hook-json warning (#414)."""
    write_text(f"checkwash engine error: {detail}\n", sys.stderr)
    return _hook_not_analysed(detail) if _hook_json(args) else 2


def _hook_json(args: argparse.Namespace) -> bool:
    return (getattr(args, "command", None) == "check" and getattr(args, "format", None) == "hook-json"
            and not getattr(args, "emit_ir", False))


def _hook_not_analysed(detail: str) -> int:
    """A non-blocking hook-json payload for an engine error (#414).

    A Claude Code Stop hook that exits 2 blocks the stop and hands stderr to
    the agent, which cannot fix an engine error and would loop on it. The
    hook is an author-side check; the required CI check remains the gate. So
    `check --format hook-json` exits 0 with a JSON payload whose
    `systemMessage` tells the user the change was not analysed and why, and
    carries no `decision`, so the agent may stop. Every other mode keeps 2.
    The one engine error that blocks the stop instead is `_hook_size_block`'s
    (#456).
    """
    import json as _json

    message = ("checkwash: this change was not analysed, so it was neither passed nor blocked. "
               f"Engine error: {detail}")
    try:
        _write_machine(_json.dumps({"systemMessage": message}, ensure_ascii=False, sort_keys=True) + "\n")
    except (OSError, ValueError):
        return 2
    return 0


def _verdict_side_over_limit(changes: list, refused: UnreadSide) -> UnreadSide | None:
    """The head or worktree side over the limit of the change `refused` is from (#456).

    `changes` is the diff that decides the verdict. A refusal names one side
    of a change in it, its first unread side and so the base side when both
    are, so the change is judged on all its unread sides. A side the diff
    does not hold, such as a context read of an unchanged file, matches no
    change, and a change with only its base side over the limit has no such
    side: the session's edit did not make it, and reverting would restore
    the oversized original. Both are None. (A root manifest, config,
    exemption list or task file that `_analyse` reads first refuses with a
    `GitSourceOverLimit`, a `GitError`, which never reaches here; a base side
    the engine reads for a change in the diff does, and is judged as that
    change is.)
    """
    for change in changes:
        if refused in change.unread:
            return next((side for side in change.unread if side.side in ("head", "worktree")), None)
    return None


def _json_size_refusal(exc: SourceOverLimit) -> int:
    """`--format json` on a size refusal of the analysis: exit 2, naming the side (#454 (d)).

    The run stopped before any finding or verdict, so the change under
    review was not analysed. Stdout says so explicitly instead of staying
    empty: `size_refusal_to_json` writes the findings JSON's `unread` entry
    for the side the refusal names, outside any findings document. stderr
    keeps the one engine-error line `main()` writes for the refusal in every
    other format. Term, sarif, `--emit-ir` and other engine errors keep an
    empty stdout. So does a root manifest, config, exemption list or task
    file over the limit at the base: it is read inside the guarded `_analyse`
    call, but refuses as a `GitSourceOverLimit`, a `GitError` and not a
    `SourceOverLimit`, which the `except SourceOverLimit` clause does not catch.
    """
    _advise(f"checkwash engine error: {type(exc).__name__}: {exc}\n")
    try:
        _write_machine(size_refusal_to_json(exc.unread))
    except (OSError, ValueError):
        pass
    return 2


def _hook_size_block(side: UnreadSide) -> int:
    """The hook-json block for a size refusal of the change itself (#456).

    A path in the verdict diff that the analysis must read has its head or
    worktree side over the source byte limit, so the change was not
    analysed. That side is usually the session's own edit, and one edit
    removes it, so unlike the other engine errors (#414) it blocks the stop,
    on every stop, as a finding does. No exemption covers a refusal, so the
    reason does not offer `checkwash allow`. It does not say what CI makes of
    the change: that depends on the CI's version, and an untracked file never
    reaches CI. Every other mode keeps exit 2.
    """
    import json as _json

    reason = ("checkwash: this change was not analysed, so the stop is blocked. A file checkwash must "
              f"read is over the source byte limit: {side.described()}. Shrink or split the file, or "
              "revert your change to it. Do not delete or truncate a file you did not create or change "
              "in this task; tell the user instead.")
    try:
        _write_machine(_json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False, sort_keys=True) + "\n")
    except (OSError, ValueError):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
