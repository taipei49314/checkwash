"""Regression checks for adoption, documented evidence and catalog drift."""

import json
import pathlib
import re
import runpy

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_frontend_matrix_covers_rules_and_cites_the_expected_fixtures():
    from checkwash.cases import parse_case
    from checkwash.detectors import REGISTRY
    from checkwash.frontends.javascript.paths import _JEST_EXTENSIONS

    guide = ROOT / "docs" / "frontend-admission.md"
    table = guide.read_text(encoding="utf-8").split("### Input boundaries", 1)[0]
    rules = []
    for line in table.splitlines():
        if not line.startswith("| `"):
            continue
        rule, evidence, python, javascript, go = (cell.strip() for cell in line.strip("|").split("|"))
        rule = rule.strip("`")
        rules.append(rule)
        assert "](" in line, rule
        for cell, extensions in ((evidence, set()), (python, {"py"}), (javascript, _JEST_EXTENSIONS),
                                 (go, {"go"})):
            for link in re.findall(r"\]\(([^)]+)\)", cell):
                witness = guide.parent / link
                text = witness.read_text(encoding="utf-8")
                if witness.suffix == ".gwcase":
                    case = parse_case(text)
                    assert rule in {entry["rule"] for entry in case.expect}, (rule, link)
                    changed = case.before.keys() | case.after.keys()
                    suffixes = {pathlib.Path(path).suffix.lstrip(".") for path in changed}
                    assert not extensions or extensions & suffixes, (rule, link)
                else:
                    assert rule in text, (rule, link)

    assert len(rules) == len(set(rules))
    assert set(rules) == set(REGISTRY) | {"EXEMPTION_ADDED"}
    _check_go_api_inventory()


def _check_go_api_inventory():
    from checkwash.frontends.go import integers
    from checkwash.frontends.go.frontend import _FAIL, _SKIP, _TESTIFY, _UNJUDGED, parse_go
    from checkwash.ir.diffalign import align_file

    text = (ROOT / "docs" / "go-api-inventory.md").read_text(encoding="utf-8")
    standard, testify = text.split("## Testify package functions")
    std = {}
    for line in standard.splitlines():
        if line.startswith("| `"):
            method, reading, _, upstream = (s.strip(" `") for s in line.strip("|").split("|"))
            assert f"https://pkg.go.dev/testing#T.{method})" in upstream
            std[method] = reading
    assert {m for m, reading in std.items() if reading == "Failure guard"} == _FAIL
    assert {m for m, reading in std.items() if reading == "Skip marker"} == _SKIP
    assert std["Run"] == "Subtest registration"

    path = "clock_test.go"
    for method, reading in std.items():
        arg = '"value"' if method in {"Error", "Errorf", "Fatal", "Fatalf", "Skip", "Skipf", "Log", "Logf"} else ""
        body = f"t.{method}({arg})"
        if reading == "Failure guard":
            body = "if got != 3 { " + body + " }"
        elif reading == "Subtest registration":
            body = 't.Run("evening", func(child *testing.T) {})'
        head = 'package clock\nimport "testing"\nfunc TestClock(t *testing.T) {\n'
        parsed = parse_go((head + body + "\n}").encode())
        assert not parsed.frontend_gaps, method
        side = parsed.units[0].side
        if reading == "Failure guard":
            [assertion] = side.assertions
            assert (assertion.predicate, assertion.positive) == ("eq_strict", True), method
        elif reading == "Skip marker":
            assert [m.name for m in side.markers] == ["test.skip"], method
        elif reading == "Subtest registration":
            assert [u.qualname for u in parsed.units] == ["TestClock", "TestClock/evening"]
        else:
            assert reading == "No assertion" and not side.assertions and not side.markers, method

    methods = {}
    for line in testify.splitlines():
        if not line.startswith("| `"):
            continue
        method, args, predicate, polarity, upstream = (s.strip(" `") for s in line.strip("|").split("|"))
        assert method not in methods
        methods[method] = predicate
        for package in ("assert", "require"):
            head = (f'package clock\nimport ("testing"; api "github.com/stretchr/testify/{package}")\n'
                    'func TestClock(t *testing.T) {\n')
            for suffix in ("", "f"):
                name = method + suffix
                assert f"https://pkg.go.dev/github.com/stretchr/testify/{package}#{name})" in upstream
                message = ', "value"' if suffix else ""
                call = f"api.{name}(t, {args}{message})\n"
                parsed = parse_go((head + call + "}").encode())
                [fact] = parsed.units[0].side.assertions
                if predicate in {"unknown", "integer-dependent"}:
                    assert fact.form == "unknown" and fact.strength is None and parsed.frontend_gaps
                else:
                    assert (fact.predicate, fact.positive) == (predicate, polarity == "positive")
                    assert not parsed.frontend_gaps
                same = parse_go((head + "// ordinary comment\n" + call + "}").encode())
                removed = parse_go((head + "}").encode())
                unchanged = align_file(path, "test", "modified", parsed, same).units[0].delta
                loss = align_file(path, "test", "modified", parsed, removed).units[0].delta
                assert not unchanged.assertions_removed and len(unchanged.assertion_pairs) == 1, name
                assert len(loss.assertions_removed) == 1, name
    assert {m for m, predicate in methods.items() if predicate == "unknown"} == _UNJUDGED
    assert {m for m, predicate in methods.items() if predicate == "integer-dependent"} == integers.METHODS
    assert methods.keys() == _TESTIFY.keys() | _UNJUDGED | integers.METHODS


