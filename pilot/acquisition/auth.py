"""Credential discovery and redaction without exposing secret values.

Only variable *names* are read from environment files. Values are never returned,
formatted, logged or included in exception messages by this module.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import os
from pathlib import Path
import re
from typing import Iterable, Mapping

CDSE_ENV_NAMES = ("CDSE_USERNAME", "CDSE_PASSWORD", "CDSE_EMAIL")
CDSE_TOKEN_NAMES = ("CDSE_ACCESS_TOKEN", "CDSE_REFRESH_TOKEN")
CDSE_S3_ENV_NAMES = (
    "CDSE_S3_ACCESS_KEY",
    "CDSE_S3_SECRET_KEY",
    "CDSE_S3_SESSION_TOKEN",
    "CDSE_S3_EXPIRES_AT",
)
SENSITIVE_NAMES = frozenset(CDSE_ENV_NAMES + CDSE_TOKEN_NAMES + CDSE_S3_ENV_NAMES)
SENSITIVE_HEADERS = frozenset(
    {"authorization", "cookie", "set-cookie", "x-amz-security-token", "x-auth-token"}
)

_ENV_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")


def env_file_names(path: str | Path) -> tuple[str, ...]:
    """Return only the variable names defined in a dotenv-style file.

    Values (including quoted or multi-line-looking values) are ignored, so this is
    safe to call on the researcher's existing environment file.
    """
    candidate = Path(path)
    if not candidate.is_file():
        return ()
    names: list[str] = []
    for raw_line in candidate.read_text(encoding="utf-8", errors="replace").splitlines():
        match = _ENV_LINE.match(raw_line)
        if match:
            names.append(match.group(1))
    return tuple(names)


def presence_report(
    paths: Iterable[str | Path] = (), names: Iterable[str] = CDSE_ENV_NAMES
) -> dict[str, bool]:
    """Report whether each expected CDSE variable is present, by name only.

    A variable counts as present if it appears in a supplied environment file or
    is currently set in the process environment. Values are never inspected.
    """
    discovered: set[str] = set()
    for path in paths:
        discovered.update(env_file_names(path))
    return {name: name in discovered or bool(os.environ.get(name)) for name in names}


@dataclass(frozen=True)
class Redactor:
    """Replace known secret values and sensitive header fields in outbound text."""

    secrets: tuple[str, ...] = ()

    def __init__(self, secrets: Iterable[str] = ()) -> None:
        unique = {value for value in secrets if isinstance(value, str) and len(value) >= 4}
        # Longest first so a secret containing another secret is fully replaced.
        object.__setattr__(self, "secrets", tuple(sorted(unique, key=len, reverse=True)))

    def text(self, value: object) -> str:
        rendered = str(value)
        for secret in self.secrets:
            rendered = rendered.replace(secret, "[REDACTED]")
        return rendered

    def mapping(self, values: Mapping[str, object]) -> dict[str, str]:
        redacted: dict[str, str] = {}
        for key, value in values.items():
            if key.lower() in SENSITIVE_HEADERS:
                redacted[key] = "[REDACTED]"
            else:
                redacted[key] = self.text(value)
        return redacted

    def url(self, value: object) -> str:
        """Redact query-parameter values that commonly carry signed credentials."""
        rendered = self.text(value)
        return re.sub(
            r"(?i)([?&](?:token|sig|signature|key|secret|password)=)[^&\s]+",
            r"\1[REDACTED]",
            rendered,
        )


class RedactingFilter(logging.Filter):
    """Logging filter that removes known secrets from messages and arguments."""

    def __init__(self, redactor: Redactor, name: str = "") -> None:
        super().__init__(name)
        self.redactor = redactor

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = self.redactor.text(record.msg)
        if record.args:
            if isinstance(record.args, Mapping):
                record.args = {
                    key: self.redactor.text(value) for key, value in record.args.items()
                }
            else:
                record.args = tuple(self.redactor.text(value) for value in record.args)
        return True
