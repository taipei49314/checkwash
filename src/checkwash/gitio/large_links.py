"""Qualify one retry using immutable Git data links after a required read was refused."""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import tempfile

from checkwash.change import EngineError
from checkwash.gitio.large_link_policy import LinkPolicy, bounded_blobs
from checkwash.gitio.snapshot import (
    MAX_BATCH_BYTES, MAX_INVENTORY_PATHS, MAX_LINK_TEXT_BYTES, IncompleteInventory, _folded, _link_walk, _run,
)

MAX_COMMON_LINKS = 4096
MAX_REBUILT_DIRECTORIES = 1024
MAX_LEAF_NAMES = 20_000


class LinkBuildError(EngineError):
    """The links were qualified but their temporary read-only view could not be built."""


@dataclass
class LinkRetry:
    repo: str
    base: str
    head: str
    aliases: dict[str, str]


def _prefixes(path):
    parts = path.split("/")
    return ("/".join(parts[:i]) for i in range(1, len(parts) + 1))


class _Tree:
    def __init__(self, snapshot, config):
        self.snapshot = snapshot
        self.entries = {}
        snapshot.list_paths(objects=self.entries)
        self.children = {}
        for path in self.entries:
            parent, _, name = path.rpartition("/")
            self.children.setdefault(parent, []).append(name)
        self.paths = sorted(self.entries)
        self.folded = Counter(_folded(path) for path in self.paths)
        self.policy = LinkPolicy(snapshot, config)

    def resolve(self, path, text):
        s = self.snapshot
        return _link_walk(path, text, s._tree_entries, s._trees, s._opaque, self.folded)

    def descendants(self, target):
        yield target
        prefix = target + "/"
        for i in range(bisect_left(self.paths, prefix), len(self.paths)):
            path = self.paths[i]
            if not path.startswith(prefix):
                break
            yield path


def _admissible(trees, link, text, protected, data_proofs):
    """Prove one whole alias independently of space left in the combined view."""
    base, head = trees
    kind, target = head.resolve(link, text)
    if (not target or kind not in ("file", "directory") or base.resolve(link, text) != (kind, target)
            or base.entries[target] != head.entries[target]):
        return None
    if not all(t.folded[_folded(p)] == 1 for t in trees for p in (*_prefixes(link), *_prefixes(target))):
        return None
    if any(p == link or p.startswith(link + "/") or p == target or p.startswith(target + "/")
           or link.startswith(p + "/") or target.startswith(p + "/") for p in protected):
        return None

    leaves = []
    directories = 0
    for path in head.descendants(target):
        alias = link + path[len(target):]
        mode = head.entries[path][0]
        directory = mode == b"040000"
        if mode not in (b"100644", b"040000") or any(
            not t.policy.same_roles(alias, path) or not t.policy.permits_path(path, directory=directory)
            or not t.policy.permits_path(alias, directory=directory) for t in trees):
            return None
        # Distinct child names must remain distinct under the same second root.
        if any(t.folded[_folded(path)] != 1 or (alias != link and _folded(alias) in t.folded) for t in trees):
            return None
        if directory:
            directories += 1
        else:
            leaves.append(path)
    object_id = head.entries[target][2]
    if object_id not in data_proofs:
        data = bounded_blobs(head.snapshot, leaves)
        data_proofs[object_id] = data is not None and all(not body.startswith(b"#!") for body in data.values())
    return (target, len(leaves), directories) if data_proofs[object_id] else None


def _selected(trees, required, protected):
    base, head = trees
    if not all(t.policy.known for t in trees):
        return None
    common = sorted(base.snapshot._links & head.snapshot._links)
    sized = []
    for path in common:
        entry = head.snapshot._tree_entries[path]
        if base.snapshot._tree_entries[path] == entry and entry[2] <= MAX_LINK_TEXT_BYTES:
            sized.append((path, entry[1], entry[2]))
    if sum(size for _, _, size in sized) > MAX_BATCH_BYTES:
        return None
    texts = head.snapshot._read_objects(sized)
    aliases = {}
    ancestors = {""}
    new_files = new_dirs = 0
    projected = set()
    data_proofs = {}
    for link, _, _ in sized:
        candidate = _admissible(trees, link, texts[link], protected, data_proofs)
        if candidate is None:
            continue
        target, leaves, directories = candidate
        if len(aliases) == MAX_COMMON_LINKS or new_files + leaves > MAX_LEAF_NAMES:
            return None
        new_dirs += directories
        new_files += leaves
        # A file link keeps its existing inventory slot. A directory link
        # replaces one leaf by its descendants and adds its target directories.
        extra = new_files - len(aliases) - 1
        if any(len(t.snapshot._tree_entries) + len(t.snapshot._opaque) + extra > MAX_INVENTORY_PATHS
               or len(t.snapshot._trees) + new_dirs > MAX_INVENTORY_PATHS for t in trees):
            return None
        for parent in _prefixes(link):
            if parent != link:
                ancestors.add(parent)
                if len(ancestors) > MAX_REBUILT_DIRECTORIES:
                    return None
        for path in head.descendants(target):
            name = _folded(link + path[len(target):])
            if name in projected:
                return None
            projected.add(name)
        aliases[link] = target
    return (aliases, ancestors) if required <= aliases.keys() else None


