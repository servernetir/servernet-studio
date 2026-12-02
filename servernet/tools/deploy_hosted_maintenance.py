# SPDX-License-Identifier: AGPL-3.0-only
"""Scoped, reversible deployment of the reviewed hosted formatting maintenance.

This does not use or extend the Laravel web-release profiles. It updates only the
eight customer-service Python files in the adjacent sealed manifest. The local
engine, desktop artifacts, dependencies, credentials and database are excluded.
"""

import ast
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request

COMMIT = "3b66d023b91195f294c24eb151090c7c8d95c4e9"
ALLOWED = {
    f"hosted/{name}.py"
    for name in (
        "app",
        "config",
        "connectors",
        "desktop",
        "gmail",
        "media",
        "passenger",
        "projects",
    )
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def regular(path, private = False):
    for parent in [path, *path.parents]:
        require(not parent.is_symlink(), "symlink_path")
    info = path.stat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "not_regular")
    require(info.st_uid == os.getuid(), "wrong_owner")
    require(not info.st_mode & 0o022, "writable_by_others")
    if private:
        require(stat.S_IMODE(info.st_mode) in (0o400, 0o600), "not_private")
    return path.read_bytes()


def write(
    path,
    data,
    mode = 0o600,
):
    require(not path.is_symlink(), "symlink_destination")
    fd, temporary = tempfile.mkstemp(prefix = ".studio-release-", dir = path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class Release:
    def __init__(self, root, stage, manifest):
        require(manifest["schema"] == 1 and manifest["commit"] == COMMIT, "wrong_manifest")
        rows = manifest["files"]
        require(len(rows) == len(ALLOWED) and {r["path"] for r in rows} == ALLOWED, "wrong_scope")
        self.root, self.stage, self.manifest = root, stage, manifest
        self.config = root / "runtime/config.json"

    def check_files(self, phase):
        for row in self.manifest["files"]:
            require(sha(regular(self.root / row["path"])) == row[phase], "live_file_changed")
        require(
            sha(regular(self.root / "passenger_wsgi.py")) == self.manifest["wrapper_sha256"],
            "wrapper_changed",
        )

    def prepare(self, fetch):
        require(not self.stage.exists(), "existing_attempt")
        self.check_files("before")
        configuration = regular(self.config, private = True)
        values = json.loads(configuration)
        require(
            values["SERVERNET_STUDIO_SOURCE_URL"] == self.manifest["source_before"],
            "source_changed",
        )
        candidates = []
        for row in self.manifest["files"]:
            old = regular(self.root / row["path"])
            new = fetch(row["path"])
            require(len(new) <= 1_000_000 and sha(new) == row["after"], "candidate_hash_changed")
            # This rollout is formatting only, independently enforced on the host.
            require(
                ast.dump(ast.parse(old)) == ast.dump(ast.parse(new)), "runtime_semantics_changed"
            )
            candidates.append((old, new, stat.S_IMODE((self.root / row["path"]).stat().st_mode)))
        values["SERVERNET_STUDIO_SOURCE_URL"] = (
            "https://github.com/servernetir/servernet-studio/tree/" + COMMIT
        )
        after = (json.dumps(values, indent = 2) + "\n").encode()
        self.stage.mkdir(mode = 0o700)
        for index, (old, new, mode) in enumerate(candidates):
            write(self.stage / f"old-{index}", old)
            write(self.stage / f"new-{index}", new)
        write(self.stage / "config-before", configuration)
        write(self.stage / "config-after", after)
        plan = {
            "created": int(time.time()),
            "modes": [c[2] for c in candidates],
            "config_mode": stat.S_IMODE(self.config.stat().st_mode),
            "config_before": sha(configuration),
            "config_after": sha(after),
        }
        write(self.stage / "plan.json", json.dumps(plan).encode())

    def plan(self):
        return json.loads(regular(self.stage / "plan.json", private = True))

    def restart(self):
        target = self.root / "tmp/restart.txt"
        require(not target.is_symlink() and not target.parent.is_symlink(), "restart_symlink")
        target.touch()

    def apply(self):
        require(not (self.stage / "intent.json").exists(), "existing_apply_intent_reconcile_first")
        plan = self.plan()
        require(0 <= time.time() - plan["created"] < 1800, "plan_expired")
        self.check_files("before")
        require(sha(regular(self.config, private = True)) == plan["config_before"], "config_changed")
        # Validate all prepared bytes and backup copies before the first live write.
        for index, row in enumerate(self.manifest["files"]):
            require(
                sha(regular(self.stage / f"new-{index}", True)) == row["after"], "stage_changed"
            )
            require(
                sha(regular(self.stage / f"old-{index}", True)) == row["before"], "backup_changed"
            )
        for phase in ("before", "after"):
            require(
                sha(regular(self.stage / ("config-" + phase), True)) == plan["config_" + phase],
                "config_stage_changed",
            )
        write(self.stage / "intent.json", b'{"action":"apply"}\n')
        changed = []
        try:
            for index, row in enumerate(self.manifest["files"]):
                require(
                    sha(regular(self.root / row["path"])) == row["before"], "concurrent_file_change"
                )
                write(
                    self.root / row["path"],
                    regular(self.stage / f"new-{index}", True),
                    plan["modes"][index],
                )
                changed.append(index)
            require(
                sha(regular(self.config, True)) == plan["config_before"], "concurrent_config_change"
            )
            write(self.config, regular(self.stage / "config-after", True), plan["config_mode"])
            self.restart()
            self.verify()
        except BaseException:
            # Never overwrite concurrent changes, including while rolling back.
            for index in reversed(changed):
                row = self.manifest["files"][index]
                require(sha(regular(self.root / row["path"])) == row["after"], "rollback_conflict")
                write(
                    self.root / row["path"],
                    regular(self.stage / f"old-{index}", True),
                    plan["modes"][index],
                )
            if sha(regular(self.config, True)) == plan["config_after"]:
                write(self.config, regular(self.stage / "config-before", True), plan["config_mode"])
            self.restart()
            write(self.stage / "rollback.json", b'{"status":"rolled_back"}\n')
            raise
        write(
            self.stage / "receipt.json",
            json.dumps(
                {
                    "status": "installed_pending_http_acceptance",
                    "commit": COMMIT,
                    "files": len(ALLOWED),
                }
            ).encode(),
        )

    def verify(self):
        self.check_files("after")
        require(sha(regular(self.config, True)) == self.plan()["config_after"], "config_changed")

    def rollback(self):
        self.verify()
        plan = self.plan()
        for index, row in enumerate(self.manifest["files"]):
            require(
                sha(regular(self.stage / f"old-{index}", True)) == row["before"], "backup_changed"
            )
        require(
            sha(regular(self.stage / "config-before", True)) == plan["config_before"],
            "backup_changed",
        )
        for index in reversed(range(len(self.manifest["files"]))):
            row = self.manifest["files"][index]
            require(sha(regular(self.root / row["path"])) == row["after"], "rollback_conflict")
            write(
                self.root / row["path"],
                regular(self.stage / f"old-{index}", True),
                plan["modes"][index],
            )
        require(sha(regular(self.config, True)) == plan["config_after"], "rollback_conflict")
        write(self.config, regular(self.stage / "config-before", True), plan["config_mode"])
        self.restart()
        self.check_files("before")
        write(self.stage / "rollback.json", b'{"status":"rolled_back"}\n')


def main():
    require(
        len(sys.argv) == 2 and sys.argv[1] in ("prepare", "apply", "verify", "rollback"),
        "usage_prepare_apply_verify_rollback",
    )
    home = Path("/home/servernetcloud")
    require(os.getuid() != 0 and Path.home() == home, "wrong_account")
    root = home / "studio-stage.sOsXeb/servernet"
    registered = json.loads(
        subprocess.check_output(
            ["/usr/local/cpanel/bin/uapi", "--output=json", "PassengerApps", "list_applications"]
        )
    )["result"]["data"]["ServerNetStudio"]
    require(
        registered["path"] == str(root)
        and registered["domain"] == "studio.servernet.cloud"
        and str(registered["enabled"]) == "1",
        "registration_changed",
    )
    manifest = json.loads(
        regular(Path(__file__).with_name("hosted-maintenance-20261202.json"), True)
    )
    stage = home / "deploy-backups/studio-hosted-maintenance-20261202-3b66d023b911"
    locks = [
        home / "servernet_app/storage/framework/servernet-release.lock",
        root / "runtime/catalogue-release.lock",
    ]
    handles = []
    try:
        for path in locks:
            require(not path.is_symlink(), "lock_symlink")
            handle = path.open("a")
            handles.append(handle)
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        release = Release(root, stage, manifest)
        if sys.argv[1] == "prepare":

            def fetch(path):
                with urllib.request.urlopen(
                    f"https://raw.githubusercontent.com/servernetir/servernet-studio/{COMMIT}/servernet/{path}",
                    timeout = 30,
                ) as response:
                    return response.read(1_000_001)

            release.prepare(fetch)
        elif sys.argv[1] == "apply":
            release.apply()
        elif sys.argv[1] == "rollback":
            release.rollback()
        else:
            release.verify()
        print(
            json.dumps(
                {"status": sys.argv[1] + "_completed", "files": len(ALLOWED), "commit": COMMIT}
            )
        )
    finally:
        for handle in reversed(handles):
            handle.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Private config contents and subprocess output never enter diagnostic errors.
        reason = str(error)
        if not (
            type(error) is RuntimeError
            and reason.isascii()
            and len(reason) < 70
            and reason.replace("_", "").isalnum()
        ):
            reason = type(error).__name__
        print(json.dumps({"status": "stopped_reconcile_attempt_before_retry", "reason": reason}))
        raise SystemExit(1)
