"""Publish one result for an opt-in committed range (D-220, SPEC §9)."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import signal
import stat
import sys
import tempfile
import threading
import time

from checkwash.large_process import ProcessTree

ANALYSIS_SECONDS = 300
FORCE_SECONDS = 5
CLEANUP_SECONDS = 15


class Incomplete(Exception):
    def __init__(self, detail, head=None):
        super().__init__(detail)
        self.head = head


class _Evidence:
    def __init__(self):
        self.classified = False
        self.heads = set()
        self.pending = {}
        self.inputs = {}
        self.input_sets = {}

    def record(self, event):
        kind = event["kind"]
        if kind == "heads":
            self.heads = set(event["paths"])
            self.classified = event["classified"]
        elif kind == "standin_inputs":
            for item in event.get("inputs", ()):
                self.inputs[item["id"]] = item
            if "set" in event:
                if any(key not in self.inputs and key not in self.input_sets for key in event["members"]):
                    raise Incomplete("a stand-in dependency set refers to an unacknowledged input")
                self.input_sets[event["set"]] = event["members"]
        elif kind in ("open", "close"):
            key = (event["commit"], event["side"], event["path"], event["alias"],
                   event["use"], tuple(event.get("proof", ())))
            if kind == "open":
                if event["use"] in {"stand-in analysis", "stand-in execution"} and any(
                    ref not in self.input_sets for ref in event["dependencies"]
                ):
                    raise Incomplete("a required stand-in proof has unacknowledged dependencies")
                if key in self.pending:
                    raise Incomplete("duplicate registration of an outstanding required use")
                self.pending[key] = event
            else:
                original = self.pending[key]
                if (event["dependencies"] != original["dependencies"]
                        or event["reason"] != original["reason"]):
                    raise Incomplete("required use closed with different original evidence")
                if event.get("proof") and any(
                    event["result"][name] not in self.input_sets for name in ("inputs", "providers")
                ):
                    raise Incomplete("a stand-in result refers to unacknowledged evidence")
                del self.pending[key]
            self.heads = set(event["heads_after"])
            self.classified = event["classified"]


class _StagedOutput:
    """The supervisor owns the coverage file even if preparing it times out."""
    def __init__(self, scratch, destination):
        self.scratch = scratch
        self.destination = destination
        self.path = None
        self.streams = None
        self.failure_diagnostics = ""
        self.lock = threading.Lock()
        self.withdrawn = False

    def prepare(self):
        if self.path is not None or not self.destination or self.destination == "-":
            raise Incomplete("unexpected coverage staging request")
        fd, path = tempfile.mkstemp(prefix=".checkwash-", dir=Path(self.destination).parent)
        os.close(fd)
        with self.lock:
            if not self.withdrawn:
                self.path = path
                return
        os.unlink(path)
        raise Incomplete("coverage staging was cancelled")

    def validate(self, event):
        outcome, code = event["outcome"], event["code"]
        valid_codes = {"complete": (0, 1), "d206": (2,), "refusal": (0, 2)}
        if type(code) is not int or code not in valid_codes.get(outcome, ()):
            raise Incomplete("worker outcome and exit status disagree")
        if event["verdict"] != (outcome == "complete"):
            raise Incomplete("worker outcome and verdict disagree")
        needs_file = bool(self.destination and self.destination != "-" and outcome in ("complete", "d206"))
        if (self.path is not None) != needs_file or (event["coverage"] is not None) != needs_file:
            raise Incomplete("staged coverage does not match the required output set")
        streams = []
        for name in ("stdout", "stderr"):
            digest, data = _sha_file(self.scratch / name, collect=True)
            if digest != event[name]:
                raise Incomplete(f"staged {name} did not match the worker result")
            streams.append(data.decode("utf-8", "surrogatepass"))
        if self.path is not None and _sha_file(self.path)[0] != event["coverage"]:
            raise Incomplete("staged coverage did not match the worker result")
        if outcome == "complete" and not streams[0]:
            raise Incomplete("complete worker result omitted its report")
        if outcome == "d206" and streams[0]:
            raise Incomplete("incomplete D-206 result contained a report")
        self.streams = streams

    def withdraw(self):
        with self.lock:
            self.withdrawn = True
            path, self.path = self.path, None
        if path:
            os.unlink(path)


def _read_messages(pipe, messages, outputs):
    try:
        for line in pipe:
            event = json.loads(line)
            if event["kind"] == "stage":
                outputs.prepare()
            elif event["kind"] == "result":
                outputs.validate(event)
            elif event["kind"] == "failure" and "stderr" in event:
                digest, data = _sha_file(outputs.scratch / "stderr", collect=True)
                if digest != event["stderr"]:
                    raise Incomplete("staged diagnostic did not match the worker failure")
                outputs.failure_diagnostics = data.decode("utf-8", "surrogatepass")
            messages.put(event)
    except (OSError, ValueError, KeyError, Incomplete) as exc:
        messages.put({"kind": "failure", "detail": f"worker communication failed: {exc}"})
    finally:
        messages.put({"kind": "failure", "detail": "worker exited without a complete result"})


def _send(pipe, value):
    pipe.write(json.dumps(value, ensure_ascii=True).encode("ascii") + b"\n")
    pipe.flush()


def _write_messages(pipe, outbox, messages):
    # Even the initial handshake can exceed a full pipe. Keep the supervisor's
    # clock running while the worker boots or a delivery is in progress.
    try:
        for value in iter(outbox.get, None):
            _send(pipe, value)
    except (OSError, ValueError) as exc:
        messages.put({"kind": "failure", "detail": f"could not acknowledge worker: {exc}"})


def _publish_failure(args, evidence, detail):
    from checkwash import cli

    cli._advise(f"checkwash engine error: {detail}\n")
    if not cli._hook_json(args):
        return 2
    paths = sorted(evidence.heads, key=lambda path: path.encode("utf-8", "surrogateescape"))
    if paths:
        count = f" ({len(paths) - 1} additional blocking heads)" if len(paths) > 1 else ""
        reason = f"checkwash: required work for changed head {paths[0]!r}{count} did not finish: {detail}"
    elif evidence.classified:
        reason = None
    else:
        reason = f"checkwash: could not finish classifying changed heads: {detail}"
    try:
        if reason is None:
            payload = {"systemMessage": "checkwash: this change was not analysed, so it was neither "
                       f"passed nor blocked. Engine error: {detail}"}
        else:
            payload = {"decision": "block", "reason": reason}
        _publish_stdout(args, json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    except (OSError, ValueError, AttributeError):
        return 2
    return 0


def _sha_file(path, *, collect=False):
    digest = hashlib.sha256()
    data = bytearray() if collect else None
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(262144), b""):
            digest.update(chunk)
            if data is not None:
                data.extend(chunk)
    return digest.hexdigest(), data


def _cleanup(tree, scratch, decided, accepted, threads=()):
    if tree is not None:
        if not accepted:
            tree.stop(False)
        forced = False
        while tree.alive():
            elapsed = time.monotonic() - decided
            if elapsed >= FORCE_SECONDS and not forced:
                tree.stop(True)
                forced = True
            if elapsed >= CLEANUP_SECONDS:
                tree.abandon()
                raise OSError("worker or Git descendants did not exit")
            next_boundary = CLEANUP_SECONDS if forced else min(FORCE_SECONDS, CLEANUP_SECONDS)
            time.sleep(min(0.02, next_boundary - elapsed))
        for thread in threads:
            thread.join(max(0.0, decided + CLEANUP_SECONDS - time.monotonic()))
            if thread.is_alive():
                tree.abandon()
                raise OSError("staged output I/O did not finish")
        tree.close()
    if scratch is None:
        return
    errors = []
    def writable_retry(operation, path, info):
        if not isinstance(info[1], PermissionError):
            raise info[1]
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        operation(path)
    def remove():
        try:
            shutil.rmtree(scratch, onerror=writable_retry)
        except OSError as exc:
            errors.append(exc)
    remover = threading.Thread(target=remove, daemon=True)
    remover.start()
    remover.join(max(0, decided + CLEANUP_SECONDS - time.monotonic()))
    if remover.is_alive() or errors or time.monotonic() > decided + CLEANUP_SECONDS:
        raise OSError(str(errors[0]) if errors else "scratch cleanup exceeded its deadline")


def _in_time(deadline, cancelled):
    if time.monotonic() >= deadline:
        raise Incomplete("large-repository analysis reached its deadline")
    if cancelled.is_set():
        raise Incomplete("large-repository analysis was cancelled")


def _publish_stdout(args, text):
    """A short machine write must never be reported as a complete payload."""
    from checkwash import cli

    if args.format == "term" and not args.emit_ir:
        cli._write_term(text)
        sys.stdout.flush()
        return
    target = getattr(sys.stdout, "buffer", None)
    if target is None:
        target, data = sys.stdout, text
    else:
        sys.stdout.flush()
        data = text.encode("utf-8")
    while data:
        written = target.write(data)
        if written is None or written <= 0:
            raise OSError("machine stdout made no write progress")
        data = data[written:]
    target.flush()


def _scratch_dir(repo):
    # TMPDIR can point into the range being checked. Keep the worker's
    # private copies and Git object writes outside that working tree.
    root = Path(repo).resolve()
    # gettempdir() probes candidates by writing to them, including a TMPDIR
    # inside the checked repository. Filter the candidates before any write.
    candidates = [tempfile.tempdir, *(os.environ.get(key) for key in ("TMPDIR", "TEMP", "TMP"))]
    if os.name == "nt":
        for key in ("LOCALAPPDATA", "SystemRoot"):
            if os.environ.get(key):
                candidates.append(Path(os.environ[key]) / "Temp")
    else:
        candidates.extend(("/tmp", "/var/tmp", "/usr/tmp"))
    for raw in dict.fromkeys(candidates):
        if raw:
            candidate = Path(os.fsdecode(raw)).resolve()
            if not candidate.is_relative_to(root) and candidate.is_dir():
                try:
                    return Path(tempfile.mkdtemp(prefix="checkwash-range-", dir=candidate))
                except (FileNotFoundError, NotADirectoryError, PermissionError):
                    continue
    raise Incomplete("no private temporary directory outside the checked repository")


def supervise(args, frozen, *, started, observe=None):
    cancelled = threading.Event()
    previous = {}
    def cancel(_signum, _frame):
        cancelled.set()
    try:
        if threading.current_thread() is threading.main_thread():
            for signum in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGBREAK", None)):
                if signum is not None:
                    previous[signum] = signal.signal(signum, cancel)
        return _supervise(args, frozen, started, observe, cancelled)
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


def _supervise(args, frozen, started, observe, cancelled):
    from checkwash import cli

    deadline = started + ANALYSIS_SECONDS
    evidence = _Evidence()
    scratch = tree = outputs = result = None
    threads = []
    outbox = queue.Queue()
    detail = ""
    diagnostics = ""
    try:
        scratch = _scratch_dir(args.repo)
        # A package directory or a zipapp may supply the worker. Its bootstrap
        # imports only our installed package and waits for the parent's handshake.
        source = str(Path(__file__).parent.parent)
        bootstrap = ("import sys;sys.path.insert(0,sys.argv.pop(1));"
                     "from checkwash.large_worker import main;main()")
        utf8_mode = f"utf8={sys.flags.utf8_mode}"
        tree = ProcessTree([sys.executable, "-I", "-B", "-X", utf8_mode, "-c", bootstrap, source])
        messages = queue.Queue()
        outputs = _StagedOutput(scratch, args.coverage_report)
        for target, arguments in ((_read_messages, (tree.process.stdout, messages, outputs)),
                                  (_write_messages, (tree.process.stdin, outbox, messages))):
            thread = threading.Thread(target=target, args=arguments, daemon=True)
            thread.start()
            threads.append(thread)
        public_args = {k: v for k, v in vars(args).items() if not k.startswith("_")}
        outbox.put({"args": public_args, "frozen": frozen, "scratch": str(scratch),
                    "guard_fd": tree.guard_fd, "encoding": getattr(sys.stdout, "encoding", None),
                    "tty": bool(sys.stdout and sys.stdout.isatty())})
        while True:
            _in_time(deadline, cancelled)
            try:
                event = messages.get(timeout=min(0.2, max(0.0, deadline - time.monotonic())))
            except queue.Empty:
                continue
            _in_time(deadline, cancelled)
            kind = event["kind"]
            if observe:
                observe(event)
            if kind == "failure":
                diagnostics = outputs.failure_diagnostics
                if event.get("head"):
                    evidence.heads.add(event["head"])
                raise Incomplete(event["detail"])
            if kind == "result":
                hook = cli._hook_json(args)
                outcome, code = event["outcome"], event["code"]
                if ((outcome == "refusal" and code == 0 and not hook)
                        or (outcome == "d206" and hook)
                        or (outcome == "complete" and (hook or args.emit_ir) and code != 0)):
                    raise Incomplete("worker exit status is incompatible with the requested format")
                if event["outcome"] in ("complete", "d206") and evidence.pending:
                    raise Incomplete("a required analysis still has outstanding work")
                if hook and outcome == "refusal" and code == 0:
                    payload = json.loads(outputs.streams[0])
                    if evidence.heads and payload.get("decision") != "block":
                        raise Incomplete("required changed-head block was missing from the hook result")
                _in_time(deadline, cancelled)
                result = (event["code"], *outputs.streams)
                outbox.put(True)
                break
            if kind == "stage":
                response = outputs.path
            else:
                evidence.record(event)
                response = True
            outbox.put(response)
    except KeyboardInterrupt:
        result = None
        detail = "large-repository analysis was cancelled"
    except (Incomplete, OSError, ValueError, KeyError, TypeError) as exc:
        result = None
        detail = str(exc)
    except Exception as exc:  # Always reclaim the worker on an unexpected supervisor failure.
        result = None
        detail = f"{type(exc).__name__}: {exc}"
    decided = time.monotonic()
    outbox.put(None)
    try:
        _cleanup(tree, scratch, decided, result is not None, threads)
        if result is not None and tree.process.poll() != 0:
            raise OSError(f"worker exited with status {tree.process.returncode}")
    except (OSError, KeyboardInterrupt) as exc:
        if tree is not None:
            try:
                tree.abandon()
            except OSError as stop_error:
                exc = OSError(f"{exc}; forced termination: {stop_error}")
        detail = f"large-repository cleanup failed: {exc}; scratch: {scratch}"
        result = None
    if observe:
        observe({"kind": "timing", "analysis_seconds": decided - started,
                 "cleanup_seconds": time.monotonic() - decided, "accepted": result is not None})
    try:
        if result is None:
            if diagnostics:
                cli._advise(diagnostics)
            return _publish_failure(args, evidence, detail)
        code, stdout, stderr = result
        cli._advise(stderr)
        if outputs.path is not None:
            try:
                os.replace(outputs.path, args.coverage_report)
                outputs.path = None
            except OSError as exc:
                return _publish_failure(args, evidence, f"coverage publication failed: {exc}")
        if stdout:
            try:
                _publish_stdout(args, stdout)
            except (OSError, ValueError, AttributeError) as exc:
                cli._advise(f"checkwash: output transport failed: {exc}\n")
                return 2
        return code
    finally:
        if outputs is not None:
            try:
                outputs.withdraw()
            except OSError as exc:
                cli._advise(f"checkwash: could not remove staged coverage: {exc}\n")
