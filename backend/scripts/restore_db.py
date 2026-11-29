"""Restore ``RESTORE_DB_KEY`` from the bucket into the database, once.

Runs from the API container's start command before the boot backup and the
migrations, only when ``RESTORE_DB_KEY`` is set. See
``app.services.db_restore``: a request it refuses, or a restore that fails,
exits non-zero so the deploy stops rather than serving the wrong database.
"""

from __future__ import annotations

import logging

import sentry_sdk

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.observability import configure_error_tracking
from app.services import db_restore
from app.storage.factory import get_storage

logger = logging.getLogger("scripts.restore_db")


def main() -> int:
    settings = get_settings()
    configure_logging(settings.log_level, json_output=False)
    configure_error_tracking(settings)
    if not settings.restore_db_key:
        return 0
    try:
        key = db_restore.check_request(settings.restore_db_key, settings.restore_db_confirm)
        storage = get_storage()
        if db_restore.already_restored(storage, key):
            logger.info("Restore skipped: %s was already restored; unset RESTORE_DB_*", key)
            return 0
        db_restore.restore(settings.database_url, storage, key)
    except db_restore.RestoreRefused as refused:
        logger.error("Restore refused, nothing changed: %s", refused)
        return 1
    except Exception:  # the deploy stops: a half-restored database must not serve
        logger.exception("Database restore failed")
        sentry_sdk.capture_exception()
        sentry_sdk.flush(timeout=5)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
