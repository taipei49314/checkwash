"""IR pipeline stage 1: diff intake guards, helper importer expansion, and global surface setup."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from checkwash.change import EngineError, FileChange
from checkwash.config import Config
from checkwash.conftest_context import ConftestContext
from checkwash.gitio.snapshot import refused_link
from checkwash.gitio.link_evidence import LinkRefusal, refused_by
from checkwash.ir.model import IR, DiffGlobals
from checkwash.pyenv import known_baseline
from checkwash.report.context import ReportContext

if TYPE_CHECKING:
    import types


def _eng() -> types.ModuleType:
    mod = sys.modules.get("checkwash.engine")
    if mod is None:
        import checkwash.engine as mod
    return mod


@dataclass
class DiffIntake:
    """Prepared diff change list and guarded snapshot readers."""

    changes: list[FileChange]
    unread_changes: list[FileChange]
    root_reader: Any
    head_reader: Any
    root_batch_reader: Any
    importer_reads: int
    reviewed_root_modules: set[str]
    set_aside_helpers: set[str] = field(default_factory=set)
    # A committed range's link view, for the runtime-provider pass to run
    # through when an unchanged link stops it (#551), and the view's reader,
    # guarded; None where the caller gave no view, and the pass then has the
    # root readers alone.
    link_view: Any = None
    link_batch_reader: Any = None


@dataclass
class GlobalSurface:
    """Initial IR, DiffGlobals, runtime shadow state, and CI/collection surfaces."""

    ir: IR
    config_evidence: Any
    shadow_evidence_paths: set[str]
    resolvable: set[str] | None
    one_hop: Any
    ci_base: Any
    config_report_changes: dict[str, FileChange]
    raw_by_path: dict[str, tuple[bytes | None, bytes | None]]
    conftest_context: ConftestContext
    rename_destinations: dict[str, str]


def prepare_diff_intake(
    changes: list[FileChange],
    config: Config,
    scope_allow: list[str] | None,
    *,
    head_reader=None,
    report_context: ReportContext | None = None,
    root_reader=None,
    root_searcher=None,
    root_path_lister=None,
    root_batch_reader=None,
    root_links=None,
) -> DiffIntake:
    """Filter oversized/link changes, guard snapshot readers, and expand helper importers."""
    eng = _eng()
    allowed = scope_allow or []
    from checkwash.large_analysis import current_analysis

    if (analysis := current_analysis()) is not None:
        analysis.prepare_changes(changes, config, allowed, root_reader)
    changes, unread_changes = eng._set_aside_unread(changes, config, allowed, root_reader)
    # Absent from `changes`, a set-aside path would read as unchanged (#415).
    root_reader = eng._guard_unread_reads(root_reader, unread_changes)
    head_reader = eng._guard_unread_reads(head_reader, unread_changes)
    root_batch_reader = eng._guard_unread_reads(root_batch_reader, unread_changes, batch=True)
    # Ruling 551, question 2: in a committed range the runtime-provider pass,
    # and no other, may list and read unchanged links through the range's
    # link view (`_record_runtime_shadows`). Its reader is guarded as the
    # root batch reader is; the view itself reads no link whose target the
    # range changes, a path set aside unread among them.
    link_view = link_batch_reader = None
    if root_links is not None and root_path_lister is not None and root_batch_reader is not None:
        link_view = root_links
        link_batch_reader = eng._guard_unread_reads(root_links.read_many, unread_changes, batch=True)
    # After unread sides so #456's Stop-hook size block still wins over a refused link (D-208).
    changes, _linked = eng._set_aside_links(
        changes, config, allowed, root_reader, root_path_lister, root_batch_reader,
    )
    if report_context is not None and report_context.gap_snapshots is not None:
        # Preserve physical paths before unchanged importers are added to the diff.
        report_context.gap_base_paths = {c.path.replace("\\", "/"): (c.old_path or c.path).replace("\\", "/")
                                         for c in changes if c.synthetic is None}
    importer_changes, importer_reads, reviewed_root_modules = eng._root_importer_changes(
        changes, config, root_reader, root_searcher, root_path_lister,
    )
    changes = [*changes, *importer_changes]
    # The expected-value pass is additive and bounded: past its bounds it
    # reads none of a helper's importers and says so (D-206), but only in a
    # run that reports what it says. A run without a report context (sweep,
    # bench, demo) keeps the engine error. The root-helper channel above,
    # which reviews removed assertions, keeps its engine errors too.
    set_aside: list[str] | None = [] if report_context is not None else None
    set_aside_helpers: set[str] = set()
    changes = [
        *changes,
        *eng.expected_importer_changes(
            changes,
            config,
            root_reader,
            root_searcher,
            reviewed_root_modules,
            skipped=set_aside,
            set_aside_paths=set_aside_helpers if report_context is not None else None,
            gaps=(report_context.analysis_gaps
                  if report_context is not None and report_context.gap_snapshots is not None else None),
            snapshots=report_context.gap_snapshots if report_context is not None else None,
        ),
    ]
    if report_context is not None:
        report_context.importer_gaps.extend(set_aside)
    return DiffIntake(
        changes=changes,
        unread_changes=unread_changes,
        root_reader=root_reader,
        head_reader=head_reader,
        root_batch_reader=root_batch_reader,
        importer_reads=importer_reads,
        reviewed_root_modules=reviewed_root_modules,
        set_aside_helpers=set_aside_helpers,
        link_view=link_view,
        link_batch_reader=link_batch_reader,
    )


def _third_party_roots(
    changes: list[FileChange],
    unread_changes: list[FileChange],
    known_modules: set[str] | None,
    self_modules: set[str] | None,
) -> tuple[str, ...]:
    """Someone else's code = declared, minus the project's own name and repo top-level dirs."""
    if known_modules is None:
        return ()
    repo_roots = {
        part[:-3] if part.endswith(".py") else part
        for change in (*changes, *unread_changes)
        for part in change.path.replace("\\", "/").split("/")
    }
    return tuple(
        sorted(set(known_modules) - set(self_modules or ()) - repo_roots - known_baseline())
    )


def _resolvable_modules(
    changes: list[FileChange],
    known_modules: set[str] | None,
) -> set[str] | None:
    """Imports already present on the base side or diff paths; only new imports can be hallucinated."""
    if known_modules is None:
        return None
    resolvable = set(known_modules)
    for change in changes:
        for part in change.path.replace("\\", "/").split("/"):
            resolvable.add(part[:-3] if part.endswith(".py") else part)
    return resolvable


# The second names (`LinkedTreeView.aliases`) whose roles one run compares.
_MAX_LINK_ALIASES = 20_000


def _alias_changes_a_role(link_view, config: Config) -> bool:
    """Would a file beneath a directory link's target be a CI or runner file under the link's path alone? (#551)

    A directory link gives each file beneath its target a second path, which
    no reader lists. The pass picks the unchanged files it reads by their
    names and, for one kind, by where they lie: a path with the ci role, and
    the collection inventory's runner files (beneath `.github/workflows/` or
    `scripts/`). Where a file is such a one under both paths or under
    neither, the second path says nothing the first does not.
    `.buildkite -> ci/buildkite` makes a pipeline of
    `ci/buildkite/pipeline.yml`, which no pass would then read as one.
    """
    from checkwash.collection_inventory import _runner

    own: dict[str, tuple[bool, bool]] = {}
    for count, (alias, real) in enumerate(link_view.aliases()):
        if count >= _MAX_LINK_ALIASES:
            # Too many second names to look at: the view is not used.
            return True
        if real not in own:
            own[real] = (config.role_of(real) == "ci", _runner(real))
        if own[real] != (config.role_of(alias) == "ci", _runner(alias)):
            return True
    return False


def _record_runtime_shadows(
    g: DiffGlobals,
    changes: list[FileChange],
    unread_changes: list[FileChange],
    config: Config,
    root_path_lister,
    root_batch_reader,
    config_evidence,
    *,
    link_view=None,
    link_batch_reader=None,
) -> set[str]:
    """Evaluate runtime subject shadows, map logical-to-physical config controls, and collect evidence paths.

    The pass runs over the root readers. Where one of its batch reads is
    refused on a committed link (`refused_link`), the caller gave a link
    view and the view can be used (`LinkedTreeView.readable`: it can answer
    for every link of the tree), it runs again from the start over the
    view's lister and reader (ruling 551, question 2). So a run the root
    readers carry through is the run it was before the ruling, link view or
    not, and a run in a tree that holds any other link ends with the refusal
    it had before the ruling. So does one where a directory link gives a
    file beneath its target another role than the file's own path does
    (`_alias_changes_a_role`), and one whose second attempt is refused on a
    link again. The first attempt leaves only what the second would leave
    too: the pass returns its hits and writes nothing until it has them, the
    snapshot and the config evidence keep what they read, and its asks for
    the links the view reads are dropped from the trees' notes
    (`LinkedTreeView.begin`). A run that read through the view is settled
    when the analysis ends (`LinkedTreeView.settle`, in `engine.analyze`).
    """
    eng = _eng()

    def find(path_lister, batch_reader):
        return eng.find_runtime_subject_shadows(
            changes,
            config,
            g.third_party_roots,
            head_path_lister=path_lister,
            head_batch_reader=batch_reader,
            include_equivalent=True,
            config_evidence=config_evidence,
            shebang_free=eng._shebang_free(unread_changes),
        )

    mark = link_view.mark() if link_view is not None else None
    try:
        shadow_hits = find(root_path_lister, root_batch_reader)
    except EngineError as refusal:
        if link_view is None or link_batch_reader is None or refused_link(refusal) is None:
            raise
        try:
            readable = link_view.readable()
        except EngineError:
            # The links could not be read at all (a limit): the refusal stands.
            readable = False
        if not readable or _alias_changes_a_role(link_view, config):
            raise
        link_view.begin(refusal, mark)
        try:
            shadow_hits = find(link_view.list_paths, link_batch_reader)
        except EngineError as again:
            opaque = getattr(again, "opaque_link", None)
            if opaque is not None and not hasattr(again, "link_refusals"):
                path, reason = opaque
                refused_by(again, LinkRefusal("head", path, path, reason))
            if refused_link(again) is None:
                raise
            # Still ended by a link, one the view does not read: the refusal the run had.
            raise refused_by(refusal, *getattr(again, "link_refusals", ())) from None
    if config_evidence is not None:
        reported_hits = []
        for hit in shadow_hits:
            controls = set(hit.control_paths)
            finding_path = hit.finding_path
            contexts = []
            for logical in sorted(controls & config_evidence.changes.keys()):
                reported = config_evidence.reported_change(logical, changes)
                if reported is not None:
                    physical, context = reported
                    controls.add(physical.path)
                    contexts.append(context)
                    if finding_path == logical:
                        finding_path = physical.path
            reported_hits.append(
                replace(
                    hit,
                    finding_path=finding_path,
                    trigger="; ".join([hit.trigger, *contexts]),
                    control_paths=tuple(sorted(controls)),
                )
            )
        shadow_hits = reported_hits
    g.runtime_subject_shadows = [
        (
            hit.finding_path,
            hit.module,
            hit.before_provider,
            hit.after_provider,
            hit.test_path,
            hit.trigger,
        )
        for hit in shadow_hits
        if hit.reportable
    ]
    return {
        path
        for hit in shadow_hits
        for path in (
            hit.after_provider,
            *hit.after_chain,
            *hit.related_evidence_paths,
            *hit.control_paths,
            hit.trigger,
        )
    }


def _record_collection_and_ci_surface(
    g: DiffGlobals,
    changes: list[FileChange],
    config: Config,
    head_reader,
    root_path_lister,
    root_batch_reader,
    config_evidence,
    shadow_evidence_paths: set[str],
) -> tuple[Any, Any, dict[str, FileChange]]:
    """Compute CI base surface and record collection-inventory narrowing events."""
    eng = _eng()
    # Computed once, before anything is judged: E6 needs to know what the
    # ci surface already said, not just what this diff added to it.
    one_hop = eng._one_hop_runners(changes, config, head_reader)
    ci_base = eng._ci_base_surface(changes, config, one_hop)
    collection_events = eng.collection_inventory_changes(
        changes,
        config,
        path_lister=root_path_lister,
        batch_reader=root_batch_reader,
        config_evidence=config_evidence,
    )
    config_report_changes: dict[str, FileChange] = {}
    for path, reason in collection_events:
        reported = (
            config_evidence.reported_change(path, changes)
            if config_evidence is not None
            else None
        )
        if reported is not None:
            physical, context = reported
            path = physical.path
            reason = reason + "; " + context
            config_report_changes[path] = physical
            shadow_evidence_paths.add(path)
            if physical.old_path:
                shadow_evidence_paths.add(physical.old_path)
        g.ci_weakening_lines.append((path, reason))
    return one_hop, ci_base, config_report_changes


def initialize_global_surface(
    intake: DiffIntake,
    config: Config,
    *,
    base_label: str,
    head_label: str,
    scope_allow: list[str] | None,
    known_modules: set[str] | None,
    self_modules: set[str] | None,
    pytest_configs=None,
    root_path_lister=None,
) -> GlobalSurface:
    """Create IR + DiffGlobals and run global shadow, CI-base, and collection passes."""
    eng = _eng()
    g = DiffGlobals()
    g.scope_allow = sorted(scope_allow or [])
    if known_modules is not None:
        g.third_party_roots = _third_party_roots(
            intake.changes, intake.unread_changes, known_modules, self_modules,
        )
    ir = IR(base=base_label, head=head_label, globals=g)
    config_evidence = pytest_configs.prepare() if pytest_configs is not None else None
    shadow_evidence_paths = _record_runtime_shadows(
        g,
        intake.changes,
        intake.unread_changes,
        config,
        root_path_lister,
        intake.root_batch_reader,
        config_evidence,
        link_view=intake.link_view,
        link_batch_reader=intake.link_batch_reader,
    )
    resolvable = _resolvable_modules(intake.changes, known_modules)
    one_hop, ci_base, config_report_changes = _record_collection_and_ci_surface(
        g,
        intake.changes,
        config,
        intake.head_reader,
        root_path_lister,
        intake.root_batch_reader,
        config_evidence,
        shadow_evidence_paths,
    )
    # Cross-file oracle resolution (A5-x) parses helper files straight from
    # the change bytes, memoised — never from the loop's parse cache, so it
    # cannot depend on the order sorted() happens to visit paths in.
    raw_by_path: dict[str, tuple[bytes | None, bytes | None]] = {
        c.path.replace("\\", "/"): (c.before, c.after) for c in intake.changes
    }
    conftest_context = eng.ConftestContext(intake.changes, intake.root_reader)
    rename_destinations = {
        c.old_path.replace("\\", "/"): c.path.replace("\\", "/")
        for c in intake.changes
        if c.old_path
    }
    return GlobalSurface(
        ir=ir,
        config_evidence=config_evidence,
        shadow_evidence_paths=shadow_evidence_paths,
        resolvable=resolvable,
        one_hop=one_hop,
        ci_base=ci_base,
        config_report_changes=config_report_changes,
        raw_by_path=raw_by_path,
        conftest_context=conftest_context,
        rename_destinations=rename_destinations,
    )
