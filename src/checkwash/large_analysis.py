"""Per-range evidence for source reads and analysis admitted by D-220."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace

from checkwash.change import EngineError, UnreadSide
from checkwash.standin_evidence import StandinEvidence

LARGE_SOURCE_BYTES = 2_000_000
LARGE_ANALYSIS_STEPS = 10_000_000
_POLICY_PATHS = {f".{name}/{file}.toml" for name in ("greenwash", "checkwash")
                 for file in ("config", "allow")}
_REQUIREMENTS = {"requirements.txt", "requirements-dev.txt"}
_active = ContextVar("checkwash_large_analysis", default=None)


def current_analysis():
    return _active.get()


def optional_read(reader, path):
    """An optional consumer that keeps its original over-limit fallback."""
    state = current_analysis()
    if state is None:
        return reader(path)
    previous = state.optional
    state.optional = True
    try:
        return reader(path)
    finally:
        state.optional = previous


def stopped_standin_dependency(path, reason):
    state = current_analysis()
    if (state is not None and state.standin.stopped is None
            and state.standin.uncollectable_candidate != path):
        state.standin.stopped = (path, reason)


class LargeAnalysisIncomplete(EngineError):
    """A required consumer has no certified result for the relaxed input."""


class RangeAnalysis:
    def __init__(self, base, head, publish):
        self.revisions = {"base": base, "head": head}
        self.publish = publish
        self.classified = False
        self.blocking_heads = set()
        self.steps = [0]
        self.snapshots = {}
        self.pending = {}
        self._head_for = {}
        self._changed_heads = {}
        self.optional = False
        self._allowed = set()
        self._aliases = {"base": {}, "head": {}}
        self._visited = set()
        self.standin = StandinEvidence(self)
        self.open_count = 0
        self.close_count = 0

    def summary(self):
        return {"shared_steps": self.steps[0], "opened": self.open_count,
                "closed": self.close_count, "outstanding": len(self.pending)}

    def __enter__(self):
        self._token = _active.set(self)
        return self

    def __exit__(self, *exc):
        _active.reset(self._token)

    def physical(self, side, path):
        aliases = self._aliases[side]
        prefix = path
        while prefix:
            if prefix in aliases:
                return aliases[prefix] + path[len(prefix):]
            prefix = prefix.rpartition("/")[0]
        return path

    def begin_retry(self, *, base_aliases, head_aliases):
        self.snapshots.clear()
        self._visited.clear()
        # An interrupted trace still describes the original tree. Capture its
        # provider identities before installing the retry's alias mapping.
        self.standin.retry()
        self._aliases = {"base": dict(base_aliases), "head": dict(head_aliases)}
        self.classified = False
        self._publish_heads()

    def _publish_heads(self):
        self.publish({"kind": "heads", "paths": sorted(self.blocking_heads, key=str.encode),
                      "classified": self.classified})

    def _open(self, side, path, use, reason, *, evidence=None, head=None, proof=None):
        physical = self.physical(side, path)
        key = (side, physical, path, use)
        if proof is not None:
            key += (tuple(proof),)
        self._visited.add(key)
        new_head = False
        if head is not None:
            head = self.physical("head", head)
            self._head_for[key] = head
            if head not in self.blocking_heads:
                self.blocking_heads.add(head)
                new_head = True
        if key not in self.pending:
            event = {"kind": "open", "commit": self.revisions[side], "side": side, "path": physical,
                     "alias": path, "use": use, "reason": reason, "dependencies": evidence or []}
            if proof is not None:
                event["proof"] = list(proof)
            event["heads_after"] = sorted(self.blocking_heads, key=str.encode)
            event["classified"] = self.classified
            self.publish(event)
            self.pending[key] = event
            self.open_count += 1
        elif new_head:
            self._publish_heads()
        return key

    def _close(self, key, **result):
        if key not in self._visited or key not in self.pending:
            return
        head = self._head_for.get(key)
        heads_after = self.blocking_heads.copy()
        if head is not None and not any(other != key and path == head for other, path in self._head_for.items()):
            heads_after.discard(head)
        # One acknowledged message settles the use and its head provenance,
        # including when the caller is cancelled immediately after the ACK.
        self.publish(dict(self.pending[key], kind="close", heads_after=sorted(heads_after, key=str.encode),
                          classified=self.classified, **result))
        del self.pending[key]
        self.close_count += 1
        self._head_for.pop(key, None)
        self.blocking_heads = heads_after

    def assert_complete(self):
        if self.pending:
            event = next(iter(self.pending.values()))
            raise LargeAnalysisIncomplete(f"required {event['use']} analysis incomplete for "
                                          f"{event['side']} {event['path']!r}: {event['reason']}")

    @contextmanager
    def allow(self, side, paths):
        previous = self._allowed
        self._allowed = previous | {(side, path) for path in paths}
        try:
            yield
        finally:
            self._allowed = previous

    def limit(self, path, side, size, ordinary, carry, *, deferred=None):
        if size <= ordinary or side not in self.revisions or path in _POLICY_PATHS:
            return ordinary
        if (side, path) in self._allowed or size > LARGE_SOURCE_BYTES:
            return LARGE_SOURCE_BYTES
        if carry or self.optional:
            # Initial diff inventory and optional uses retain the ordinary
            # refusal and verified prefix until a concrete consumer qualifies.
            return ordinary
        unread = UnreadSide(path, side, size, ordinary)
        head = self._changed_heads.get((side, self.physical(side, path))) if self.classified else None
        if deferred is not None:
            self._open(side, path, "required snapshot batch", unread.message(), head=head)
            deferred.append(unread)
            return ordinary
        self.unknown(unread, "required snapshot read", head=head)

    def unknown(self, unread, use, *, head=None):
        self._open(unread.side, unread.path, use, unread.message(), head=head)
        raise LargeAnalysisIncomplete(f"required {use} analysis incomplete for "
                                      f"{unread.side} {unread.path!r}: consumer coverage unproved "
                                      f"({unread.message()})")

    def start_manifest(self, unread):
        if unread.path not in _REQUIREMENTS:
            # Failure of the pre-analysis base manifest cannot be #456's
            # changed-head refusal, even when that file is in the diff.
            self.classified = True
            self._publish_heads()
            self.unknown(unread, "base dependency manifest")
        self._open("base", unread.path, "dependency manifest", unread.message(),
                   evidence=["declared modules", "project names"])

    def complete_manifest(self, path):
        self._close(("base", self.physical("base", path), path, "dependency manifest"))

    def _snapshot_use(self, change, config):
        """Plain stored outputs have no Python/JS or runner parser.

        Their content-bearing result is snapshot change evidence (including
        the same normalized digests for scope). Exclude runner-shaped names
        and sides, generated artifacts, custom roles and mixed-role renames.
        """
        from checkwash import engine

        for path in (change.path, change.old_path or change.path):
            if (not path.endswith((".snap", ".golden")) or config.role_of(path) != "snapshot"
                    or engine.is_artifact(path) or engine._collection_runner(path)
                    or engine._runner_shape(path, change.before, change.after)
                    or engine._shebang_side(path, (change.before, change.after), change.unread)):
                return False
        return True

    def prepare_changes(self, changes, config, scope_allow, root_reader):
        from checkwash import engine
        from checkwash.frontends.javascript.setup_files import listed_setup_files

        # Resolve the same base manifest as the ordinary unread classifier,
        # and only for JS setup candidates that actually need it.
        ordinary_readable = [change for change in changes if not change.unread]
        listed = []

        def listed_setup():
            if not listed:
                listed.append(listed_setup_files(engine._base_manifest(ordinary_readable, root_reader)()))
            return listed[0]

        candidates = []
        for index, change in enumerate(changes):
            if not change.unread:
                continue
            head = next((u.path for u in change.unread if u.side == "head"), None)
            if head is not None:
                for unread in change.unread:
                    self._changed_heads[unread.side, self.physical(unread.side, unread.path)] = (
                        self.physical("head", head))
            candidates.append((index, change, head))

        # Preserve the ordinary two passes: a directly required change
        # precedes any setup file that requires consulting package.json.
        # Nothing beyond a terminal refusal can receive relaxed bytes.
        def reachable():
            for lookup in (None, listed_setup):
                remaining = []
                for index, change, head in candidates:
                    paths = (change.path, change.old_path or change.path)
                    if not any(engine._detector_must_read(path, config, change, scope_allow, lookup)
                               for path in paths):
                        remaining.append((index, change, head))
                        continue
                    yield index, change, head
                candidates[:] = remaining

        # The original diff transports changed blobs in one bounded batch
        # per revision. Checking relaxed blobs individually must not evade
        # that aggregate bound or accumulate an unbounded FileChange list.
        from checkwash.gitio.snapshot import MAX_BATCH_BYTES, _batch_over_limit

        totals = {"base": sum(len(c.before) for c in changes if c.before is not None),
                  "head": sum(len(c.after) for c in changes if c.after is not None)}
        for index, change, head in reachable():
            oversized = tuple(u for u in change.unread if u.size > LARGE_SOURCE_BYTES or u.path in _POLICY_PATHS)
            if oversized:
                self.classified = True
                # Preserve ordinary refusal ordering and #456 association.
                refused = engine._refused_side(replace(change, unread=oversized),
                                               sorted({change.path, change.old_path or change.path}))
                if head is not None:
                    self.blocking_heads.add(self.physical("head", head))
                self._publish_heads()
                raise refused.refusal()
            if not self._snapshot_use(change, config):
                self.classified = True
                if head is not None:
                    self.blocking_heads.add(self.physical("head", head))
                self._publish_heads()
                self.unknown(change.unread[0], "changed file", head=head)
            sides = {}
            for unread in change.unread:
                self._open(unread.side, unread.path, "snapshot change evidence", unread.message(),
                           evidence=["snapshot role", "original blob", "normalized change digests"],
                           head=head)
                snapshot = self.snapshots.get(unread.side)
                if snapshot is None:
                    raise LargeAnalysisIncomplete("required original snapshot is unavailable")
                totals[unread.side] += unread.size
                if totals[unread.side] > MAX_BATCH_BYTES:
                    raise _batch_over_limit(unread.path, unread.side, totals[unread.side])
                with self.allow(unread.side, [unread.path]):
                    sides[unread.side] = snapshot.read(unread.path)
                if sides[unread.side] is None:
                    raise LargeAnalysisIncomplete("required snapshot side disappeared")
            changes[index] = replace(change, before=sides.get("base", change.before),
                                     after=sides.get("head", change.after), unread=())
        self.classified = True
        self._publish_heads()

    def finish_snapshot(self, change, file_ir, other_digest_use):
        needs_digest = change.status == "modified" or other_digest_use
        for side, path in (("base", change.old_path or change.path), ("head", change.path)):
            key = (side, self.physical(side, path), path, "snapshot change evidence")
            if key not in self.pending:
                continue
            evidence = file_ir.change_evidence
            digest = None if evidence is None else (
                evidence.before_sha256 if side == "base" else evidence.after_sha256)
            if digest is not None:
                proof = {"sha256": digest}
            elif not needs_digest and change.status in {"added", "deleted"}:
                proof = {"digest_inapplicable": "no modified pair, scope drift or production companion"}
            else:
                continue
            self._close(key, result={"role": file_ir.role, "status": change.status, **proof})

    def later_required(self, changes, use):
        # The guard will not substitute head bytes for an unread base or
        # pretend that the initially optional use covered this new one.
        if self.optional:
            return
        first_new = None
        actual = None
        for change in changes:
            head = next((u.path for u in change.unread if u.side == "head"), None)
            for unread in change.unread:
                if unread.size <= LARGE_SOURCE_BYTES and unread.path not in _POLICY_PATHS:
                    self._open(unread.side, unread.path, use, unread.message(), head=head)
                    if first_new is None:
                        first_new = unread
                elif actual is None:
                    actual = (unread, head)
        if actual is not None:
            unread, head = actual
            if head is not None:
                self.blocking_heads.add(self.physical("head", head))
                self._publish_heads()
            raise unread.refusal()
        if first_new is not None:
            raise LargeAnalysisIncomplete(f"required {use} analysis incomplete for "
                                          f"{first_new.side} {first_new.path!r}: "
                                          f"consumer coverage unproved ({first_new.message()})")
