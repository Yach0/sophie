from pathlib import Path
from shlex import split
from subprocess import run

import pytest


@pytest.mark.parametrize("use_override", [False, True])
def test_run_tests_writes_allure_results_outside_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, use_override: bool
) -> None:
    project_root = Path(__file__).resolve().parents[1]
    state_dir = tmp_path / "local state"
    monkeypatch.setenv("XDG_STATE_HOME", str(state_dir))
    monkeypatch.delenv("ALLURE_RESULTS_DIR", raising=False)
    if use_override:
        expected = tmp_path / "custom reports"
        monkeypatch.setenv("ALLURE_RESULTS_DIR", str(expected))
    else:
        expected = state_dir / "sophie" / "allure-results" / project_root.relative_to("/")

    result = run(["make", "--dry-run", "run_tests"], cwd=project_root, check=True, capture_output=True, text=True)

    assert f"--alluredir={expected}" in split(result.stdout)
