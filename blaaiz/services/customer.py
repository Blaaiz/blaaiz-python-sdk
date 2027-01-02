"""
Customer Service
"""

import base64
import os
import urllib.parse
import urllib.request
import urllib.error
from typing import Dict, Any, Optional, Union
from ..error import BlaaizError
from ..upload_intent import MAX_INTENT_BYTES, intent_metadata, upload_receipt


class CustomerService:
    """Service for managing customers."""

    def __init__(self, client: Any) -> None:
        self.client = client

    def create(self, customer_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new customer.

        Args:
            customer_data: Customer information

        Returns:
            API response containing customer data
        """
        required_fields = ["type", "email", "country"]

        for field in required_fields:
            if field not in customer_data or not customer_data[field]:
                raise ValueError(f"{field} is required")

        # Personal-ID fields identify an individual; businesses identify via
        # registration_number + incorporation_country instead.
        if customer_data["type"] == "individual":
            individual_fields = ["first_name", "last_name", "id_type", "id_number"]
            for field in individual_fields:
                if not customer_data.get(field):
                    raise ValueError(f"{field} is required when type is individual")
        elif customer_data["type"] == "business":
            business_fields = ["business_name", "registration_number", "incorporation_country"]
            for field in business_fields:
                if not customer_data.get(field):
                    raise ValueError(f"{field} is required when type is business")

        return self.client.make_request("POST", "/api/external/customer", customer_data)

    def list(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        List customers, optionally filtered and/or paginated.

        Args:
            filters: Optional query parameters. Supported keys include
                ``email``, ``id_number``, ``registration_number``,
                ``verification_status``, ``type`` and ``paginate``. When
                ``paginate`` is truthy the response includes ``links`` and
                ``meta`` pagination metadata.

        Returns:
            API response containing list of customers
        """
        endpoint = "/api/external/customer"
        if filters:
            params = {}
            for key, value in filters.items():
                if value is None:
                    continue
                if isinstance(value, bool):
                    params[key] = "true" if value else "false"
                else:
                    params[key] = value
            if params:
                endpoint = f"{endpoint}?{urllib.parse.urlencode(params)}"
        return self.client.make_request("GET", endpoint)

    def get(self, customer_id: str) -> Dict[str, Any]:
        """
        Get a specific customer.

        Args:
            customer_id: Customer ID

        Returns:
            API response containing customer data
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        return self.client.make_request("GET", f"/api/external/customer/{customer_id}")

    def update(self, customer_id: str, update_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update a customer.

        Args:
            customer_id: Customer ID
            update_data: Updated customer information

        Returns:
            API response containing updated customer data
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        return self.client.make_request("PUT", f"/api/external/customer/{customer_id}", update_data)

    def add_kyc(self, customer_id: str, kyc_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Add KYC data to a customer.

        Args:
            customer_id: Customer ID
            kyc_data: KYC information

        Returns:
            API response
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        return self.client.make_request(
            "POST", f"/api/external/customer/{customer_id}/kyc-data", kyc_data
        )

    def upload_files(self, customer_id: str, file_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Upload files to a customer.

        Args:
            customer_id: Customer ID
            file_data: File information

        Returns:
            API response
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        return self.client.make_request(
            "POST", f"/api/external/customer/{customer_id}/files", file_data
        )

    def list_beneficiaries(self, customer_id: str) -> Dict[str, Any]:
        """
        List all beneficiaries for a customer.

        Args:
            customer_id: Customer ID

        Returns:
            API response containing list of beneficiaries
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        return self.client.make_request("GET", f"/api/external/customer/{customer_id}/beneficiary")

    def get_beneficiary(self, customer_id: str, beneficiary_id: str) -> Dict[str, Any]:
        """
        Get a specific beneficiary for a customer.

        Args:
            customer_id: Customer ID
            beneficiary_id: Beneficiary ID

        Returns:
            API response containing beneficiary data
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        if not beneficiary_id:
            raise ValueError("Beneficiary ID is required")

        return self.client.make_request(
            "GET", f"/api/external/customer/{customer_id}/beneficiary/{beneficiary_id}"
        )

    def submit(self, customer_id: str) -> Dict[str, Any]:
        """
        Submit a customer for verification.

        Args:
            customer_id: Customer ID

        Returns:
            API response
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        return self.client.make_request("POST", f"/api/external/customer/{customer_id}/submit")

    def upgrade_kyb_scope(self, customer_id: str, upgrade_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Upgrade a business customer's KYB scope from MINIMAL to FULL.

        Args:
            customer_id: Customer ID
            upgrade_data: Upgrade information. Requires a non-empty ``owners``
                list; the API requires the ownership percentages to sum to 100.

        Returns:
            API response
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        owners = upgrade_data.get("owners") if upgrade_data else None
        if not isinstance(owners, list) or len(owners) == 0:
            raise ValueError("owners is required")

        return self.client.make_request(
            "POST", f"/api/external/customer/{customer_id}/upgrade-kyb-scope", upgrade_data
        )

    def link_kyc_session(self, customer_id: str, signa_session_id: str) -> Dict[str, Any]:
        """
        Verify an individual customer with an approved Signa session of your
        business. Requires the ``customer:write`` and
        ``compliance-kyc:pii:read`` scopes.

        Args:
            customer_id: Customer ID
            signa_session_id: Signa session ID

        Returns:
            API response containing the updated customer
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        if not signa_session_id:
            raise ValueError("signa_session_id is required")

        return self.client.make_request(
            "POST",
            f"/api/external/customer/{customer_id}/kyc-session",
            {"signa_session_id": signa_session_id},
        )

    def delete_owner(self, customer_id: str, owner_id: str) -> Dict[str, Any]:
        """
        Delete a beneficial owner from a business customer.

        Args:
            customer_id: Customer ID
            owner_id: Owner ID

        Returns:
            API response
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        if not owner_id:
            raise ValueError("Owner ID is required")

        return self.client.make_request(
            "DELETE", f"/api/external/customer/{customer_id}/owner/{owner_id}"
        )

    def get_owner_file_presigned_url(
        self, customer_id: str, owner_id: str, presigned_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Get a presigned URL for uploading an owner's identity document.

        Args:
            customer_id: Customer ID
            owner_id: Owner ID
            presigned_data: Requires ``file_category``
                (``id_document_front`` or ``id_document_back``).

        Returns:
            API response containing the presigned URL
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        if not owner_id:
            raise ValueError("Owner ID is required")

        if not presigned_data or not presigned_data.get("file_category"):
            raise ValueError("file_category is required")

        return self.client.make_request(
            "POST",
            f"/api/external/customer/{customer_id}/owner/{owner_id}/file/presigned-url",
            presigned_data,
        )

    def upload_owner_files(
        self, customer_id: str, owner_id: str, file_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Associate uploaded identity files with an owner.

        Args:
            customer_id: Customer ID
            owner_id: Owner ID
            file_data: Requires ``id_document_front`` (uuid);
                ``id_document_back`` (uuid) is optional.

        Returns:
            API response
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        if not owner_id:
            raise ValueError("Owner ID is required")

        if not file_data or not file_data.get("id_document_front"):
            raise ValueError("id_document_front is required")

        return self.client.make_request(
            "POST", f"/api/external/customer/{customer_id}/owner/{owner_id}/files", file_data
        )

    def list_documents(self, customer_id: str) -> Dict[str, Any]:
        """
        List all documents for a customer.

        Args:
            customer_id: Customer ID

        Returns:
            API response containing list of documents
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        return self.client.make_request("GET", f"/api/external/customer/{customer_id}/document")

    def get_document(self, customer_id: str, document_id: str) -> Dict[str, Any]:
        """
        Get a specific document for a customer.

        Args:
            customer_id: Customer ID
            document_id: Document ID

        Returns:
            API response containing document data
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        if not document_id:
            raise ValueError("Document ID is required")

        return self.client.make_request(
            "GET", f"/api/external/customer/{customer_id}/document/{document_id}"
        )

    def get_document_presigned_url(
        self, customer_id: str, upload_metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Get a presigned URL for uploading a customer document.

        Args:
            customer_id: Customer ID

        Returns:
            API response containing the presigned URL
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        endpoint = f"/api/external/customer/{customer_id}/document/presigned-url"
        if upload_metadata is None:
            return self.client.make_request("POST", endpoint)
        return self.client.make_request("POST", endpoint, upload_metadata)

    def create_document(self, customer_id: str, document_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a document record for a customer.

        Args:
            customer_id: Customer ID
            document_data: Requires ``type``, ``name`` and ``file_id`` (uuid);
                ``description`` is optional.

        Returns:
            API response containing the created document
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        required_fields = ["type", "name", "file_id"]
        for field in required_fields:
            if not document_data or not document_data.get(field):
                raise ValueError(f"{field} is required")

        return self.client.make_request(
            "POST", f"/api/external/customer/{customer_id}/document", document_data
        )

    def update_document(
        self, customer_id: str, document_id: str, document_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update a customer document.

        Args:
            customer_id: Customer ID
            document_id: Document ID
            document_data: Fields to update (all optional)

        Returns:
            API response containing the updated document
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        if not document_id:
            raise ValueError("Document ID is required")

        return self.client.make_request(
            "PUT", f"/api/external/customer/{customer_id}/document/{document_id}", document_data
        )

    def delete_document(self, customer_id: str, document_id: str) -> Dict[str, Any]:
        """
        Delete a customer document.

        Args:
            customer_id: Customer ID
            document_id: Document ID

        Returns:
            API response
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        if not document_id:
            raise ValueError("Document ID is required")

        return self.client.make_request(
            "DELETE", f"/api/external/customer/{customer_id}/document/{document_id}"
        )

    def upload_document_intent(
        self, customer_id: str, receipt: Dict[str, Any], file: bytes
    ) -> Dict[str, Any]:
        """Send the file bytes to an issued one-time authenticated intent."""
        return self.client.upload_customer_intent(customer_id, receipt, file)

    def upload_file_complete(
        self, customer_id: str, file_options: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Complete file upload process (get presigned URL, upload file, associate with customer).

        Args:
            customer_id: Customer ID
            file_options: File upload options containing:
                - file: File content (bytes, str, or URL)
                - file_category: Category ('identity', 'identity_back',
                  'proof_of_address', 'liveness_check')
                - filename: Optional filename
                - content_type: Optional content type
                - use_upload_intent: Explicit opt-in; defaults to legacy upload

        Returns:
            API response with file upload result
        """
        if not customer_id:
            raise ValueError("Customer ID is required")

        if not file_options:
            raise ValueError("File options are required")

        file_content = file_options.get("file")
        file_category = file_options.get("file_category")
        filename = file_options.get("filename")
        content_type = file_options.get("content_type")

        if not file_content:
            raise ValueError("File is required")

        if not file_category:
            raise ValueError("file_category is required")

        if file_category not in ["identity", "identity_back", "proof_of_address", "liveness_check"]:
            raise ValueError(
                "file_category must be one of: identity, identity_back, "
                "proof_of_address, liveness_check"
            )

        try:
            opt_in = file_options.get("use_upload_intent") is True
            presign_data: Dict[str, Any] = {
                "customer_id": customer_id,
                "file_category": file_category,
            }
            if opt_in:
                if not self.client.use_oauth:
                    raise BlaaizError("Upload intents require OAuth client credentials")
                file_buffer = self._process_file_content(
                    file_content, content_type, filename, MAX_INTENT_BYTES
                )
                presign_data.update(
                    intent_metadata(file_buffer["data"], file_buffer.get("content_type"))
                )
                receipt = upload_receipt(
                    self.client.make_request(
                        "POST", "/api/external/file/get-presigned-url", presign_data
                    )
                )
                self.upload_document_intent(customer_id, receipt, file_buffer["data"])
            else:
                receipt = upload_receipt(
                    self.client.make_request(
                        "POST", "/api/external/file/get-presigned-url", presign_data
                    )
                )
                if receipt.get("upload_intent_id"):
                    raise BlaaizError("One-time upload intent requires explicit opt-in")
                file_buffer = self._process_file_content(file_content, content_type, filename)
                self._upload_to_s3(
                    receipt["url"],
                    file_buffer["data"],
                    file_buffer.get("content_type"),
                    file_buffer.get("filename"),
                )
            presigned_url = receipt["url"]
            file_id = receipt["file_id"]

            # Step 4: Associate file with customer
            # Map file category to the correct field name expected by Laravel API
            file_field_mapping = {
                "identity": "id_file",
                "identity_back": "id_file_back",
                "liveness_check": "liveness_check_file",
                "proof_of_address": "proof_of_address_file",
            }

            file_field_name = file_field_mapping.get(file_category)
            if not file_field_name:
                raise BlaaizError(f"Unknown file category: {file_category}")

            file_association = self.client.make_request(
                "POST", f"/api/external/customer/{customer_id}/files", {file_field_name: file_id}
            )

            return {
                **file_association,
                "file_id": file_id,
                "presigned_url": presigned_url,
            }

        except Exception as e:
            # Provide better error information for debugging
            if isinstance(e, BlaaizError):
                # Re-raise BlaaizError as-is (already has good error message)
                raise e
            else:
                # Wrap other exceptions with context
                raise BlaaizError(f"File upload failed: {str(e)}")

    def _process_file_content(
        self,
        file_content: Union[bytes, str],
        content_type: Optional[str],
        filename: Optional[str],
        max_bytes: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Process file content from various formats."""
        result: Dict[str, Any] = {"filename": filename, "content_type": content_type}

        if isinstance(file_content, bytes):
            if max_bytes is not None and len(file_content) > max_bytes:
                raise BlaaizError("Upload intent requires 1 to 26214400 bytes")
            result["data"] = file_content
        elif isinstance(file_content, str):
            if (
                max_bytes is not None
                and not file_content.startswith(("http://", "https://"))
                and len(file_content) > ((max_bytes + 2) // 3) * 4 + 128
            ):
                raise BlaaizError("Upload intent file exceeds the byte limit")
            if file_content.startswith("data:"):
                # Handle data URL
                parts = file_content.split(",")
                if len(parts) != 2:
                    raise ValueError("Invalid data URL format")

                header = parts[0]
                data = parts[1]

                # Extract content type from data URL
                if not content_type and ";" in header:
                    content_type = header.split(":")[1].split(";")[0]
                    result["content_type"] = content_type

                if max_bytes is not None and len(data) > ((max_bytes + 2) // 3) * 4:
                    raise BlaaizError("Upload intent file exceeds the byte limit")
                result["data"] = base64.b64decode(data, validate=max_bytes is not None)
            elif file_content.startswith(("http://", "https://")):
                # Handle URL - download file
                download_result = (
                    self._download_file(file_content)
                    if max_bytes is None
                    else self._download_file(file_content, max_bytes)
                )
                result.update(download_result)
                if max_bytes is not None and content_type:
                    result["content_type"] = content_type
            else:
                # Handle plain base64 string
                if max_bytes is not None and len(file_content) > ((max_bytes + 2) // 3) * 4:
                    raise BlaaizError("Upload intent file exceeds the byte limit")
                result["data"] = base64.b64decode(file_content, validate=max_bytes is not None)
        else:
            raise ValueError("File content must be bytes or string")

        return result

    def _download_file(self, url: str, max_bytes: Optional[int] = None) -> Dict[str, Any]:
        """Download file from URL."""
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Blaaiz-Python-SDK/1.7.0"},  # x-release-please-version
            )

            with urllib.request.urlopen(req, timeout=30) as response:
                if response.status >= 300:
                    raise BlaaizError(f"Failed to download file: HTTP {response.status}")

                file_data = response.read() if max_bytes is None else response.read(max_bytes + 1)
                if max_bytes is not None and len(file_data) > max_bytes:
                    raise BlaaizError("Upload intent file exceeds the byte limit")
                content_type = response.headers.get("content-type")

                # Extract filename from URL or Content-Disposition
                filename = None
                content_disposition = response.headers.get("content-disposition")
                if content_disposition and "filename=" in content_disposition:
                    filename = content_disposition.split("filename=")[1].strip("\"'")

                if not filename:
                    filename = os.path.basename(url.split("?")[0])

                # Add extension based on content type if missing
                if filename and not os.path.splitext(filename)[1] and content_type:
                    ext = self._get_extension_from_content_type(content_type)
                    if ext:
                        filename += ext

                return {"data": file_data, "content_type": content_type, "filename": filename}

        except urllib.error.URLError as e:
            raise BlaaizError(f"File download failed: {str(e)}")
        except Exception as e:
            raise BlaaizError(f"File download failed: {str(e)}")

    def _get_extension_from_content_type(self, content_type: str) -> Optional[str]:
        """Get file extension from content type."""
        mime_to_ext = {
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
            "image/png": ".png",
            "image/gif": ".gif",
            "image/webp": ".webp",
            "image/bmp": ".bmp",
            "image/tiff": ".tiff",
            "application/pdf": ".pdf",
            "text/plain": ".txt",
            "application/msword": ".doc",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
        }

        return mime_to_ext.get(content_type.split(";")[0])

    def _upload_to_s3(
        self,
        presigned_url: str,
        file_data: bytes,
        content_type: Optional[str],
        filename: Optional[str],
    ) -> None:
        """Upload file to S3 using presigned URL."""
        headers = {"Content-Length": str(len(file_data))}

        if content_type:
            headers["Content-Type"] = content_type

        if filename:
            headers["Content-Disposition"] = f'attachment; filename="{filename}"'

        req = urllib.request.Request(presigned_url, data=file_data, headers=headers, method="PUT")

        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                if response.status < 200 or response.status >= 300:
                    raise BlaaizError(f"S3 upload failed with status {response.status}")

                # Verify S3 upload success by checking for ETag
                etag = response.headers.get("ETag")
                if not etag:
                    raise BlaaizError("S3 upload failed: No ETag received from S3")

        except urllib.error.URLError as e:
            raise BlaaizError(f"S3 upload request failed: {str(e)}")
        except Exception as e:
            raise BlaaizError(f"S3 upload failed: {str(e)}")
