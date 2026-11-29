"""Evidence for stand-in proofs that spend a larger range's shared budget."""

from __future__ import annotations

import hashlib
import json

def _identity(value):
    data = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


class StandinEvidence:
    def __init__(self, owner):
        self.owner = owner
        self.definitions = {}
        self.sent = set()
        self.source_cache = {}
        self.global_inputs = set()
        self.case_inputs = set()
        self.global_set = None
        self.case = None
        self.uncollectable_candidate = None
        self.pass_origin = None
        self.pass_key = None
        self.traces = {}
        self.previous = {}
        self.finished = set()
        self.active = None
        self.stopped = None

    def start_case(self, path):
        self._capture_active()
        self.case = path
        self.case_inputs = set()

    def input(self, side, path, data):
        side = ("base", "head")[side]
        physical = self.owner.physical(side, path)
        key = side, path
        record = self.source_cache.get(key)
        if record is None:
            entry = {"commit": self.owner.revisions[side], "side": side, "path": physical, "alias": path,
                     "sha256": None if data is None else hashlib.sha256(data).hexdigest()}
            record = _identity(entry)
            self.definitions[record] = dict(entry, id=record)
            self.source_cache[key] = record
        (self.global_inputs if self.case is None else self.case_inputs).add(record)
        return data

    def inventory(self, values, query):
        if isinstance(values, (tuple, list)) and all(isinstance(path, str) for path in values):
            entry = {"commit": self.owner.revisions["head"], "side": "head", "path": None, "alias": None,
                     "query": query, "sha256": _identity(sorted(values))}
            record = _identity(entry)
            self.definitions[record] = dict(entry, id=record)
            (self.global_inputs if self.case is None else self.case_inputs).add(record)
        return values

    def _group(self, identities):
        members = sorted(identities)
        unsent = [key for key in members if key in self.definitions and key not in self.sent]
        for start in range(0, len(unsent), 64):
            batch = unsent[start:start + 64]
            self.owner.publish({"kind": "standin_inputs", "inputs": [self.definitions[k] for k in batch]})
            self.sent.update(batch)
        while len(members) > 64:
            members = [self._group(members[i:i + 64]) for i in range(0, len(members), 64)]
        key = _identity({"members": members})
        if key not in self.sent:
            self.owner.publish({"kind": "standin_inputs", "set": key, "members": members})
            self.sent.add(key)
        return key

    def _case_set(self):
        if self.global_set is None:
            self.global_set = self._group(self.global_inputs)
        return self._group({self.global_set, self._group(self.case_inputs)})

    def _open_pass(self):
        side, path, reason = self.pass_origin
        self.pass_key = self.owner._open(side, path, "stand-in analysis", reason,
                                         evidence=[self._case_set()])

    def begin_trace(self, trace, reason):
        self._capture_active()
        side = ("base", "head")[trace.side]
        unit = (self.case or trace.path, trace.unit)
        if self.pass_origin is None:
            self.pass_origin = side, trace.path, reason
            self._open_pass()
        key = self.owner._open(side, trace.path, "stand-in execution", reason,
                               evidence=[self._case_set()], proof=unit)
        self.traces[key] = set(self.case_inputs)
        self.active = trace, key
        return key

    def _capture_active(self):
        if self.active is None:
            return set()
        trace, key = self.active
        self.active = None
        inputs = self.traces[key]
        inputs.update(self.case_inputs)
        side = ("base", "head")[trace.side]
        providers = set()
        for alias, unit in trace.range_providers:
            source = self.source_cache.get((side, alias))
            entry = {"commit": self.owner.revisions[side], "side": side, "path": self.owner.physical(side, alias),
                     "alias": alias, "callable": unit,
                     "sha256": self.definitions[source]["sha256"] if source is not None else None}
            identifier = _identity(entry)
            self.definitions[identifier] = dict(entry, id=identifier)
            providers.add(identifier)
        inputs.update(providers)
        return providers

    def finish_trace(self, trace):
        key = trace.range_proof
        if key is None:
            return
        providers = self._capture_active()
        if self.stopped is not None:
            return
        previous = self.previous.get(key)
        if previous is not None and not previous.issubset(self.traces[key]):
            self.stopped = (trace.path, "an original stand-in dependency was not revalidated")
            return
        effects = sorted((e.path, e.target, e.kind, e.replacement, e.text, e.span) for e in trace.observed)
        self.owner._close(key, result={"inputs": self._case_set(), "steps": trace.steps,
                                      "providers": self._group(providers), "provider_count": len(providers),
                                      "effect_count": len(effects), "effects_sha256": _identity(effects)})
        self.finished.add(key)

    def retry(self):
        if self.pass_origin is None:
            self.case = None
            self.case_inputs.clear()
            self.global_inputs.clear()
            self.global_set = None
            self.source_cache.clear()
            self.stopped = None
            return
        # Includes partial traces interrupted while reading a required link.
        # A completed result from the original view is never reused blindly.
        self._capture_active()
        original_set = self._case_set()
        self.previous = self.traces
        self.traces = {}
        self.finished.clear()
        self.case = None
        self.case_inputs.clear()
        self.source_cache.clear()
        self.original_globals = set(self.global_inputs)
        self.global_inputs.clear()
        self.global_set = None
        self.stopped = None
        side, path, reason = self.pass_origin
        self.pass_key = self.owner._open(side, path, "stand-in analysis", reason, evidence=[original_set])

    def finish_pass(self):
        if self.pass_key is None:
            return
        from checkwash.large_analysis import LargeAnalysisIncomplete

        if self.stopped is not None:
            path, reason = self.stopped
            raise LargeAnalysisIncomplete(f"required stand-in dependency incomplete at {path!r}: {reason}")
        missing = (self.traces.keys() | self.previous.keys()) - self.finished
        if missing:
            key = min(missing)
            raise LargeAnalysisIncomplete(f"required stand-in proof did not complete: {key[1]!r} {key[-1]!r}")
        if not getattr(self, "original_globals", set()).issubset(self.global_inputs):
            raise LargeAnalysisIncomplete("stand-in scheduling inputs were not revalidated")
        self.owner._close(self.pass_key, result={"shared_steps": self.owner.steps[0],
                                                 "completed_proofs": len(self.finished)})
