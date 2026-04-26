from __future__ import annotations

import json
import sys
from datetime import datetime, timezone


def _as_log_line(level: str, message: str, context: dict | None = None) -> str:
    payload = {
        "level": level,
        "message": message,
        "timestamp": datetime.now(tz=timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    if context:
        payload.update(context)
    return json.dumps(payload)


class Logger:
    def info(self, message: str, context: dict | None = None) -> None:
        print(_as_log_line("info", message, context))

    def warn(self, message: str, context: dict | None = None) -> None:
        print(_as_log_line("warn", message, context), file=sys.stderr)

    def error(self, message: str, context: dict | None = None) -> None:
        print(_as_log_line("error", message, context), file=sys.stderr)


logger = Logger()
