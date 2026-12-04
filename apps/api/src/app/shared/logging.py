import logging
import sys
from collections.abc import Callable

from app.shared.config import get_settings


class _RedactingLogFilter(logging.Filter):
    def __init__(self, redactor: Callable[[str], str]) -> None:
        super().__init__()
        self._redactor = redactor

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redactor(record.getMessage())
            record.args = None
        return True


def configure_logging(*, pii_redactor: Callable[[str], str] | None = None) -> None:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        stream=sys.stdout,
    )
    if pii_redactor is not None:
        root_logger = logging.getLogger()
        for handler in root_logger.handlers:
            if not any(isinstance(f, _RedactingLogFilter) for f in handler.filters):
                handler.addFilter(_RedactingLogFilter(pii_redactor))
    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
