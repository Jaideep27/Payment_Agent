"""
Structured JSON logger with PII-safe output.
Supports extra keyword fields: logger.info("msg", key=val, ...)
"""
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any


_SENSITIVE = {"cvv", "card_number", "dob", "aadhaar_last4", "pincode", "password"}


class _JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:  # type: ignore[override]
        entry: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        # Extra fields stored by StructuredLogger
        for key, val in getattr(record, "_extra", {}).items():
            entry[key] = "***" if key in _SENSITIVE else val
        return json.dumps(entry, default=str)


class StructuredLogger:
    """
    Thin wrapper around stdlib Logger that accepts keyword arguments as extra fields.

    Usage:
        logger.info("account loaded", account_id="ACC1001", balance=1250.75)
    """

    def __init__(self, name: str):
        self._log = logging.getLogger(name)
        if not self._log.handlers:
            from config.settings import LOG_LEVEL
            handler = logging.StreamHandler(sys.stderr)
            handler.setFormatter(_JSONFormatter())
            self._log.addHandler(handler)
            self._log.setLevel(getattr(logging, LOG_LEVEL.upper(), logging.INFO))
            self._log.propagate = False

    def _emit(self, level: int, msg: str, **kwargs: Any) -> None:
        if self._log.isEnabledFor(level):
            record = self._log.makeRecord(
                self._log.name, level, "(unknown)", 0, msg, (), None
            )
            record._extra = kwargs  # type: ignore[attr-defined]
            self._log.handle(record)

    def debug(self, msg: str, **kwargs: Any) -> None:
        self._emit(logging.DEBUG, msg, **kwargs)

    def info(self, msg: str, **kwargs: Any) -> None:
        self._emit(logging.INFO, msg, **kwargs)

    def warning(self, msg: str, **kwargs: Any) -> None:
        self._emit(logging.WARNING, msg, **kwargs)

    def error(self, msg: str, **kwargs: Any) -> None:
        self._emit(logging.ERROR, msg, **kwargs)


def get_logger(name: str) -> StructuredLogger:
    return StructuredLogger(name)
