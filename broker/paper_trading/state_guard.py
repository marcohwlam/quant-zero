"""
Pre-write guard for paper runner state files (QUA-1034).

A runner that loads equity.csv or meta.json from a stale checkout and writes it back
erases history committed since that checkout (QUA-1001). The guard compares the loaded
base against the last committed version (git HEAD) and refuses the write when the base
is behind.
"""
import csv
import io
import json
import logging
import os
import subprocess

logger = logging.getLogger(__name__)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OVERRIDE_ENV = "PAPER_STATE_GUARD_OVERRIDE"  # set to "1" for intentional resets


class StaleStateError(RuntimeError):
    """Raised when the loaded state base is older than the last committed state."""


def _committed_text(path: str):
    """Return file content at git HEAD, or None when git or the committed file is unavailable."""
    rel = os.path.relpath(os.path.abspath(path), REPO_ROOT)
    try:
        out = subprocess.run(
            ["git", "show", f"HEAD:{rel}"], cwd=REPO_ROOT,
            capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        logger.warning(f"state guard: git unavailable, skipping check for {rel}")
        return None
    return out.stdout if out.returncode == 0 else None


def _skip() -> bool:
    if os.environ.get(OVERRIDE_ENV) == "1":
        logger.warning(f"state guard bypassed via {OVERRIDE_ENV}=1")
        return True
    return False


def check_equity_base(path: str, loaded_rows: list) -> None:
    """
    Refuse the write when the loaded equity rows are behind the committed equity.csv.
    Stale means: fewer rows than HEAD, or a latest date earlier than HEAD's latest date.
    """
    if _skip():
        return
    text = _committed_text(path)
    if not text:
        return
    committed = list(csv.DictReader(io.StringIO(text)))
    if not committed:
        return
    c_last = max(r.get("date", "") for r in committed)
    l_last = max((r.get("date", "") for r in loaded_rows), default="")
    if l_last < c_last or len(loaded_rows) < len(committed):
        raise StaleStateError(
            f"Refusing to save {path}: loaded base has {len(loaded_rows)} rows, last date "
            f"{l_last or 'none'}; committed HEAD has {len(committed)} rows, last date {c_last}. "
            f"Sync the working tree (git pull/restore) or set {OVERRIDE_ENV}=1 for an intentional reset."
        )


def check_meta_base(path: str, loaded_meta: dict) -> None:
    """Refuse the write when the loaded meta.json last_update is older than the committed one."""
    if _skip():
        return
    text = _committed_text(path)
    if not text:
        return
    try:
        c_last = json.loads(text).get("last_update") or ""
    except json.JSONDecodeError:
        return
    l_last = loaded_meta.get("last_update") or ""
    if c_last and l_last < c_last:
        raise StaleStateError(
            f"Refusing to save {path}: loaded last_update {l_last or 'none'} is older than "
            f"committed {c_last}. Sync the working tree or set {OVERRIDE_ENV}=1 for an intentional reset."
        )
