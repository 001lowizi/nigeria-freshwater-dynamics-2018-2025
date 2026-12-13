"""Streaming download tests with fake transports. No network or provider access."""

from hashlib import sha256
import io
import logging
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pilot.acquisition.auth import Redactor
from pilot.acquisition.download import (
    DownloadRequest,
    StreamingDownloader,
    s3_https_url,
)
from pilot.acquisition.resources import (
    AggregateLedger,
    AggregateLimitExceeded,
    CellStorageGuard,
    InsufficientDiskSpace,
    IntegrityError,
    RetryLimitExceeded,
    RetryPolicy,
    StorageLimitExceeded,
)

PAYLOAD = b"0123456789abcdef"
DIGEST = sha256(PAYLOAD).hexdigest()


class FakeResponse:
    def __init__(self, chunks, status=200, headers=None):
        self.chunks = list(chunks)
        self.status = status
        self.headers = dict(headers or {})

    def iter_bytes(self, chunk_size=1024 * 1024):
        yield from self.chunks


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def open(self, url, headers=None):
        self.calls.append((url, dict(headers or {})))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def request(destination, **overrides):
    values = {
        "product_id": "S2A_TEST_PRODUCT",
        "url": "https://example.org/product.zip",
        "destination": destination,
        "expected_size": len(PAYLOAD),
        "integrity": f"sha256:{DIGEST}",
    }
    values.update(overrides)
    return DownloadRequest(**values)


