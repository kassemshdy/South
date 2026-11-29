"""A one-time restore of a database backup into this site's database, at boot.

Moving the site to another Railway account (27 Nov 2026) needs the live
database inside the new project, and nothing outside Railway can reach either
Postgres. The live API already writes ``pg_dump`` archives to
``backups/db/`` and the media replica copies them into the new site's bucket,
so the new API restores one of them itself, from its own bucket, when two
variables name it:

- ``RESTORE_DB_KEY`` -- the ``backups/db/<stamp>-<reason>.dump`` to restore;
- ``RESTORE_DB_CONFIRM`` -- the same key again, so a typo restores nothing.

It replaces the whole ``public`` schema, so it is careful in three ways:

- **The database it replaces is backed up first** (a ``manual`` backup into
  the same bucket), unless it was empty, so a wrong key can be undone.
- **It runs once per dump.** A marker, ``backups/restored/<file>.done``, is
  written to the bucket after a restore, and a boot that finds it does
  nothing: the variables may stay set across redeploys without restoring the
  same old data over newer writes.
- **A refusal or a failed restore stops the deploy** (the start command runs
  under ``set -e``). Someone asked for a restore; serving the old database,
  or half of the new one, as though it had worked would be worse.

The dump is as private as an ID scan: it is read from the bucket into a
temporary file only for ``pg_restore``, and the database password reaches the
tools only through ``PGPASSWORD`` (``db_backup.libpq_url``).
"""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from pathlib import Path

from app.services import db_backup
from app.storage.base import StorageBackend

logger = logging.getLogger("app.services.db_restore")

_DUMP_PREFIX = f"{db_backup.FOLDER}/db/"
MARKER_PREFIX = f"{db_backup.FOLDER}/restored/"


class RestoreRefused(Exception):
    """The request is not one this will act on; nothing was changed."""


def check_request(key: str | None, confirm: str | None) -> str:
    """The key to restore, or ``RestoreRefused`` saying why not."""
    key = (key or "").strip()
    if not key:
        raise RestoreRefused("RESTORE_DB_KEY is empty")
    if (confirm or "").strip() != key:
        raise RestoreRefused("RESTORE_DB_CONFIRM does not repeat RESTORE_DB_KEY")
    name = key[len(_DUMP_PREFIX) :]
    if not key.startswith(_DUMP_PREFIX) or not name.endswith(".dump") or "/" in name:
        raise RestoreRefused(f"{key} is not a backup in {_DUMP_PREFIX}")
    return key


def marker_key(key: str) -> str:
    """Where the record that ``key`` was restored lives in the bucket."""
    return f"{MARKER_PREFIX}{key.rsplit('/', 1)[-1]}.done"


def already_restored(storage: StorageBackend, key: str) -> bool:
    return storage.exists(marker_key(key))


def _env(password: str | None) -> dict[str, str]:
    # Only what the tools need, not os.environ: an error report carries a
    # frame's locals, and the process environment holds every secret.
    env = {"PATH": os.environ.get("PATH", "")}
    if password:
        env["PGPASSWORD"] = password
    return env


def restore(
    database_url: str,
    storage: StorageBackend,
    key: str,
    *,
    run: db_backup.Runner = subprocess.run,
) -> str | None:
    """Replace the database with the dump at ``key``.

    Returns the key of the backup taken of the database it replaced, or None
    when that database was empty.
    """
    data = storage.read(key)  # first: a missing dump changes nothing
    safety = None
    if not db_backup.database_is_empty(database_url):
        safety = db_backup.back_up(database_url, storage, reason="manual", run=run)
        logger.info("Database before the restore backed up as %s", safety)

    target, password = db_backup.libpq_url(database_url)
    env = _env(password)
    with tempfile.TemporaryDirectory() as folder:
        archive = Path(folder) / "restore.dump"
        archive.write_bytes(data)
        run(
            [
                "psql",
                "--no-psqlrc",
                "--set=ON_ERROR_STOP=1",
                "--command=drop schema public cascade; create schema public;",
                target,
            ],
            capture_output=True,
            check=True,
            timeout=300,
            env=env,
        )
        run(
            ["pg_restore", "--no-owner", "--no-acl", "--dbname", target, str(archive)],
            capture_output=True,
            check=True,
            timeout=1800,
            env=env,
        )
    storage.save(key=marker_key(key), data=key.encode(), content_type="text/plain")
    logger.info("Database restored from %s (%d bytes)", key, len(data))
    return safety
