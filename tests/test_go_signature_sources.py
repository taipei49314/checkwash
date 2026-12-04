"""Bound the package context used to compare Go assertion semantics."""

import pytest

from checkwash.change import FileChange
from checkwash.frontends.go.signatures import package_return_types


TEST = "calendar/month_test.go"
FACTORY = b"package calendar\nfunc Actual() *int { return nil }\n"


@pytest.mark.parametrize("name,source", [
    ("month_windows.go", FACTORY),
    ("month.go", b"//go:build debug\n\n" + FACTORY),
    ("month.go", FACTORY.replace(b"package calendar", b"package calendar_test")),
    ("month.go", FACTORY + b"type ( int = string )\n"),
    ("month.go", FACTORY + b"var ( first, nil int )\n"),
])
def test_conditional_external_or_shadowed_signature_is_unknown(name, source):
    files = {TEST: b"package calendar\n", "calendar/" + name: source}
    lookup = package_return_types([], lambda: list(files), files.get)
    assert lookup(TEST) == {}


def test_signature_survives_file_rename_between_snapshots():
    old, new = "calendar/old.go", "calendar/new.go"
    change = FileChange(path=new, old_path=old, status="renamed", before=FACTORY, after=FACTORY)
    head = {TEST: b"package calendar\n", new: FACTORY}
    lookup = package_return_types([change], lambda: list(head), head.__getitem__)
    assert lookup(TEST) == {"Actual": "*int"}


def test_oversized_package_needs_no_source_reads():
    paths = [TEST, *(f"calendar/day{n}.go" for n in range(32))]

    def unexpected_read(path):
        pytest.fail(f"source read beyond package inventory limit: {path}")

    lookup = package_return_types([], lambda: paths, unexpected_read)
    assert lookup(TEST) == {}