def test_failure_ledger_preserves_lettered_fixture_references(tmp_path):
    # The old digits-only expression discarded the entire 87a header.
    cases = tmp_path / "tests" / "cases"
    cases.mkdir(parents=True)
    (cases / "metadata.gwcase").write_text(
        "name: catalog-only\nbypass: 77, 87a\n=== before\n"
        "bypass: 999\n", encoding="utf-8"
    )
    module = runpy.run_path(str(ROOT / "benchmarks" / "make_failures.py"))
    claims = module["fixture_claims"]
    claims.__globals__["ROOT"] = str(tmp_path)
    assert claims() == {"77": ["metadata.gwcase"], "87a": ["metadata.gwcase"]}


def test_enterprise_required_context_matches_shipped_ruleset():
    payload = json.loads((ROOT / "action" / "required-ruleset.json").read_text(encoding="utf-8"))
    contexts = {
        item["context"]
        for rule in payload["rules"] if rule["type"] == "required_status_checks"
        for item in rule["parameters"]["required_status_checks"]
    }
    text = (ROOT / "docs" / "enterprise.md").read_text(encoding="utf-8")
    documented = set(re.findall(r"Require status context `([^`]+)`", text))
    assert documented == contexts


def test_stability_json_envelope_matches_actual_renderer():
    from checkwash.change import UnreadSide
    from checkwash.ir.model import IR
    from checkwash.report.jsonout import findings_to_json

    def keys(payload):
        return (set(payload) - {"run"}) | {f"run.{key}" for key in payload["run"]}

    # Rendering a report needs neither a repository nor detector input. It is
    # rendered twice: empty, and with one unread side, the one key so far
    # that is omitted when empty (#454 ruling, 2(b)).
    empty = json.loads(findings_to_json(IR(base="BASE", head="HEAD"), [], "pass"))
    full = json.loads(findings_to_json(IR(base="BASE", head="HEAD"), [], "pass",
                                       unread=[UnreadSide("assets/logo.png", "head", 1_500_000, 1_000_000)]))
    text = (ROOT / "docs" / "stability.md").read_text(encoding="utf-8")
    table = text.split("Current keys, closed:", 1)[1].split("Each finding object", 1)[0]
    rows = [line.split("|") for line in table.splitlines() if line.startswith("| `")]
    documented = {key for cells in rows for key in re.findall(r"`([^`]+)`", cells[1])}
    optional = {key for cells in rows if "omitted when empty" in cells[2]
                for key in re.findall(r"`([^`]+)`", cells[1])}
    assert documented == keys(full)
    assert documented - optional == keys(empty)
