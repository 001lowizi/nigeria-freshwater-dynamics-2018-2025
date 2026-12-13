"""Offline tests for SigV4, object metadata, bounded ranges and provenance."""

from base64 import b64encode
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import unittest

from pilot.acquisition.s3 import (
    ByteRange,
    EMPTY_SHA256,
    FullObjectReadRefused,
    RangeBudgetExceeded,
    RangeContractError,
    S3CredentialError,
    S3Credentials,
    S3Location,
    S3RangeReader,
    S3RevisionError,
    S3SigningTransport,
    SigV4Signer,
    TransferBudget,
    TransientS3Error,
    head_object,
    parse_head_headers,
    plan_ranges,
    sign_parts,
    write_read_trace,
)

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
CREDENTIALS = S3Credentials("AKIDEXAMPLE", "secret-value-not-for-logs")


class FakeResponse:
    def __init__(self, chunks, status, headers=None):
        self.chunks = list(chunks)
        self.status = status
        self.headers = dict(headers or {})

    def iter_bytes(self, chunk_size=1024 * 1024):
        yield from self.chunks


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, headers):
        self.calls.append((method, url, dict(headers)))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def open(self, url, headers=None):
        self.calls.append(("GET", url, dict(headers or {})))
        return self.responses.pop(0)


class ObjectTransport:
    """Minimal range-capable fake for one synthetic object."""

    def __init__(self, payload, etag='"abc"', short_first=None):
        self.payload = payload
        self.etag = etag
        self.short_first = short_first
        self.calls = []

    def _range(self, headers):
        raw = headers.get("range") or headers.get("Range")
        if raw is None:
            return 0, len(self.payload) - 1
        match = raw.removeprefix("bytes=").split("-")
        return int(match[0]), int(match[1])

    def request(self, method, url, headers):
        self.calls.append((method, url, dict(headers)))
        if method == "HEAD":
            return FakeResponse(
                [],
                200,
                {
                    "Content-Length": str(len(self.payload)),
                    "ETag": self.etag,
                    "x-amz-checksum-sha256": b64encode(
                        sha256(self.payload).digest()
                    ).decode("ascii"),
                    "Last-Modified": "Sat, 13 Dec 2026 12:00:00 GMT",
                    "x-amz-meta-layout": "COG",
                },
            )
        start, end = self._range(headers)
        body = self.payload[start : end + 1]
        if self.short_first:
            body = body[: self.short_first]
            self.short_first = None
        return FakeResponse(
            [body],
            206,
            {"Content-Range": f"bytes {start}-{end}/{len(self.payload)}"},
        )


class SigV4Tests(unittest.TestCase):
    def test_matches_the_aws_published_get_vanilla_vector(self):
        headers = sign_parts(
            method="GET",
            canonical_uri="/",
            host="example.amazonaws.com",
            credentials=S3Credentials(
                "AKIDEXAMPLE", "wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY"
            ),
            region="us-east-1",
            service="service",
            now=datetime(2015, 8, 30, 12, 36, tzinfo=timezone.utc),
            payload_hash=EMPTY_SHA256,
            include_content_sha256=False,
        )
        self.assertTrue(
            headers["authorization"].endswith(
                "Signature=5fa00fa31553b73ebf1942676e86291e8372ff2a2260956d9b8aae1d763fbf31"
            )
        )
        self.assertIn("SignedHeaders=host;x-amz-date", headers["authorization"])

    def test_s3_get_signs_range_and_session_token(self):
        credentials = S3Credentials(
            "AKIDEXAMPLE",
            "secret-value-not-for-logs",
            session_token="temporary-token",
            expires_at=NOW + timedelta(hours=1),
        )
        location = S3Location("eodata", "Sentinel-1/SAR/GRD/x.SAFE/a.tiff")
        headers = SigV4Signer().sign(
            "GET",
            location,
            credentials,
            headers={"Range": "bytes=0-99"},
            now=NOW,
        )
        self.assertEqual(headers["range"], "bytes=0-99")
        self.assertEqual(headers["host"], "eodata.dataspace.copernicus.eu")
        self.assertEqual(headers["x-amz-security-token"], "temporary-token")
        self.assertEqual(headers["x-amz-content-sha256"], "UNSIGNED-PAYLOAD")
        self.assertIn("range", headers["authorization"])
        self.assertIn("x-amz-security-token", headers["authorization"])
        self.assertNotIn("secret-value-not-for-logs", repr(credentials))

    def test_expired_credentials_are_refused(self):
        credentials = S3Credentials(
            "AKIDEXAMPLE",
            "secret",
            expires_at=NOW - timedelta(seconds=1),
        )
        location = S3Location("eodata", "key")
        with self.assertRaises(S3CredentialError):
            SigV4Signer().sign("GET", location, credentials, now=NOW)

    def test_credentials_repr_hides_both_keys(self):
        rendered = repr(CREDENTIALS)
        self.assertNotIn("AKIDEXAMPLE", rendered)
        self.assertNotIn("secret-value-not-for-logs", rendered)