class DownloadTests(unittest.TestCase):
    def make_environment(self, tmp):
        cell = Path(tmp) / "cell"
        cell.mkdir()
        return cell, CellStorageGuard(cell, limit_bytes=1000), AggregateLedger(
            Path(tmp) / "aggregate.json", limit_bytes=1000
        )

    def test_streams_to_disk_and_verifies_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, ledger = self.make_environment(tmp)
            destination = cell / "product.zip"
            transport = FakeTransport(
                [FakeResponse([PAYLOAD[:4], PAYLOAD[4:]])]
            )
            result = StreamingDownloader(transport).download(
                request(destination), cell_guard=guard, aggregate=ledger
            )
            self.assertEqual(result.bytes_written, len(PAYLOAD))
            self.assertEqual(result.sha256, DIGEST)
            self.assertEqual(result.attempts, 1)
            self.assertFalse(result.resumed)
            self.assertEqual(destination.read_bytes(), PAYLOAD)
            self.assertFalse(Path(str(destination) + ".part").exists())
            self.assertEqual(ledger.used_bytes, len(PAYLOAD))

    def test_resumes_an_existing_partial_with_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, ledger = self.make_environment(tmp)
            destination = cell / "product.zip"
            partial = Path(str(destination) + ".part")
            partial.write_bytes(PAYLOAD[:8])
            # A real partial exists only because an earlier attempt already
            # streamed and accounted those bytes; mirror that here.
            ledger.account(8)
            guard = CellStorageGuard(cell, limit_bytes=1000)
            transport = FakeTransport(
                [
                    FakeResponse(
                        [PAYLOAD[8:]],
                        status=206,
                        headers={"Content-Range": "bytes 8-15/16"},
                    )
                ]
            )
            result = StreamingDownloader(transport).download(
                request(destination), cell_guard=guard, aggregate=ledger
            )
            self.assertTrue(result.resumed)
            self.assertEqual(transport.calls[0][1], {"Range": "bytes=8-"})
            self.assertEqual(destination.read_bytes(), PAYLOAD)
            self.assertEqual(ledger.used_bytes, len(PAYLOAD))

    def test_retries_a_short_stream_and_continues_from_the_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, ledger = self.make_environment(tmp)
            destination = cell / "product.zip"
            transport = FakeTransport(
                [
                    FakeResponse([PAYLOAD[:8]], status=200),
                    FakeResponse(
                        [PAYLOAD[8:]],
                        status=206,
                        headers={"Content-Range": "bytes 8-15/16"},
                    ),
                ]
            )
            with self.assertLogs("pilot.acquisition.download", level="WARNING") as logs:
                result = StreamingDownloader(
                    transport, retry=RetryPolicy(max_attempts=2)
                ).download(request(destination), cell_guard=guard, aggregate=ledger)
            self.assertIn("resuming after attempt 1", logs.output[0])
            self.assertEqual(result.attempts, 2)
            self.assertTrue(result.resumed)
            self.assertEqual(transport.calls[1][1], {"Range": "bytes=8-"})
            self.assertEqual(destination.read_bytes(), PAYLOAD)

    def test_checksum_mismatch_removes_the_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, ledger = self.make_environment(tmp)
            destination = cell / "product.zip"
            transport = FakeTransport([FakeResponse([PAYLOAD])])
            with self.assertRaises(IntegrityError):
                StreamingDownloader(transport).download(
                    request(destination, integrity="sha256:" + "0" * 64),
                    cell_guard=guard,
                    aggregate=ledger,
                )
            self.assertFalse(destination.exists())
            self.assertFalse(Path(str(destination) + ".part").exists())

    def test_interrupted_download_keeps_partial_and_respects_retry_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, ledger = self.make_environment(tmp)
            destination = cell / "product.zip"
            transport = FakeTransport([FakeResponse([PAYLOAD[:8]])])
            with self.assertRaises(RetryLimitExceeded):
                StreamingDownloader(
                    transport, retry=RetryPolicy(max_attempts=1)
                ).download(request(destination), cell_guard=guard, aggregate=ledger)
            self.assertTrue(Path(str(destination) + ".part").exists())
            self.assertEqual(Path(str(destination) + ".part").stat().st_size, 8)
            self.assertEqual(ledger.used_bytes, 8)

    def test_per_cell_limit_aborts_before_writing_past_the_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, _, ledger = self.make_environment(tmp)
            destination = cell / "product.zip"
            guard = CellStorageGuard(cell, limit_bytes=10)
            transport = FakeTransport([FakeResponse([PAYLOAD[:8], PAYLOAD[8:]])])
            with self.assertRaises(StorageLimitExceeded):
                StreamingDownloader(transport).download(
                    request(destination), cell_guard=guard, aggregate=ledger
                )
            self.assertEqual(Path(str(destination) + ".part").stat().st_size, 8)

    def test_aggregate_limit_blocks_before_contacting_the_provider(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, _ = self.make_environment(tmp)
            destination = cell / "product.zip"
            ledger = AggregateLedger(Path(tmp) / "aggregate.json", limit_bytes=10)
            transport = FakeTransport([])
            with self.assertRaises(AggregateLimitExceeded):
                StreamingDownloader(transport).download(
                    request(destination), cell_guard=guard, aggregate=ledger
                )
            self.assertEqual(transport.calls, [])

    def test_insufficient_disk_space_blocks_before_transport(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, ledger = self.make_environment(tmp)
            destination = cell / "product.zip"
            transport = FakeTransport([])
            with patch(
                "pilot.acquisition.download.check_disk_space",
                side_effect=InsufficientDiskSpace("full"),
            ):
                with self.assertRaises(InsufficientDiskSpace):
                    StreamingDownloader(transport).download(
                        request(destination), cell_guard=guard, aggregate=ledger
                    )
            self.assertEqual(transport.calls, [])

    def test_existing_complete_partial_is_verified_and_renamed(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, ledger = self.make_environment(tmp)
            destination = cell / "product.zip"
            Path(str(destination) + ".part").write_bytes(PAYLOAD)
            guard = CellStorageGuard(cell, limit_bytes=1000)
            transport = FakeTransport([])
            result = StreamingDownloader(transport).download(
                request(destination), cell_guard=guard, aggregate=ledger
            )
            self.assertTrue(result.resumed)
            self.assertEqual(destination.read_bytes(), PAYLOAD)
            self.assertEqual(transport.calls, [])

    def test_s3_endpoint_kind_uses_the_supplied_https_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, ledger = self.make_environment(tmp)
            url = s3_https_url("eodata", "S2/MSIL2A/product.zip")
            self.assertTrue(url.startswith("https://eodata.s3.eu-central-1.amazonaws.com/"))
            result = StreamingDownloader(
                FakeTransport([FakeResponse([PAYLOAD])])
            ).download(
                request(cell / "product.zip", url=url, endpoint_kind="s3"),
                cell_guard=guard,
                aggregate=ledger,
            )
            self.assertEqual(result.bytes_written, len(PAYLOAD))
            # An s3:// object is accepted only for an s3 request; the transport
            # must sign it. The OData path still refuses a non-HTTPS URL.
            request(cell / "signed.zip", url="s3://eodata/key", endpoint_kind="s3")
            with self.assertRaises(ValueError):
                request(cell / "x.zip", url="s3://eodata/key")

    def test_signing_transport_downloads_an_s3_uri_with_range_signature(self):
        from datetime import datetime, timezone

        from pilot.acquisition.s3 import S3Credentials, S3SigningTransport

        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, ledger = self.make_environment(tmp)
            inner = FakeTransport([FakeResponse([PAYLOAD])])
            transport = S3SigningTransport(
                inner,
                S3Credentials("AKIDEXAMPLE", "secret"),
                clock=lambda: datetime(2026, 12, 13, tzinfo=timezone.utc),
            )
            result = StreamingDownloader(transport).download(
                request(
                    cell / "product.bin",
                    url="s3://eodata/Sentinel-1/SAR/GRD/x.SAFE/measurement/a.tiff",
                    endpoint_kind="s3",
                ),
                cell_guard=guard,
                aggregate=ledger,
            )
            self.assertEqual(result.bytes_written, len(PAYLOAD))
            url, headers = inner.calls[0]
            self.assertTrue(
                url.startswith("https://eodata.dataspace.copernicus.eu/eodata/")
            )
            self.assertIn("authorization", headers)

    def test_debug_log_redacts_query_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell, guard, ledger = self.make_environment(tmp)
            destination = cell / "product.zip"
            stream = io.StringIO()
            handler = logging.StreamHandler(stream)
            logger = logging.getLogger("pilot.acquisition.download")
            logger.addHandler(handler)
            logger.setLevel(logging.DEBUG)
            logger.propagate = False
            try:
                downloader = StreamingDownloader(
                    FakeTransport([FakeResponse([PAYLOAD])]),
                    redactor=Redactor(["top-secret-token"]),
                )
                downloader.download(
                    request(
                        destination,
                        url="https://example.org/product.zip?token=top-secret-token",
                    ),
                    cell_guard=guard,
                    aggregate=ledger,
                )
            finally:
                logger.removeHandler(handler)
            self.assertNotIn("top-secret-token", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
