"""Credential discovery and redaction tests. No account, token or network access."""

import io
import logging
from pathlib import Path
import tempfile
import unittest

from pilot.acquisition.auth import (
    RedactingFilter,
    Redactor,
    env_file_names,
    presence_report,
)


class CredentialDiscoveryTests(unittest.TestCase):
    def test_env_file_names_return_names_not_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text(
                "# comment\n"
                "CDSE_USERNAME=alice@example.org\n"
                "CDSE_PASSWORD='super secret value'\n"
                "export CDSE_EMAIL=alice@example.org\n",
                encoding="utf-8",
            )
            self.assertEqual(
                set(env_file_names(path)),
                {"CDSE_USERNAME", "CDSE_PASSWORD", "CDSE_EMAIL"},
            )

    def test_presence_report_never_contains_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text(
                "CDSE_USERNAME=alice@example.org\n"
                "CDSE_PASSWORD=super-secret-value\n"
                "CDSE_EMAIL=alice@example.org\n",
                encoding="utf-8",
            )
            report = presence_report([path])
            self.assertEqual(
                report,
                {"CDSE_USERNAME": True, "CDSE_PASSWORD": True, "CDSE_EMAIL": True},
            )
            rendered = repr(report)
            self.assertNotIn("alice@example.org", rendered)
            self.assertNotIn("super-secret-value", rendered)

    def test_missing_file_and_unknown_names_are_reported_false(self):
        report = presence_report(
            [Path("does-not-exist.env")], names=("ACQUISITION_TEST_ABSENT",)
        )
        self.assertEqual(report, {"ACQUISITION_TEST_ABSENT": False})


class RedactionTests(unittest.TestCase):
    def setUp(self):
        self.redactor = Redactor(["super-secret-value", "token-abcdef"])

    def test_text_replaces_known_secret_values(self):
        text = self.redactor.text("password=super-secret-value token=token-abcdef")
        self.assertNotIn("super-secret-value", text)
        self.assertNotIn("token-abcdef", text)
        self.assertEqual(text.count("[REDACTED]"), 2)

    def test_mapping_always_hides_sensitive_headers(self):
        mapped = self.redactor.mapping(
            {
                "Authorization": "Bearer token-abcdef",
                "Cookie": "session=super-secret-value",
                "Accept": "application/json",
            }
        )
        self.assertEqual(mapped["Authorization"], "[REDACTED]")
        self.assertEqual(mapped["Cookie"], "[REDACTED]")
        self.assertEqual(mapped["Accept"], "application/json")

    def test_url_redacts_common_query_credentials(self):
        url = self.redactor.url(
            "https://example.org/a?token=token-abcdef&sig=super-secret-value&x=1"
        )
        self.assertNotIn("token-abcdef", url)
        self.assertNotIn("super-secret-value", url)
        self.assertIn("x=1", url)

    def test_logging_filter_removes_secrets(self):
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.addFilter(RedactingFilter(self.redactor))
        logger = logging.getLogger("pilot.acquisition.test.redaction")
        logger.handlers = [handler]
        logger.propagate = False
        logger.setLevel(logging.INFO)
        logger.info("token=%s", "token-abcdef")
        self.assertNotIn("token-abcdef", stream.getvalue())
        self.assertIn("[REDACTED]", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
