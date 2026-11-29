"""Private child of the range supervisor; all output is staged until accepted."""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
import json
import os
from pathlib import Path
import sys

from checkwash import cli
from checkwash.change import EngineError
from checkwash.config import load_config
from checkwash.gitio import GitError
from checkwash.gitio.snapshot import GitSnapshot
from checkwash.large_analysis import LargeAnalysisIncomplete, RangeAnalysis
from checkwash.large_process import guard_worker
from checkwash.large_supervisor import Incomplete, _send, _sha_file


class _Output:
    """Store Unicode privately while rendering for the caller's terminal."""
    def __init__(self, file, encoding, tty=False):
        self.file = file
        self.encoding = encoding
        self.tty = tty

    def isatty(self):
        return self.tty

    def write(self, text):
        return self.file.write(text)

    def flush(self):
        self.file.flush()


def _run(args, frozen, state, scratch, publish, streams):
    from checkwash.gitio.large_links import LinkBuildError, prepare_link_retry

    try:
        return cli._cmd_check(args, frozen=frozen, analysis=state)
    except LargeAnalysisIncomplete:
        raise
    except EngineError as original:
        if not getattr(original, "link_refusals", ()):
            raise
        base, head, _branch = frozen
        snapshots = [GitSnapshot(args.repo, oid, side=side, resolved=oid)
                     for side, oid in (("base", base), ("head", head))]
        path, data = cli._read_policy_file(args.repo, base, "config.toml", snapshots[0])
        config = load_config(data, path)[0]
        policy_paths = []
        if args.task:
            policy_paths.append(os.path.relpath(cli._task_lookup_path(args), args.repo).replace("\\", "/"))
        try:
            retry = prepare_link_retry(original, *snapshots, config, scratch, policy_paths=policy_paths)
        except LinkBuildError as exc:
            raise Incomplete(f"{original}; temporary Git view could not be built: {exc}") from exc
        if retry is None:
            raise
        publish({"kind": "link_retry", "cause": str(original), "aliases": retry.aliases})
        state.begin_retry(base_aliases=retry.aliases, head_aliases=retry.aliases)
        for stream in streams:
            stream.seek(0)
            stream.truncate()
        return cli._cmd_check(args, frozen=frozen, analysis=state, view=retry)


def main():
    control_in, control_out = sys.stdin.buffer, sys.stdout.buffer
    setup = json.loads(control_in.readline())
    guard = guard_worker(setup["guard_fd"])
    args = argparse.Namespace(**setup["args"])
    frozen = setup["frozen"]
    scratch = Path(setup["scratch"])

    def publish(event):
        _send(control_out, event)
        return json.loads(control_in.readline())

    staged = None
    def stage_coverage():
        nonlocal staged
        staged = publish({"kind": "stage"})
        return staged

    state = RangeAnalysis(*frozen[:2], publish)
    args._large_analysis = state
    args._stage_coverage = stage_coverage
    try:
        args._large_outcome = "refusal"
        with state, (scratch / "stdout").open("w", encoding="utf-8", errors="surrogatepass", newline="") as out, (
            scratch / "stderr"
        ).open("w", encoding="utf-8", errors="surrogatepass", newline="") as err:
            with redirect_stdout(_Output(out, setup["encoding"], setup["tty"])), redirect_stderr(_Output(err, "utf-8")):
                try:
                    code = _run(args, frozen, state, scratch, publish, (out, err))
                except LargeAnalysisIncomplete:
                    if getattr(args, "_large_preanalysis", False) and not state.blocking_heads:
                        publish({"kind": "heads", "paths": [], "classified": True})
                    raise
                except (EngineError, GitError) as exc:
                    detail = str(exc) if isinstance(exc, GitError) else f"{type(exc).__name__}: {exc}"
                    if staged is not None or state.pending or state.blocking_heads:
                        raise Incomplete(detail) from exc
                    args._large_outcome = "refusal"
                    code = cli._engine_error(args, detail)
        result = {"kind": "result", "code": code, "outcome": args._large_outcome,
                  "verdict": args._large_outcome == "complete",
                  **{name: _sha_file(scratch / name)[0] for name in ("stdout", "stderr")},
                  "coverage": _sha_file(staged)[0] if staged is not None else None}
    except Exception as exc:
        result = {"kind": "failure", "detail": str(exc) or type(exc).__name__,
                  "head": getattr(exc, "head", None)}
        # Completed diagnostics (e.g. a skipped base manifest) still describe
        # this attempt even if a later required use could not finish.
        try:
            result["stderr"] = _sha_file(scratch / "stderr")[0]
        except OSError:
            pass
    _send(control_out, dict(result, analysis=state.summary()))
    # Stay under supervision until receipt validation finishes. EOF without
    # acknowledgement means the result cannot be delivered.
    acknowledged = result["kind"] == "result" and control_in.readline()
    if guard is not None:
        if acknowledged:
            guard.stdin.write(b"D")
            guard.stdin.flush()
        guard.stdin.close()
        guard.wait()
