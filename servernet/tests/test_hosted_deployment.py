# SPDX-License-Identifier: AGPL-3.0-only
"""Transaction checks on disposable files; no production requests or credentials."""

import importlib.util
import json
from pathlib import Path
import pytest

pytest.importorskip("fcntl", reason = "The deployment target is the Linux Passenger host")

SPEC = importlib.util.spec_from_file_location(
    "hosted_deploy", Path(__file__).parents[1] / "tools/deploy_hosted_maintenance.py"
)
deploy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deploy)


@pytest.fixture
def rollout(tmp_path):
    root = tmp_path / "app"
    for folder in ("hosted", "runtime", "tmp"):
        (root / folder).mkdir(parents = True)
    old, new = b"value=1\n", b"value = 1\n"
    wrapper = b"# preserved host entry point\n"
    (root / "passenger_wsgi.py").write_bytes(wrapper)
    rows = []
    for path in sorted(deploy.ALLOWED):
        (root / path).write_bytes(old)
        rows.append({"path": path, "before": deploy.sha(old), "after": deploy.sha(new)})
    config = root / "runtime/config.json"
    config.write_text(
        json.dumps(
            {"SERVERNET_STUDIO_SOURCE_URL": "https://example.test/old", "fixture": "unchanged"}
        )
    )
    config.chmod(0o600)
    manifest = {
        "schema": 1,
        "commit": deploy.COMMIT,
        "source_before": "https://example.test/old",
        "wrapper_sha256": deploy.sha(wrapper),
        "files": rows,
    }
    return deploy.Release(root, tmp_path / "stage", manifest), old, new


def test_install_verify_and_guarded_rollback(rollout):
    release, old, new = rollout
    before = release.config.read_bytes()
    release.prepare(lambda path: new)
    assert not (release.root / "tmp/restart.txt").exists()
    release.apply()
    release.verify()
    assert (release.root / "tmp/restart.txt").exists()
    assert json.loads(release.config.read_text())["fixture"] == "unchanged"
    assert all((release.root / p).read_bytes() == new for p in deploy.ALLOWED)
    assert (release.stage.stat().st_mode & 0o777) == 0o700
    assert all((p.stat().st_mode & 0o777) == 0o600 for p in release.stage.iterdir())
    release.rollback()
    assert release.config.read_bytes() == before
    assert all((release.root / p).read_bytes() == old for p in deploy.ALLOWED)


@pytest.mark.parametrize("mutation", ["live", "stage", "backup", "config", "intent"])
def test_conflicts_stop_before_any_live_write(rollout, mutation):
    release, old, new = rollout
    release.prepare(lambda path: new)
    if mutation == "live":
        (release.root / release.manifest["files"][0]["path"]).write_bytes(b"other=2\n")
    elif mutation == "stage":
        (release.stage / "new-0").write_bytes(b"other=2\n")
    elif mutation == "backup":
        (release.stage / "old-0").write_bytes(b"other=2\n")
    elif mutation == "config":
        release.config.write_text('{"changed":true}')
    else:
        (release.stage / "intent.json").write_text("{}")
    snapshot = {p: (release.root / p).read_bytes() for p in deploy.ALLOWED}
    with pytest.raises(RuntimeError):
        release.apply()
    assert snapshot == {p: (release.root / p).read_bytes() for p in deploy.ALLOWED}


def test_digest_and_semantic_changes_are_rejected(rollout):
    release, old, new = rollout
    with pytest.raises(RuntimeError, match = "candidate_hash_changed"):
        release.prepare(lambda path: b"value=2\n")
    for row in release.manifest["files"]:
        row["after"] = deploy.sha(b"value=2\n")
    with pytest.raises(RuntimeError, match = "runtime_semantics_changed"):
        release.prepare(lambda path: b"value=2\n")
    assert not release.stage.exists()


def test_failed_install_restores_its_own_changes(rollout, monkeypatch):
    release, old, new = rollout
    release.prepare(lambda path: new)
    real_write = deploy.write
    calls = []

    def fail_second(
        path,
        data,
        mode = 0o600,
    ):
        if path.parent == release.root / "hosted":
            calls.append(path)
            if len(calls) == 2:
                raise OSError("synthetic write failure")
        return real_write(path, data, mode)

    monkeypatch.setattr(deploy, "write", fail_second)
    with pytest.raises(OSError):
        release.apply()
    assert all((release.root / p).read_bytes() == old for p in deploy.ALLOWED)
    assert (release.stage / "rollback.json").exists()


def test_rollback_preserves_later_changes(rollout):
    release, old, new = rollout
    release.prepare(lambda path: new)
    release.apply()
    path = release.root / release.manifest["files"][0]["path"]
    path.write_bytes(b"later=3\n")
    with pytest.raises(RuntimeError, match = "live_file_changed"):
        release.rollback()
    assert path.read_bytes() == b"later=3\n"
