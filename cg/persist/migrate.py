from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config

from .. import config
from ..logging_setup import get_logger

log = get_logger(__name__)

_ROOT = Path(__file__).resolve().parents[2]
_INI = _ROOT / "alembic.ini"


def upgrade_to_head() -> None:
    cfg = Config(str(_INI))
    cfg.set_main_option("script_location", str(_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", config.PG_DSN)
    log.info("alembic_upgrade", target="head")
    command.upgrade(cfg, "head")
