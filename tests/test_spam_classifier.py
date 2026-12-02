from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from shlex import split
from subprocess import run
from unittest.mock import MagicMock, call

import pytest

from sophie_bot.utils import spam_classifier


def test_source_checkout_checks_bundled_model() -> None:
    project_root = Path(__file__).resolve().parents[1]
    result = run(
        ["make", "--dry-run", "spam_model", "ASS_PATH="],
        cwd=project_root,
        check=True,
        capture_output=True,
        text=True,
    )
    commands = [split(line) for line in result.stdout.splitlines()]
    assert ["uv", "run", "python", "sophie_bot/utils/spam_classifier.py"] in commands


@pytest.fixture
def classifier_cache() -> Iterator[None]:
    spam_classifier.load_classifier.cache_clear()
    yield
    spam_classifier.load_classifier.cache_clear()


def test_compact_classifier_loads_once_and_receives_embedded_destinations(
    monkeypatch: pytest.MonkeyPatch, classifier_cache: None
) -> None:
    model = MagicMock()
    model.match_score.side_effect = [0.9, None]
    loader = MagicMock(return_value=model)
    monkeypatch.setattr(spam_classifier.SparseStudent, "load", loader)

    text = "Read the guide"
    links = ("https://example.test/guide",)
    assert spam_classifier.match_spam(text, links) == 0.9
    assert spam_classifier.match_spam(text) is None
    model.match_score.assert_has_calls([call(text, links), call(text, ())])
    loader.assert_called_once_with()


def test_bundled_compact_model_scores_recovery_and_spam(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, classifier_cache: None
) -> None:
    monkeypatch.chdir(tmp_path)
    recovery = spam_classifier.match_spam(
        "OrangeFox boots but /data does not mount after the update. Where can I attach the log?",
        ("https://wiki.orangefox.tech/guides/base",),
    )
    spam = spam_classifier.match_spam("Send an advance fee to collect your guaranteed cash prize now.")
    assert recovery is None
    assert spam is not None and spam > 0.5
