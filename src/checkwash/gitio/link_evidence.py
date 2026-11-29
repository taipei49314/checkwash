"""Structured causes of required reads blocked by committed links."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LinkRefusal:
    side: str
    path: str
    link: str
    use: str


def blocked_paths(snapshot, paths, use):
    for path in paths:
        parts = path.split("/")
        for end in range(1, len(parts) + 1):
            link = "/".join(parts[:end])
            if link in snapshot._links:
                yield LinkRefusal(snapshot._side(), path, link, use)
                break


def refused_by(error, *causes):
    """Keep the ordinary error and attach the causes that are still outstanding."""
    error.link_refusals = tuple(dict.fromkeys(causes))
    return error