class LocationTests(unittest.TestCase):
    def test_cdse_path_style_location(self):
        location = S3Location.from_uri(
            "s3://eodata/Sentinel-1/SAR/GRD/2025/01/01/X.SAFE/measurement/a.tiff"
        )
        self.assertEqual(location.region, "default")
        self.assertEqual(
            location.url,
            "https://eodata.dataspace.copernicus.eu/eodata/Sentinel-1/SAR/GRD/"
            "2025/01/01/X.SAFE/measurement/a.tiff",
        )

    def test_unsafe_or_non_https_locations_are_refused(self):
        with self.assertRaises(ValueError):
            S3Location("eodata", "a/../b")
        with self.assertRaises(ValueError):
            S3Location("eodata", "key", endpoint="http://eodata.example.org")
        with self.assertRaises(ValueError):
            S3Location.from_uri("https://eodata/key")
        with self.assertRaises(ValueError):
            S3Location("UPPER", "key")

    def test_signing_transport_maps_s3_uri_and_passes_https_through(self):
        inner = FakeTransport([FakeResponse([], 200), FakeResponse([], 200)])
        transport = S3SigningTransport(inner, CREDENTIALS, clock=lambda: NOW)
        transport.open("s3://eodata/Sentinel-1/key.tiff", {"Range": "bytes=0-3"})
        method, url, headers = inner.calls[0]
        self.assertEqual(method, "GET")
        self.assertEqual(
            url, "https://eodata.dataspace.copernicus.eu/eodata/Sentinel-1/key.tiff"
        )
        self.assertEqual(headers["range"], "bytes=0-3")
        self.assertIn("authorization", headers)

        transport.open("https://example.org/asset", {"Range": "bytes=0-3"})
        self.assertEqual(inner.calls[1][1], "https://example.org/asset")


class MetadataTests(unittest.TestCase):
    def test_head_metadata_parses_and_matches_a_pinned_revision(self):
        payload = b"x" * 100
        headers = {
            "Content-Length": "100",
            "ETag": '"deadbeef"',
            "x-amz-checksum-sha256": b64encode(sha256(payload).digest()).decode(),
            "Last-Modified": "Sat, 13 Dec 2026 12:00:00 GMT",
            "Content-Type": "image/tiff",
            "x-amz-version-id": "v1",
            "x-amz-storage-class": "STANDARD",
            "x-amz-meta-layout": "COG",
        }
        location = S3Location("eodata", "key")
        metadata = parse_head_headers(headers, location)
        self.assertEqual(metadata.size_bytes, 100)
        self.assertEqual(metadata.etag, "deadbeef")
        self.assertEqual(metadata.checksum_sha256, sha256(payload).hexdigest())
        self.assertEqual(metadata.metadata["layout"], "COG")
        metadata.assert_matches(
            expected_size=100,
            expected_etag='"deadbeef"',
            expected_sha256=sha256(payload).hexdigest(),
        )
        with self.assertRaises(S3RevisionError):
            metadata.assert_matches(expected_size=99)
        with self.assertRaises(S3RevisionError):
            metadata.assert_matches(expected_etag="other")
        with self.assertRaises(S3RevisionError):
            metadata.assert_matches(expected_sha256="0" * 64)

    def test_missing_content_length_or_bad_checksum_is_refused(self):
        location = S3Location("eodata", "key")
        with self.assertRaises(Exception):
            parse_head_headers({"ETag": "x"}, location)
        with self.assertRaises(Exception):
            parse_head_headers(
                {"Content-Length": "1", "x-amz-checksum-sha256": "not-base64"},
                location,
            )

    def test_head_object_uses_signed_head_request(self):
        transport = ObjectTransport(b"payload")
        metadata = head_object(
            transport,
            S3Location("eodata", "key"),
            CREDENTIALS,
            now=NOW,
        )
        self.assertEqual(metadata.size_bytes, len(b"payload"))
        self.assertEqual(transport.calls[0][0], "HEAD")
        self.assertIn("authorization", transport.calls[0][2])