def _private_git(repo, args, data=None):
    # The private store's environment cannot redirect writes to the caller's
    # object store, index, refs, templates or a signing command.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_AUTHOR_NAME="CheckWash", GIT_AUTHOR_EMAIL="local@invalid",
               GIT_AUTHOR_DATE="1700000000 +0000", GIT_COMMITTER_NAME="CheckWash",
               GIT_COMMITTER_EMAIL="local@invalid", GIT_COMMITTER_DATE="1700000000 +0000")
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], input=data, env=env,
                                capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LinkBuildError(f"private link view: git {args[0]} could not complete") from error
    if result.returncode:
        raise LinkBuildError(f"private link view: git {args[0]} failed")
    return result.stdout.strip()


def _write_view(store, tree, aliases, ancestors, parent=None):
    written = {}
    for folder in sorted(ancestors, key=lambda p: (-len(p.split("/")) if p else 0, p)):
        records = []
        for name in tree.children[folder]:
            path = folder + "/" + name if folder else name
            mode, kind, oid = tree.entries[aliases.get(path, path)]
            oid = written.get(path, oid)
            records.append(b" ".join((mode, kind, oid)) + b"\t" + name.encode("utf-8") + b"\0")
        written[folder] = _private_git(store, ["mktree", "-z"], b"".join(records))
    args = ["commit-tree", written[""].decode("ascii"), "-m", "CheckWash data link view"]
    if parent is not None:
        args.extend(["-p", parent])
    return _private_git(store, args).decode("ascii")


def prepare_link_retry(refusal, base_snapshot, head_snapshot, config, scratch_dir, *, policy_paths=()):
    """Return one qualified pair, or None to keep the ordinary refusal.

    Only the first attempt's terminal exception supplies required link evidence.
    Original-source I/O uses the ordinary Git error route. A private build error
    is reported separately by the caller. The supervisor owns scratch cleanup.
    """
    causes = getattr(refusal, "link_refusals", ())
    if not causes or any(c.side not in {"base", "head"} for c in causes):
        return None
    directed = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR",
                "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE", "GIT_REPLACE_REF_BASE")
    if any(os.environ.get(name) for name in directed):
        return None
    repo = base_snapshot.repo
    if (_run(repo, ["config", "--get-regexp", r"^(extensions\.partialclone|remote\..*\.promisor)$"], no_matches=True)
            or _run(repo, ["for-each-ref", "--count=1", "--format=%(refname)", "refs/replace/"])):
        return None
    try:
        trees = [_Tree(s, config) for s in (base_snapshot, head_snapshot)]
    except IncompleteInventory:
        return None
    protected = {".checkwash", ".greenwash", *(p for p in policy_paths if p)}
    plan = _selected(trees, {c.link for c in causes}, protected)
    if plan is None:
        return None
    aliases, ancestors = plan
    original = Path(base_snapshot.repo).resolve()
    objects = _run(original, ["rev-parse", "--path-format=absolute", "--git-path", "objects"])
    objects = Path(os.fsdecode(objects).rstrip("\r\n")).resolve()
    scratch = Path(scratch_dir).resolve()
    if (scratch.is_relative_to(original) or scratch.is_relative_to(objects.parent)
            or any(c in str(objects) for c in '\r\n"')):
        raise LinkBuildError("private link view requires a separate scratch directory and a usable object store")
    try:
        store = Path(tempfile.mkdtemp(dir=scratch, prefix="links-"))
        fmt = "sha256" if len(base_snapshot._rev()) == 64 else "sha1"
        _private_git(store, ["init", "--bare", "--quiet", "--template=", f"--object-format={fmt}"])
        (store / "objects/info/alternates").write_bytes(os.fsencode(objects.as_posix()) + b"\n")
    except OSError as error:
        raise LinkBuildError("private link view could not initialize its object store") from error
    base = _write_view(store, trees[0], aliases, ancestors)
    head = _write_view(store, trees[1], aliases, ancestors, parent=base)
    return LinkRetry(str(store), base, head, aliases)
