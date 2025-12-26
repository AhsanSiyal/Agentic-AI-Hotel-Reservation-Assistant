from __future__ import annotations

import os
from typing import Optional

from app.settings import settings

# Fallback in-memory checkpointer (always available)
from langgraph.checkpoint.memory import MemorySaver

checkpointer = MemorySaver()


def _try_postgres_checkpointer():
    """
    Try to create a Postgres checkpointer for langgraph-checkpoint-postgres versions.
    If anything fails, we fall back to MemorySaver.
    """
    dsn = getattr(settings, "CHECKPOINT_DSN", None) or os.getenv("CHECKPOINT_DSN")
    if not dsn:
        return None

    # langgraph-checkpoint-postgres has had a few import paths across versions.
    # Try the common ones.
    PostgresSaver = None
    last_err: Optional[Exception] = None

    for import_path in (
        "langgraph.checkpoint.postgres",          # common
        "langgraph_checkpoint_postgres",          # older/alt
        "langgraph.checkpoint.postgres.aio",      # some variants
    ):
        try:
            mod = __import__(import_path, fromlist=["PostgresSaver", "AsyncPostgresSaver", "PostgresCheckpoint"])
            if hasattr(mod, "PostgresSaver"):
                PostgresSaver = getattr(mod, "PostgresSaver")
                break
            if hasattr(mod, "AsyncPostgresSaver"):
                PostgresSaver = getattr(mod, "AsyncPostgresSaver")
                break
        except Exception as e:
            last_err = e

    if PostgresSaver is None:
        return None

    try:
        # Many versions accept either `dsn=` or `conn_string=`
        try:
            return PostgresSaver(dsn=dsn)
        except TypeError:
            return PostgresSaver(conn_string=dsn)
    except Exception:
        return None


def ensure_checkpointer_setup() -> None:
    """
    If using Postgres checkpointer, ensure its schema exists when supported.
    Otherwise no-op.
    """
    global checkpointer

    pg = _try_postgres_checkpointer()
    if pg is None:
        # keep MemorySaver
        checkpointer = MemorySaver()
        return

    checkpointer = pg

    # Some versions expose a setup method; others create tables lazily.
    for meth in ("setup", "create_tables", "init", "ensure_schema"):
        if hasattr(checkpointer, meth):
            try:
                getattr(checkpointer, meth)()
            except TypeError:
                # some are async-only; we skip here (graph will still run)
                pass
            except Exception:
                pass
            break
