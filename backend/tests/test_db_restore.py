"""The one-time restore used to move the site to another Railway account.

The tools are stubbed: what matters here is what is refused, what is backed
up first, that a dump is restored only once, and that the password never
reaches a command line. The real pg_dump -> pg_restore round trip was
rehearsed by hand (docs/RESTORE.md).
"""

from __future__ import annotations

import subprocess

import pytest

from app.services import db_backup, db_restore
from app.storage.base import StoredFile

KEY = "backups/db/20261127T061312Z-boot.dump"
URL = "postgresql+psycopg://user:s3cr%40t@db.internal:5432/railway"


class FakeBucket:
    def __init__(self, files: dict[str, bytes] | None = None) -> None:
        self.files = dict(files or {})

    def save(self, *, key: str, data: bytes, content_type: str) -> StoredFile:
        self.files[key] = data
        return StoredFile(
            key=key, url=f"/media/{key}", size_bytes=len(data), content_type=content_type
        )

    def delete(self, key: str) -> None:
        self.files.pop(key, None)

    def exists(self, key: str) -> bool:
        return key in self.files

    def read(self, key: str) -> bytes:
        if key not in self.files:
            raise FileNotFoundError(key)
        return self.files[key]

    def keys(self) -> set[str]:
        return set(self.files)


def _runner(seen: list[list[str]], envs: list[dict[str, str]]):  # type: ignore[no-untyped-def]
    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        seen.append(command)
        envs.append(kwargs["env"])  # type: ignore[arg-type]
        return subprocess.CompletedProcess(command, 0, stdout=b"PGDMP-current")

    return run


@pytest.mark.parametrize(
    ("key", "confirm"),
    [
        ("", ""),
        (KEY, None),
        (KEY, KEY.replace("061312", "061313")),  # a typo restores nothing
        ("businesses/1/logo/a.jpg", "businesses/1/logo/a.jpg"),
        ("backups/db/../../etc.dump", "backups/db/../../etc.dump"),
        ("backups/db/x.sql", "backups/db/x.sql"),
    ],
)
def test_a_request_that_is_not_exactly_one_backup_is_refused(key: str, confirm: str | None) -> None:
    with pytest.raises(db_restore.RestoreRefused):
        db_restore.check_request(key, confirm)


def test_a_matching_request_names_the_backup() -> None:
    assert db_restore.check_request(f" {KEY} ", KEY) == KEY


def test_the_database_it_replaces_is_backed_up_first_then_restored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(db_backup, "database_is_empty", lambda _url: False)
    bucket = FakeBucket({KEY: b"PGDMP-live"})
    seen: list[list[str]] = []
    envs: list[dict[str, str]] = []

    safety = db_restore.restore(URL, bucket, KEY, run=_runner(seen, envs))  # type: ignore[arg-type]

    assert (
        safety is not None and safety.startswith("backups/db/") and safety.endswith("-manual.dump")
    )
    assert bucket.files[safety] == b"PGDMP-current"
    assert [command[0] for command in seen] == ["pg_dump", "psql", "pg_restore"]
    assert "drop schema public cascade; create schema public;" in seen[1][3]
    assert seen[2][:3] == ["pg_restore", "--no-owner", "--no-acl"]
    assert db_restore.already_restored(bucket, KEY)  # type: ignore[arg-type]


def test_an_empty_database_is_restored_without_a_safety_copy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(db_backup, "database_is_empty", lambda _url: True)
    bucket = FakeBucket({KEY: b"PGDMP-live"})
    seen: list[list[str]] = []
    assert db_restore.restore(URL, bucket, KEY, run=_runner(seen, [])) is None  # type: ignore[arg-type]
    assert [command[0] for command in seen] == ["psql", "pg_restore"]


def test_the_password_never_reaches_a_command_line(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(db_backup, "database_is_empty", lambda _url: True)
    seen: list[list[str]] = []
    envs: list[dict[str, str]] = []
    db_restore.restore(URL, FakeBucket({KEY: b"x"}), KEY, run=_runner(seen, envs))  # type: ignore[arg-type]
    assert not any("s3cr" in part for command in seen for part in command)
    assert all(env == {"PATH": env["PATH"], "PGPASSWORD": "s3cr@t"} for env in envs)


def test_a_missing_dump_changes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(db_backup, "database_is_empty", lambda _url: False)
    seen: list[list[str]] = []
    with pytest.raises(FileNotFoundError):
        db_restore.restore(URL, FakeBucket(), KEY, run=_runner(seen, []))  # type: ignore[arg-type]
    assert seen == []


def _script(monkeypatch: pytest.MonkeyPatch, bucket: FakeBucket, **env: str):  # type: ignore[no-untyped-def]
    from app.core.config import get_settings
    from scripts import restore_db

    for name, value in env.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    monkeypatch.setattr(restore_db, "configure_logging", lambda *a, **k: None)
    monkeypatch.setattr(restore_db, "get_storage", lambda: bucket)
    return restore_db


def test_a_dump_is_restored_once_even_with_the_variables_still_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bucket = FakeBucket({KEY: b"PGDMP-live", db_restore.marker_key(KEY): KEY.encode()})
    calls: list[str] = []
    monkeypatch.setattr(db_restore, "restore", lambda *a, **k: calls.append("restore"))
    script = _script(monkeypatch, bucket, RESTORE_DB_KEY=KEY, RESTORE_DB_CONFIRM=KEY)
    try:
        assert script.main() == 0
    finally:
        from app.core.config import get_settings

        get_settings.cache_clear()
    assert calls == []


def test_a_refused_or_failed_restore_stops_the_deploy(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import get_settings

    script = _script(monkeypatch, FakeBucket(), RESTORE_DB_KEY=KEY, RESTORE_DB_CONFIRM="other")
    try:
        assert script.main() == 1

        monkeypatch.setenv("RESTORE_DB_CONFIRM", KEY)
        get_settings.cache_clear()

        def broken(*_: object, **__: object) -> None:
            raise subprocess.CalledProcessError(1, ["pg_restore"])

        monkeypatch.setattr(db_restore, "restore", broken)
        assert script.main() == 1
    finally:
        get_settings.cache_clear()


def test_without_the_variable_nothing_happens(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import get_settings

    monkeypatch.delenv("RESTORE_DB_KEY", raising=False)
    calls: list[str] = []
    monkeypatch.setattr(db_restore, "restore", lambda *a, **k: calls.append("restore"))
    script = _script(monkeypatch, FakeBucket())
    try:
        assert script.main() == 0
    finally:
        get_settings.cache_clear()
    assert calls == []