class RangePlanTests(unittest.TestCase):
    def test_coalesces_and_chunks_windows(self):
        plan = plan_ranges(
            1000,
            [ByteRange(0, 100), ByteRange(100, 100), ByteRange(500, 100)],
            cap_bytes=500,
            max_chunk_bytes=50,
        )
        self.assertEqual(plan.total_bytes, 300)
        self.assertEqual(len(plan.ranges), 6)
        self.assertEqual(plan.coverage_fraction, 0.3)
        self.assertFalse(plan.is_full_object)

    def test_cap_and_full_object_are_refused(self):
        with self.assertRaises(RangeBudgetExceeded):
            plan_ranges(1000, [ByteRange(0, 300)], cap_bytes=200)
        with self.assertRaises(FullObjectReadRefused):
            plan_ranges(1000, [ByteRange(0, 1000)], cap_bytes=2000)
        with self.assertRaises(RangeContractError):
            plan_ranges(1000, [ByteRange(990, 20)], cap_bytes=2000)


class RangeReaderTests(unittest.TestCase):
    def test_reads_selected_windows_into_a_seekable_sink(self):
        payload = bytes(range(256))
        transport = ObjectTransport(payload)
        plan = plan_ranges(
            len(payload),
            [ByteRange(10, 20), ByteRange(100, 10)],
            cap_bytes=100,
        )
        sink = io.BytesIO(b"\x00" * len(payload))
        trace = S3RangeReader(
            transport, CREDENTIALS, clock=lambda: NOW
        ).fetch(
            S3Location("eodata", "key"),
            plan,
            sink=sink,
            expected_etag='"abc"',
        )
        self.assertEqual(sink.getvalue()[10:30], payload[10:30])
        self.assertEqual(sink.getvalue()[100:110], payload[100:110])
        self.assertEqual(trace.bytes_read, 30)
        self.assertEqual(trace.ranges[0].sha256, sha256(payload[10:30]).hexdigest())
        self.assertIn("if-match", transport.calls[0][2])

    def test_collects_small_plans_in_memory(self):
        payload = b"0123456789"
        trace = S3RangeReader(
            ObjectTransport(payload), CREDENTIALS, clock=lambda: NOW
        ).fetch(
            S3Location("eodata", "key"),
            plan_ranges(10, [ByteRange(2, 3)], cap_bytes=10),
        )
        self.assertEqual(trace.data, b"234")

    def test_full_body_200_is_refused(self):
        transport = FakeTransport(
            [FakeResponse([b"whole-object"], 200, {"Content-Length": "12"})]
        )
        plan = plan_ranges(12, [ByteRange(0, 1)], cap_bytes=10)
        with self.assertRaises(FullObjectReadRefused):
            S3RangeReader(transport, CREDENTIALS, clock=lambda: NOW).fetch(
                S3Location("eodata", "key"), plan
            )

    def test_short_body_is_resumed_with_a_bounded_retry(self):
        payload = bytes(range(100))
        transport = ObjectTransport(payload, short_first=3)
        plan = plan_ranges(100, [ByteRange(10, 10)], cap_bytes=10)
        trace = S3RangeReader(
            transport, CREDENTIALS, clock=lambda: NOW
        ).fetch(S3Location("eodata", "key"), plan)
        self.assertEqual(trace.ranges[0].attempts, 2)
        self.assertEqual(transport.calls[1][2]["range"], "bytes=13-19")

    def test_wrong_content_range_and_revision_are_refused(self):
        wrong = FakeTransport(
            [FakeResponse([b"x"], 206, {"Content-Range": "bytes 0-0/100"})]
        )
        plan = plan_ranges(100, [ByteRange(10, 1)], cap_bytes=10)
        with self.assertRaises(RangeContractError):
            S3RangeReader(wrong, CREDENTIALS, clock=lambda: NOW).fetch(
                S3Location("eodata", "key"), plan
            )

        changed = FakeTransport([FakeResponse([b"x"], 412)])
        with self.assertRaises(S3RevisionError):
            S3RangeReader(changed, CREDENTIALS, clock=lambda: NOW).fetch(
                S3Location("eodata", "key"), plan, expected_etag='"abc"'
            )

    def test_transient_status_is_retried_within_the_budget(self):
        payload = b"abcdefghij"
        transport = FakeTransport(
            [
                FakeResponse([], 503),
                FakeResponse([b"abc"], 206, {"Content-Range": "bytes 0-2/10"}),
            ]
        )
        trace = S3RangeReader(
            transport, CREDENTIALS, clock=lambda: NOW
        ).fetch(
            S3Location("eodata", "key"),
            plan_ranges(10, [ByteRange(0, 3)], cap_bytes=10),
        )
        self.assertEqual(trace.bytes_read, 3)
        self.assertEqual(trace.ranges[0].attempts, 2)
        self.assertEqual(trace.data, b"abc")

    def test_repeated_transient_status_exhausts_the_budget(self):
        transport = FakeTransport([FakeResponse([], 503), FakeResponse([], 503)])
        with self.assertRaises(TransientS3Error):
            S3RangeReader(transport, CREDENTIALS, clock=lambda: NOW).fetch(
                S3Location("eodata", "key"),
                plan_ranges(10, [ByteRange(0, 3)], cap_bytes=10),
            )

    def test_transfer_budget_counts_retried_bytes(self):
        payload = bytes(range(100))
        budget = TransferBudget(5)
        transport = ObjectTransport(payload, short_first=3)
        plan = plan_ranges(100, [ByteRange(10, 10)], cap_bytes=10)
        with self.assertRaises(RangeBudgetExceeded):
            S3RangeReader(transport, CREDENTIALS, clock=lambda: NOW).fetch(
                S3Location("eodata", "key"), plan, budget=budget
            )

    def test_provenance_trace_has_no_credentials(self):
        payload = b"0123456789"
        location = S3Location("eodata", "key")
        reader = S3RangeReader(
            ObjectTransport(payload), CREDENTIALS, clock=lambda: NOW
        )
        metadata = reader.head(location)
        trace = reader.fetch(
            location,
            plan_ranges(10, [ByteRange(0, 3)], cap_bytes=10),
            metadata=metadata,
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = write_read_trace(trace, Path(tmp) / "trace.json")
            rendered = path.read_text(encoding="utf-8")
        payload_json = json.loads(rendered)
        self.assertEqual(payload_json["bucket"], "eodata")
        self.assertEqual(payload_json["bytes_read"], 3)
        self.assertEqual(payload_json["etag"], "abc")
        self.assertEqual(
            payload_json["checksum_sha256"], sha256(payload).hexdigest()
        )
        self.assertNotIn("secret-value-not-for-logs", rendered)
        self.assertNotIn("authorization", rendered)

    def test_fetch_refuses_metadata_for_a_different_object_or_revision(self):
        payload = b"0123456789"
        location = S3Location("eodata", "key")
        reader = S3RangeReader(
            ObjectTransport(payload), CREDENTIALS, clock=lambda: NOW
        )
        metadata = reader.head(location)
        with self.assertRaises(S3RevisionError):
            reader.fetch(
                location,
                plan_ranges(9, [ByteRange(0, 2)], cap_bytes=10),
                metadata=metadata,
            )
        with self.assertRaises(S3RevisionError):
            reader.fetch(
                S3Location("eodata", "other"),
                plan_ranges(10, [ByteRange(0, 2)], cap_bytes=10),
                metadata=metadata,
            )


if __name__ == "__main__":
    unittest.main()
