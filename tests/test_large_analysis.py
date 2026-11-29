"""D-220 source and step evidence through the committed-range engine."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

import pytest

from checkwash.change import EngineError, FileChange, SourceOverLimit, UnreadSide
from checkwash.config import Config
from checkwash.engine import _guard_unread_reads, build_ir
from checkwash.frontends.python import standin_installations as standin
from checkwash.gitio.git import list_range_changes, read_base_manifests_from_snapshot
from checkwash.gitio.snapshot import GitSnapshot
from checkwash.large_analysis import LargeAnalysisIncomplete, RangeAnalysis, optional_read
from test_issue415_oversized_sources import _commit, _repo, _write, git


def _snapshots(repo):
    base, head = (git(repo, "rev-parse", rev).decode().strip() for rev in ("HEAD^", "HEAD"))
    return base, head, {rev: GitSnapshot(repo, rev, side, resolved=rev)
                        for side, rev in (("base", base), ("head", head))}


@pytest.mark.parametrize("size", [1_000_000, 1_000_001, 2_000_000, 2_000_001])
def test_snapshot_change_has_an_independent_digest_for_each_side(tmp_path, size):
    path = "golden/model.snap"
    base_bytes = b"a" * size
    head_bytes = b"b" * size
    repo = _repo(tmp_path, {path: base_bytes})
    _write(repo, {path: head_bytes})
    _commit(repo)
    base, head, snapshots = _snapshots(repo)
    events = []
    with RangeAnalysis(base, head, events.append) as state:
        changes = list_range_changes(str(repo), base, head, snapshots=snapshots)
        if size > 2_000_000:
            with pytest.raises(SourceOverLimit) as exc:
                build_ir(changes, Config(), base, head)
            assert exc.value.unread == UnreadSide(path, "base", size, 2_000_000)
            assert state.blocking_heads == {path}
            return
        ir = build_ir(changes, Config(), base, head)
        state.assert_complete()
    assert state.classified and not state.blocking_heads
    assert ir.files[0].change_evidence.before_sha256 == sha256(base_bytes).hexdigest()
    assert ir.files[0].change_evidence.after_sha256 == sha256(head_bytes).hexdigest()
    opened = [(e["commit"], e["path"]) for e in events if e["kind"] == "open"]
    assert opened == ([(base, path), (head, path)] if size > 1_000_000 else [])
    if opened:
        assert [e["heads_after"] for e in events if e["kind"] == "close"] == [[path], []]
    assert state.open_count == state.close_count


def test_unproved_python_and_javascript_do_not_infer_completion_from_an_empty_report():
    for path in ("tests/test_values.py", "widgets.test.ts", ".gitlab-ci.yml"):
        sides = tuple(UnreadSide(path, side, 1_200_000, 1_000_000) for side in ("base", "head"))
        change = FileChange(path, "modified", None, None, unread=sides)
        with RangeAnalysis("old", "new", lambda _event: None) as state:
            with pytest.raises(LargeAnalysisIncomplete, match="consumer coverage unproved"):
                state.prepare_changes([change], Config(), [], None)
            assert state.blocking_heads == {path}
            with pytest.raises(LargeAnalysisIncomplete):
                state.assert_complete()


@pytest.mark.parametrize("batch", [False, True])
def test_optional_changed_side_requires_new_evidence_when_requested(batch):
    for side in ("base", "head"):
        path = "data/values.txt"
        change = FileChange(path, "modified", None, None, unread=(UnreadSide(path, side, 1_200_000, 1_000_000),))
        with RangeAnalysis("old", "new", lambda _event: None) as state:
            state.prepare_changes([change], Config(), [], None)
            state.assert_complete()
            read = _guard_unread_reads(lambda _: pytest.fail("bytes delivered"), [change], batch=batch)
            with pytest.raises(LargeAnalysisIncomplete):
                read([path] if batch else path)
            assert state.blocking_heads == ({path} if side == "head" else set())
            assert [e["commit"] for e in state.pending.values()] == ["new" if side == "head" else "old"]


def test_manifest_requires_explicit_consumer_completion_and_retry_keeps_it_open(tmp_path):
    repo = _repo(tmp_path, {"requirements.txt": b"#" + b"a" * 1_000_000, "keep": b"1"})
    _write(repo, {"keep": b"2"})
    _commit(repo)
    base, head, snapshots = _snapshots(repo)
    with RangeAnalysis(base, head, lambda _event: None) as state:
        items, error = read_base_manifests_from_snapshot(snapshots[base], ("requirements.txt",), ())
        assert error is None and len(items[0][1]) == 1_000_001
        assert not state.blocking_heads
        state.begin_retry(base_aliases={}, head_aliases={})
        state.complete_manifest("requirements.txt")
        with pytest.raises(LargeAnalysisIncomplete):
            state.assert_complete()
        read_base_manifests_from_snapshot(snapshots[base], ("requirements.txt",), ())
        state.complete_manifest("requirements.txt")
        state.assert_complete()


def test_ordinary_and_large_steps_are_isolated_and_a_retried_budget_is_shared():
    def exercise(enlarged):
        def step(budget):
            trace = standin._Trace([], None, 0, set(), budget, path="tests/test_cases.py")
            trace._step()
            trace.finish()
        if not enlarged:
            with pytest.raises(EngineError, match="limit=1000000"):
                step([1_000_000])
            return
        with RangeAnalysis("old", "new", lambda _event: None) as state:
            state.steps[0] = 1_000_000
            step(state.steps)
            assert state.open_count == 2
            state.begin_retry(base_aliases={}, head_aliases={})
            step(state.steps)
            assert state.steps == [1_000_002]
            state.standin.finish_pass()
            state.assert_complete()
            state.steps[0] = 9_999_999
            step(state.steps)
            with pytest.raises(EngineError, match="limit=10000000"):
                step(state.steps)
            trace = standin._Trace([], None, 0, set(), state.steps)
            trace.steps = 20_000
            with pytest.raises(EngineError, match="counter=proof"):
                trace._step()
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(exercise, (True, False)))


def test_batch_promotes_all_items_and_preserves_the_actual_refusal():
    def change(path, side, size):
        limit = 2_000_000 if size > 2_000_000 else 1_000_000
        return FileChange(path, "modified", None, None, unread=(UnreadSide(path, side, size, limit),))
    changes = [change("data/a.csv", "base", 1_200_000), change("data/b.csv", "head", 1_300_000),
               change("data/c.csv", "base", 2_000_001)]
    with RangeAnalysis("old", "new", lambda _event: None) as state:
        state.prepare_changes(changes, Config(), [], None)
        assert state.classified and not state.blocking_heads
        single = _guard_unread_reads(lambda _: pytest.fail("unproved bytes delivered"), changes)
        with pytest.raises(SourceOverLimit):
            optional_read(single, "data/b.csv")
        assert not state.pending and not state.blocking_heads
        batch = _guard_unread_reads(lambda _: pytest.fail("unproved bytes delivered"), changes, batch=True)
        with pytest.raises(SourceOverLimit) as exc:
            batch([c.path for c in changes])
        assert exc.value.unread == changes[-1].unread[0]
        assert state.blocking_heads == {"data/b.csv"}
        assert {(e["commit"], e["path"]) for e in state.pending.values()} == {
            ("old", "data/a.csv"), ("new", "data/b.csv")}


def test_mixed_sides_keep_the_head_that_would_have_blocked():
    path = "tests/test_mixed.py"
    changes = [FileChange(path, "modified", None, None, unread=(
        UnreadSide(path, "base", 2_000_001, 2_000_000), UnreadSide(path, "head", 1_000_001, 1_000_000)))]
    with RangeAnalysis("old", "new", lambda _event: None) as state:
        with pytest.raises(SourceOverLimit) as exc:
            state.prepare_changes(changes, Config(), [], None)
        assert exc.value.unread == changes[0].unread[0]
        assert state.blocking_heads == {path}


def test_terminal_base_refusal_does_not_claim_a_later_head():
    base = UnreadSide("a.py", "base", 2_000_001, 2_000_000)
    head = UnreadSide("b.py", "head", 1_000_001, 1_000_000)
    changes = [FileChange(base.path, "deleted", None, None, unread=(base,)),
               FileChange(head.path, "added", None, None, unread=(head,))]
    with RangeAnalysis("old", "new", lambda _event: None) as state:
        with pytest.raises(SourceOverLimit) as exc:
            state.prepare_changes(changes, Config(), [], None)
        assert exc.value.unread == base and state.classified
        assert not state.blocking_heads and not state.pending


def test_snapshot_rename_retains_original_paths(tmp_path):
    old_path, new_path = "golden/old.snap", "golden/new.snap"
    repo = _repo(tmp_path, {old_path: b"x" * 1_000_001})
    git(repo, "mv", old_path, new_path)
    _commit(repo)
    base, head, snapshots = _snapshots(repo)
    events = []
    with RangeAnalysis(base, head, events.append) as state:
        changes = list_range_changes(str(repo), base, head, snapshots=snapshots)
        build_ir(changes, Config(), base, head)
        state.assert_complete()
    assert [(e["commit"], e["path"]) for e in events if e["kind"] == "close"] == [
        (base, old_path), (head, new_path)]


def test_unproved_context_batch_registers_each_source_before_delivery(tmp_path):
    contents = b" " * 1_000_001
    repo = _repo(tmp_path, {"scripts/a.py": contents, "scripts/b.py": contents, "keep": b"1"})
    _write(repo, {"keep": b"2"})
    _commit(repo)
    base, head, snapshots = _snapshots(repo)
    with RangeAnalysis(base, head, lambda _event: None) as state:
        with pytest.raises(LargeAnalysisIncomplete):
            snapshots[head].read_many(["scripts/a.py", "scripts/b.py"])
        assert {(e["commit"], e["path"]) for e in state.pending.values()} == {
            (head, "scripts/a.py"), (head, "scripts/b.py")}
        assert not state.blocking_heads


def test_stopped_standin_dependency_cannot_publish_a_completed_trace(monkeypatch):
    from checkwash.large_analysis import stopped_standin_dependency

    monkeypatch.setattr(standin, "_MAX_ANALYSIS_STEPS", 0)
    with RangeAnalysis("old", "new", lambda _event: None) as state:
        trace = standin._Trace([], None, 0, set(), state.steps, path="a.py", unit="test_a")
        trace._step()
        stopped_standin_dependency("helper.py", "resource limit")
        with pytest.raises(LargeAnalysisIncomplete, match="helper.py"):
            state.standin.finish_pass()
        with pytest.raises(LargeAnalysisIncomplete):
            state.assert_complete()


def test_retry_must_revisit_the_original_unit_and_the_original_alias(monkeypatch):
    monkeypatch.setattr(standin, "_MAX_ANALYSIS_STEPS", 0)
    with RangeAnalysis("old", "new", lambda _event: None) as state:
        def step(path, unit):
            trace = standin._Trace([], None, 1, set(), state.steps, path=path, unit=unit)
            trace._step()
            trace.finish()
        step("data/test_a.py", "test_first")
        state.begin_retry(base_aliases={}, head_aliases={"alias": "data"})
        step("data/test_a.py", "test_second")
        step("alias/test_a.py", "test_first")
        with pytest.raises(LargeAnalysisIncomplete, match="proof did not complete"):
            state.standin.finish_pass()
        with pytest.raises(LargeAnalysisIncomplete):
            state.assert_complete()
        step("data/test_a.py", "test_first")
        state.standin.finish_pass()
        state.assert_complete()


def test_policy_files_and_a_fresh_ordinary_run_keep_their_original_limits(tmp_path):
    data = b"#" + b"a" * 1_000_000
    path = ".greenwash/allow.toml"
    repo = _repo(tmp_path, {path: data, "requirements.txt": data, "keep": b"1"})
    _write(repo, {"keep": b"2"})
    _commit(repo)
    base, head, snapshots = _snapshots(repo)
    for enabled in (True, False):
        from contextlib import nullcontext
        with RangeAnalysis(base, head, lambda _event: None) if enabled else nullcontext():
            with pytest.raises(SourceOverLimit) as exc:
                snapshots[base].read(path)
            assert exc.value.unread.limit == 1_000_000
        with pytest.raises(SourceOverLimit):
            snapshots[base].read("requirements.txt")


@pytest.mark.parametrize("status", ["added", "deleted"])
@pytest.mark.parametrize("stop", [False, True])
def test_companion_snapshot_side_stays_open_during_finalization(tmp_path, monkeypatch, status, stop):
    from checkwash import engine_ir_files

    path = "golden/model.snap"
    data = b"v" * 1_000_001
    initial = {"model.py": b"version = 1\n"}
    if status == "deleted":
        initial[path] = data
    repo = _repo(tmp_path, initial)
    _write(repo, {"model.py": b"version = 2\n"})
    if status == "added":
        _write(repo, {path: data})
    else:
        git(repo, "rm", path)
    _commit(repo)
    base, head, snapshots = _snapshots(repo)
    events = []
    finish = engine_ir_files._finalize_file_globals_and_constants
    expected_heads = {path} if status == "added" else set()
    with RangeAnalysis(base, head, events.append) as state:
        def finalizer(*args):
            assert state.pending and state.blocking_heads == expected_heads
            if stop:
                raise EngineError("companion finalization interrupted")
            return finish(*args)
        monkeypatch.setattr(engine_ir_files, "_finalize_file_globals_and_constants", finalizer)
        changes = list_range_changes(str(repo), base, head, snapshots=snapshots)
        if stop:
            with pytest.raises(EngineError, match="finalization interrupted"):
                build_ir(changes, Config(), base, head)
            assert state.pending and state.blocking_heads == expected_heads
            assert not any(e["kind"] == "close" for e in events)
            return
        build_ir(changes, Config(), base, head)
        state.assert_complete()
        assert not state.blocking_heads
    closing = [e for e in events if e["kind"] == "close"]
    assert [e["result"] for e in closing] == [
        {"status": status, "role": "snapshot", "sha256": sha256(data).hexdigest()}]


def test_unaccompanied_snapshot_addition_records_why_no_digest_applies(tmp_path):
    path = "golden/model.snap"
    repo = _repo(tmp_path, {"keep": b"a"})
    _write(repo, {path: b"b" * 1_000_001})
    _commit(repo)
    base, head, snapshots = _snapshots(repo)
    events = []
    with RangeAnalysis(base, head, events.append) as state:
        changes = list_range_changes(str(repo), base, head, snapshots=snapshots)
        build_ir(changes, Config(), base, head)
        state.assert_complete()
    assert [e["result"] for e in events if e["kind"] == "close"] == [{
        "role": "snapshot", "status": "added",
        "digest_inapplicable": "no modified pair, scope drift or production companion"}]


def test_fixture_dependency_cycle_prevents_shared_step_completion(monkeypatch):
    from checkwash.ir.model import DiffGlobals, IR
    from test_issue469_limit_messages import INSTALL_AFTER, INSTALL_BEFORE, PRODUCTION, TRACED

    fixtures = (b"import pytest\n@pytest.fixture\ndef left(right):\n    return right\n"
                b"@pytest.fixture\ndef right(left):\n    return left\n")
    before, after = (fixtures + side.replace(b"test_total()", b"test_total(left)")
                     for side in (INSTALL_BEFORE, INSTALL_AFTER))
    sources = {**PRODUCTION, TRACED: after}
    monkeypatch.setattr(standin, "_MAX_ANALYSIS_STEPS", 2)
    with RangeAnalysis("old", "new", lambda _event: None) as state:
        with pytest.raises(LargeAnalysisIncomplete, match="fixture dependency cycle"):
            standin.installation_events(
                IR(base="old", head="new", globals=DiffGlobals()),
                [FileChange(TRACED, "modified", before, after)], Config(),
                root_reader=sources.get, root_path_lister=lambda: sorted(sources))
        assert any(e["use"] == "stand-in analysis" for e in state.pending.values())


def test_unparsed_scheduled_consumer_keeps_shared_step_work_incomplete(monkeypatch):
    from checkwash.ir.model import DiffGlobals, IR
    from test_issue469_limit_messages import INSTALL_AFTER, INSTALL_BEFORE, PRODUCTION

    first, second = "tests/test_a.py", "tests/test_z.py"
    encoded = b"# coding: latin-1\n# caf\xe9\n" + INSTALL_AFTER
    # Both files are Python; the stand-in pass's UTF-8 reader cannot
    # certify the second. Compile to bytecode without executing the source.
    compile(encoded, second, "exec")
    changes = [FileChange(first, "modified", INSTALL_BEFORE, INSTALL_AFTER),
               FileChange(second, "modified", INSTALL_BEFORE, encoded)]
    sources = {**PRODUCTION, first: INSTALL_AFTER, second: encoded}
    monkeypatch.setattr(standin, "_MAX_ANALYSIS_STEPS", 2)
    with RangeAnalysis("old", "new", lambda _event: None) as state:
        with pytest.raises(LargeAnalysisIncomplete, match="test_z.py.*UnicodeDecodeError"):
            standin.installation_events(
                IR(base="old", head="new", globals=DiffGlobals()), changes, Config(),
                root_reader=sources.get, root_path_lister=lambda: sorted(sources))
        assert any(e["use"] == "stand-in analysis" for e in state.pending.values())


@pytest.mark.parametrize("kind", ["one", "batch"])
@pytest.mark.parametrize("large_sides,read_side,blocks", [
    ({"base"}, "base", False), ({"base", "head"}, "base", True), ({"head"}, "head", True)])
def test_later_use_recovers_original_changed_head_after_snapshot_closed(tmp_path, kind, large_sides,
                                                                       read_side, blocks):
    path = "golden/ref.snap"
    repo = _repo(tmp_path, {path: b"a" * (1_000_001 if "base" in large_sides else 1)})
    _write(repo, {path: b"b" * (1_000_001 if "head" in large_sides else 1)})
    _commit(repo)
    base, head, snapshots = _snapshots(repo)
    with RangeAnalysis(base, head, lambda _event: None) as state:
        changes = list_range_changes(str(repo), base, head, snapshots=snapshots)
        build_ir(changes, Config(), base, head)
        assert state.classified and not state.blocking_heads and not state.pending
        reader = snapshots[state.revisions[read_side]]
        with pytest.raises(LargeAnalysisIncomplete):
            reader.read(path) if kind == "one" else reader.read_many([path])
        assert state.blocking_heads == ({path} if blocks else set())


def test_real_standin_proofs_include_observed_sources_and_callable_providers(monkeypatch):
    from test_issue469_limit_messages import _installations

    monkeypatch.setattr(standin, "_MAX_ANALYSIS_STEPS", 2)
    events = []
    with RangeAnalysis("old", "new", events.append) as state:
        _installations()
        state.assert_complete()
    inputs, sets = {}, {}
    for event in events:
        if event["kind"] == "standin_inputs":
            inputs.update((item["id"], item) for item in event.get("inputs", ()))
            if "set" in event:
                assert len(event["members"]) <= 64
                sets[event["set"]] = event["members"]
    def leaves(key):
        if key in inputs:
            return [inputs[key]]
        return [row for member in sets[key] for row in leaves(member)]
    matched = [e for e in events if e["kind"] == "close" and e["use"] == "stand-in execution"
               and e["proof"] == ["tests/test_total.py", "test_total"]]
    assert {(e["commit"], e["side"]) for e in matched} == {("old", "base"), ("new", "head")}
    for closing in matched:
        lookups = leaves(closing["result"]["inputs"])
        # Only the head assigns to this production target. The base traced
        # its ordinary assertion without requesting a provider lookup.
        assert any(row["path"] == "app/billing.py" and row["sha256"]
                   for row in lookups) == (closing["side"] == "head")
        assert any(row.get("callable") == "test_total" and row["sha256"]
                   for row in leaves(closing["result"]["providers"]))
        assert closing["result"]["steps"] > 0
    assert events[-1]["use"] == "stand-in analysis" and events[-1]["kind"] == "close"


def test_retry_cannot_close_original_proof_with_changed_dependency(monkeypatch):
    monkeypatch.setattr(standin, "_MAX_ANALYSIS_STEPS", 0)
    with RangeAnalysis("old", "new", lambda _event: None) as state:
        def run(data):
            state.standin.start_case("tests/test_x.py")
            state.standin.input(0, "helper.py", data)
            trace = standin._Trace([], None, 0, set(), state.steps, path="tests/test_x.py", unit="test_x")
            trace._step()
            trace.finish()
        run(b"original")
        state.standin.finish_pass()
        state.begin_retry(base_aliases={}, head_aliases={})
        run(b"other snapshot")
        with pytest.raises(LargeAnalysisIncomplete, match="original stand-in dependency"):
            state.standin.finish_pass()
        with pytest.raises(LargeAnalysisIncomplete):
            state.assert_complete()


def test_interrupted_provider_keeps_its_original_physical_path(monkeypatch):
    monkeypatch.setattr(standin, "_MAX_ANALYSIS_STEPS", 0)
    with RangeAnalysis("old", "new", lambda _event: None) as state:
        path = "tests/test_x.py"
        state.standin.start_case(path)
        state.standin.input(0, "library/helper.py", b"def setup(): pass")
        trace = standin._Trace([], None, 0, set(), state.steps, path=path, unit="test_x")
        trace.range_providers.add(("library/helper.py", "setup"))
        trace._step()
        state.begin_retry(base_aliases={"library": "physical"}, head_aliases={})
        providers = [row for row in state.standin.definitions.values() if row.get("callable") == "setup"]
        assert [row["path"] for row in providers] == ["library/helper.py"]
        assert state.physical("base", "library/helper.py") == "physical/helper.py"
        with pytest.raises(LargeAnalysisIncomplete):
            state.assert_complete()


def test_noncollectable_asset_does_not_stop_a_completed_standin_proof(monkeypatch):
    from checkwash.ir.model import DiffGlobals, IR
    from test_issue469_limit_messages import INSTALL_AFTER, INSTALL_BEFORE, PRODUCTION, TRACED

    asset = "tests/autobahn/Dockerfile.aiohttp"
    before, after = b"FROM python:3.10\n", b"FROM python:3.11\n"
    assert Config().role_of(asset) == "test" and not standin.collectable(asset)
    changes = [FileChange(TRACED, "modified", INSTALL_BEFORE, INSTALL_AFTER),
               FileChange(asset, "modified", before, after)]
    sources = {**PRODUCTION, TRACED: INSTALL_AFTER, asset: after}
    monkeypatch.setattr(standin, "_MAX_ANALYSIS_STEPS", 2)
    with RangeAnalysis("old", "new", lambda _event: None) as state:
        findings = standin.installation_events(
            IR(base="old", head="new", globals=DiffGlobals()), changes, Config(),
            root_reader=sources.get, root_path_lister=lambda: sorted(sources))
        state.assert_complete()
        assert findings and state.open_count > 1
