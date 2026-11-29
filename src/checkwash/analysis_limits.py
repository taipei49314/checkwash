"""Advisory notes from analysis passes that reach a resource limit during check."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar


# Fixed messages from the passes bound the size independently of the input.
_observed: ContextVar[set[str] | None] = ContextVar("checkwash_analysis_limits", default=None)


@contextmanager
def collect_limits(notes: list[str] | None):
    observed: set[str] | None = set() if notes is not None else None
    token = _observed.set(observed)
    try:
        yield
    finally:
        _observed.reset(token)
        if notes is not None and observed:
            notes.extend("analysis incomplete: " + message for message in sorted(observed))


def collecting_limits() -> bool:
    """Whether to inspect additional in-memory data solely to describe a limit."""
    return _observed.get() is not None


def note_limit(message: str) -> None:
    observed = _observed.get()
    if observed is not None:
        observed.add(message)
