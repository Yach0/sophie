import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml
from jinja2 import Environment

ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_jobs_promote_the_pushed_digest(tmp_path: Path) -> None:
    pipeline = yaml.safe_load((ROOT / "build/dashboard.yml").read_text())
    build = pipeline["build_dashboard_image"]
    digest = "sha256:" + "a" * 64
    podman = tmp_path / "podman"
    podman.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = push ]; then\n'
        '  test "$2" = --digestfile || exit 1\n'
        f'  echo {digest} > "$3"\n'
        "fi\n"
    )
    podman.chmod(0o755)
    repo = "registry.example/sophie"
    subprocess.run(
        ["/bin/sh", "-ec", "\n".join(build["script"])],
        cwd=tmp_path,
        env={
            "PATH": f"{tmp_path}:{os.defpath}",
            "CI_REGISTRY": "registry.example",
            "CI_REGISTRY_IMAGE": repo,
            "CI_COMMIT_SHA": "testing",
        },
        check=True,
    )
    dotenv = build["artifacts"]["reports"]["dotenv"]
    assert (tmp_path / dotenv).read_text() == f"DASHBOARD_IMAGE={repo}@{digest}\n"
    for job in ("deploy_dashboard_staging", "deploy_dashboard_production"):
        assert pipeline[job]["extends"] == ".deploy_dashboard"
        assert {"job": "build_dashboard_image", "artifacts": True} in pipeline[job]["needs"]
    assert all("CI_COMMIT_SHA" not in line for line in pipeline[".deploy_dashboard"]["script"])


@pytest.mark.parametrize(
    "inventory,expected",
    [({}, ["127.0.0.1", "::1"]), ({"trusted_proxies": ["127.0.0.1", "10.1.0.2"]}, ["127.0.0.1", "::1", "10.1.0.2"])],
)
def test_rest_trusted_proxy_template(inventory: dict[str, list[str]], expected: list[str]) -> None:
    env = Environment()
    env.filters["to_json"] = json.dumps
    template = env.from_string((ROOT / "deploy/templates/rest.env.j2").read_text())
    rendered = template.render(operators=[], **inventory)
    proxies = next(line.removeprefix("TRUSTED_PROXIES=") for line in rendered.splitlines() if line.startswith("TRUSTED_PROXIES="))
    assert json.loads(proxies) == expected
