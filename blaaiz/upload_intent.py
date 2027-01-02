"""One-time merchant-customer upload intent validation."""

import re
from typing import Dict, Any, Optional
from .error import BlaaizError

MAX_INTENT_BYTES = 25 * 1024 * 1024
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
_ALLOWED_TYPES = {"application/pdf", "image/jpeg", "image/png"}


def upload_receipt(response: Any) -> Dict[str, Any]:
    """Retain the supported direct and wrapped API response forms."""
    value = response
    for _ in range(3):
        if not isinstance(value, dict):
            break
        if isinstance(value.get("file_id"), str) and isinstance(value.get("url"), str):
            return value
        value = value.get("data")
    raise BlaaizError(
        "Invalid presigned URL response structure. Expected 'url' and 'file_id' keys."
    )


def intent_path(customer_id: str, response: Dict[str, Any]) -> str:
    """Only a matching relative API endpoint can receive OAuth credentials."""
    receipt = upload_receipt(response)
    intent_id = receipt.get("upload_intent_id")
    if (
        not isinstance(customer_id, str)
        or not _UUID.fullmatch(customer_id)
        or not isinstance(intent_id, str)
        or not _UUID.fullmatch(intent_id)
        or intent_id != receipt["file_id"]
        or receipt.get("method") != "PUT"
        or receipt["url"] != f"/api/external/customer/{customer_id}/upload-intents/{intent_id}"
    ):
        raise BlaaizError("Invalid upload intent URL or receipt; request a new intent")
    return receipt["url"]


def intent_metadata(data: bytes, content_type: Optional[str]) -> Dict[str, Any]:
    """Use exact bounded bytes and an allowed original MIME type."""
    if not isinstance(data, bytes) or not 1 <= len(data) <= MAX_INTENT_BYTES:
        raise BlaaizError("Upload intent requires 1 to 26214400 bytes")
    if content_type is None:
        if data.startswith(b"%PDF"):
            content_type = "application/pdf"
        elif data.startswith(b"\xff\xd8\xff"):
            content_type = "image/jpeg"
        elif data.startswith(b"\x89PNG"):
            content_type = "image/png"
    if content_type not in _ALLOWED_TYPES:
        raise BlaaizError("Upload intent requires PDF, JPEG or PNG content_type")
    return {"size_bytes": len(data), "content_type": content_type}
