import pytest

from sophie_bot.db.models.antispam import AntispamMode
from sophie_bot.modules.antispam.handlers import parse_antispam_mode
from sophie_bot.utils.exception import SophieException


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("off", AntispamMode.OFF),
        ("normal", AntispamMode.NORMAL),
        ("STRICT", AntispamMode.STRICT),
        ("<off>", AntispamMode.OFF),
        ("<Strict>", AntispamMode.STRICT),
        ("[normal]", AntispamMode.NORMAL),
        (" <off> ", AntispamMode.OFF),
    ],
)
def test_parse_antispam_mode_accepts_valid_values(raw: str, expected: AntispamMode) -> None:
    assert parse_antispam_mode(raw) is expected


@pytest.mark.parametrize("raw", ["foo", "<off/normal/strict>", "", "<>"])
def test_parse_antispam_mode_rejects_invalid_values(raw: str) -> None:
    with pytest.raises(SophieException):
        parse_antispam_mode(raw)
