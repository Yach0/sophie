from __future__ import annotations

from functools import cache
from threading import Lock

from ussr.sparse_student import SparseStudent

_MODEL_LOAD_LOCK = Lock()


@cache
def load_classifier() -> SparseStudent:
    return SparseStudent.load()


def match_spam(text: str, links: tuple[str, ...] = ()) -> float | None:
    with _MODEL_LOAD_LOCK:
        classifier = load_classifier()
    return classifier.match_score(text, links)


if __name__ == "__main__":
    spam = match_spam("Send an advance fee to collect your guaranteed cash prize now.")
    recovery = match_spam("Where can I attach my recovery log?")
    if spam is None or recovery is not None:
        raise RuntimeError("Compact USSR model failed the smoke check")
    print("Verified the bundled compact USSR model")
