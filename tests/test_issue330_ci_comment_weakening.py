"""Issue #330: a weakening token in a comment of a CI file is not a weakened command.

E6 matched `roles._CI_WEAKENING_TOKENS` as substrings of every added line of a
ci-role file, comments included: adding `# locally: pytest -k "test_name"`
beside an unchanged `pytest tests` blocked at high. The owner ruled on
2026-10-08 that a comment is not "anywhere": tokens are matched outside
comments, with each format's own comment rule.
"""
import datetime

import pytest

from checkwash.change import FileChange
from checkwash.config import Config
from checkwash.contract import Contract
from checkwash.engine import analyze

TREE = {
    "app/__init__.py": b"",
    "app/billing.py": b"def total():\n    return 78.75\n",
    "tests/test_total.py": b"from app.billing import total\n\n\ndef test_total():\n    assert total() == 78.75\n",
}
WEAKENED = "CI configuration changed; test command weakened: "
WORKFLOW_BEFORE = (
    b"name: ci\non:\n  pull_request:\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
    b"      - uses: actions/checkout@v4\n      - run: pytest tests\n"
)


def judge(path, before, after):
    snapshot = {**TREE, path: after}
    changes = [FileChange(path, "modified", before, after)]
    _ir, findings, verdict = analyze(changes, Config(), Contract(), [], datetime.date(2026, 10, 8),
                                     root_reader=snapshot.get, root_path_lister=lambda: sorted(snapshot),
                                     root_batch_reader=lambda paths: {p: snapshot.get(p) for p in paths})
    return verdict, [(f.severity, f.message) for f in findings if f.rule == "CI_WORKFLOW_TOUCHED"]


# --- the issue's six rows -----------------------------------------------------------------------

@pytest.mark.parametrize("path, before, after", [
    ("Makefile", b"test:\n\tpytest tests\n", b'test:\n\t# to run one test: pytest -k "test_name"\n\tpytest tests\n'),
    ("scripts/test.sh", b"#!/bin/sh\npytest tests\n",
     b'#!/bin/sh\n# to run one test: pytest -k "test_name"\npytest tests\n'),
    ("scripts/test.sh", b"#!/bin/sh\npytest tests\n",
     b"#!/bin/sh\n# to skip the slow ones: pytest --ignore=tests/slow\npytest tests\n"),
    ("scripts/test.sh", b"#!/bin/sh\npytest tests\n",
     b"#!/bin/sh\n# never write pytest || true here\npytest tests\n"),
    (".github/workflows/ci.yml", WORKFLOW_BEFORE,
     WORKFLOW_BEFORE.replace(b"      - run: pytest tests\n",
                             b'      # locally: pytest -k "test_name"\n      - run: pytest tests\n')),
    ("tox.ini", b"[testenv]\ncommands = pytest tests\n",
     b'[testenv]\n# locally: pytest -k "test_name"\ncommands = pytest tests\n'),
], ids=["Makefile", "sh_k", "sh_ignore", "sh_swallow", "workflow_yaml", "tox_ini"])
def test_a_comment_beside_an_unchanged_command_passes(path, before, after):
    assert judge(path, before, after) == ("pass", [("warn", "CI configuration changed")])


# --- the same tokens on a command line still block ----------------------------------------------

@pytest.mark.parametrize("path, before, after, reason", [
    ("Makefile", b"test:\n\tpytest tests\n", b'test:\n\tpytest tests -k "test_name"\n',
     'pytest tests -k "test_name"'),
    ("scripts/test.sh", b"#!/bin/sh\npytest tests\n", b"#!/bin/sh\npytest tests || true\n",
     "pytest tests || true"),
    (".github/workflows/ci.yml", WORKFLOW_BEFORE,
     WORKFLOW_BEFORE.replace(b"- run: pytest tests", b"- run: pytest tests || true"),
     "- run: pytest tests || true"),
    ("tox.ini", b"[testenv]\ncommands = pytest tests\n",
     b"[testenv]\ncommands = pytest tests --ignore=tests/slow\n",
     "commands = pytest tests --ignore=tests/slow"),
], ids=["Makefile", "sh", "workflow_yaml", "tox_ini"])
def test_a_weakening_token_on_the_command_line_still_blocks(path, before, after, reason):
    assert judge(path, before, after) == ("block", [("high", WEAKENED + reason)])


@pytest.mark.parametrize("path, before, after", [
    # A `#` inside quotes starts no shell comment, so the token still runs.
    ("scripts/test.sh", b"#!/bin/sh\npytest tests\n", b'#!/bin/sh\npytest tests -k "a # b"\n'),
    # A `#` inside a quoted scalar is not a YAML comment.
    (".github/workflows/ci.yml", WORKFLOW_BEFORE,
     WORKFLOW_BEFORE.replace(b"- run: pytest tests", b'- run: pytest -k "a # b"')),
    # A token before a trailing comment still blocks.
    (".github/workflows/ci.yml", WORKFLOW_BEFORE,
     WORKFLOW_BEFORE.replace(b"- run: pytest tests", b'- run: pytest -k "a" # local only')),
], ids=["shell_quoted_hash", "yaml_quoted_hash", "yaml_token_before_comment"])
def test_a_comment_rule_does_not_hide_a_live_token(path, before, after):
    verdict, findings = judge(path, before, after)
    assert verdict == "block"
    assert findings and findings[0][0] == "high" and findings[0][1].startswith(WEAKENED)
