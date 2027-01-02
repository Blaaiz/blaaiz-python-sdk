"""Synthetic loopback API tests for opt-in customer upload intents."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any, Dict
import unittest
from blaaiz.client import BlaaizAPIClient
from blaaiz.services.customer import CustomerService
from blaaiz.error import BlaaizError
from blaaiz.upload_intent import MAX_INTENT_BYTES

CUSTOMER = "a4f6db24-0e91-4b14-a1ee-988eda5e3082"
OWNER = "3076a1e2-04be-417a-96eb-c0d382473545"
INTENT = "99f9777a-a221-49d2-bca7-e382f26bbbd8"
RAW_PATH = f"/api/external/customer/{CUSTOMER}/upload-intents/{INTENT}"
PDF = b"%PDF-1.4\n%synthetic"
RECEIPT = {"file_id": INTENT, "upload_intent_id": INTENT, "method": "PUT", "url": RAW_PATH}


class UploadIntentTest(unittest.TestCase):
    def setUp(self) -> None:
        self.requests: list = []
        self.raw_status = 204
        self.reply: Dict[str, Any] = dict(RECEIPT)
        context = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                return None

            def do_POST(self) -> None:
                self._handle()

            def do_PUT(self) -> None:
                self._handle()

            def _handle(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                context.requests.append(
                    {
                        "path": self.path,
                        "method": self.command,
                        "body": body,
                        "headers": self.headers,
                    }
                )
                if self.path == RAW_PATH:
                    self.send_response(context.raw_status)
                    if context.raw_status == 302:
                        self.send_header("Location", "/redirected")
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                if self.path == "/oauth/token":
                    payload = {"access_token": "synthetic-only", "expires_in": 900}
                elif self.path.endswith("/files"):
                    payload = {"message": "registered"}
                else:
                    payload = context.reply
                self.wfile.write(json.dumps(payload).encode())

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.client = BlaaizAPIClient(
            base_url=f"http://127.0.0.1:{self.server.server_port}",
            client_id="synthetic",
            client_secret="synthetic-only",
            oauth_scope="file:upload customer:write",
        )
        self.customers = CustomerService(self.client)

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_individual_intent_exact_authenticated_bytes_then_register(self) -> None:
        result = self.customers.upload_file_complete(
            CUSTOMER, {"file": PDF, "file_category": "identity_back", "use_upload_intent": True}
        )
        self.assertEqual(
            [r["path"] for r in self.requests],
            [
                "/oauth/token",
                "/api/external/file/get-presigned-url",
                RAW_PATH,
                f"/api/external/customer/{CUSTOMER}/files",
            ],
        )
        self.assertEqual(
            json.loads(self.requests[1]["body"]),
            {
                "customer_id": CUSTOMER,
                "file_category": "identity_back",
                "size_bytes": len(PDF),
                "content_type": "application/pdf",
            },
        )
        upload = self.requests[2]
        self.assertEqual(upload["body"], PDF)
        self.assertEqual(upload["headers"]["Authorization"], "Bearer synthetic-only")
        self.assertEqual(upload["headers"]["Content-Type"], "application/octet-stream")
        self.assertEqual(json.loads(self.requests[3]["body"]), {"id_file_back": INTENT})
        self.assertEqual(result["file_id"], INTENT)

    def test_owner_document_preflight_and_binary(self) -> None:
        metadata = {"size_bytes": len(PDF), "content_type": "application/pdf"}
        owner = self.customers.get_owner_file_presigned_url(
            CUSTOMER, OWNER, {"file_category": "id_document_front", **metadata}
        )
        self.assertEqual(self.customers.upload_document_intent(CUSTOMER, owner, PDF)["status"], 204)
        doc = self.customers.get_document_presigned_url(
            CUSTOMER, {"type": "BANK_STATEMENT", **metadata}
        )
        self.customers.upload_document_intent(CUSTOMER, doc, PDF)
        self.assertEqual(
            json.loads(self.requests[1]["body"]), {"file_category": "id_document_front", **metadata}
        )
        self.assertEqual(
            json.loads(self.requests[3]["body"]), {"type": "BANK_STATEMENT", **metadata}
        )
        self.assertEqual(self.requests[2]["body"], PDF)
        self.assertEqual(self.requests[4]["body"], PDF)

    def test_failures_never_register_or_follow_redirect(self) -> None:
        for status in (404, 409, 413, 302):
            with self.subTest(status=status):
                self.requests.clear()
                self.raw_status = status
                with self.assertRaisesRegex(BlaaizError, "Upload intent failed"):
                    self.customers.upload_file_complete(
                        CUSTOMER,
                        {"file": PDF, "file_category": "identity", "use_upload_intent": True},
                    )
                self.assertEqual(
                    [r["path"] for r in self.requests if r["path"] != "/oauth/token"],
                    ["/api/external/file/get-presigned-url", RAW_PATH],
                )

    def test_rejects_bad_receipt_before_any_request(self) -> None:
        for bad in (
            {**RECEIPT, "url": "https://evil.invalid" + RAW_PATH},
            {**RECEIPT, "url": "//evil.invalid" + RAW_PATH},
            {**RECEIPT, "file_id": OWNER},
            {**RECEIPT, "method": "POST"},
            {"file_id": INTENT, "url": "https://storage.invalid/file"},
        ):
            with self.subTest(receipt=bad):
                with self.assertRaisesRegex(BlaaizError, "Invalid upload intent"):
                    self.customers.upload_document_intent(CUSTOMER, bad, PDF)
        self.assertEqual(self.requests, [])
        self.reply = {"file_id": INTENT, "url": "https://storage.invalid/file"}
        with self.assertRaisesRegex(BlaaizError, "Invalid upload intent"):
            self.customers.upload_file_complete(
                CUSTOMER, {"file": PDF, "file_category": "identity", "use_upload_intent": True}
            )
        self.assertEqual(
            [r["path"] for r in self.requests],
            ["/oauth/token", "/api/external/file/get-presigned-url"],
        )

    def test_invalid_length_or_mime_rejected_before_issue(self) -> None:
        with self.assertRaisesRegex(BlaaizError, "26214400"):
            self.customers.upload_file_complete(
                CUSTOMER,
                {
                    "file": b"x" * (MAX_INTENT_BYTES + 1),
                    "file_category": "identity",
                    "use_upload_intent": True,
                    "content_type": "application/pdf",
                },
            )
        with self.assertRaisesRegex(BlaaizError, "PDF, JPEG or PNG"):
            self.customers.upload_file_complete(
                CUSTOMER,
                {
                    "file": PDF,
                    "file_category": "identity",
                    "use_upload_intent": True,
                    "content_type": "image/gif",
                },
            )
        self.assertEqual(self.requests, [])
