import re

import httpx

from .config import settings
from .security import secret_value


class ProviderError(Exception):
    def __init__(self, message, ambiguous=False, retry=False):
        super().__init__(message)
        self.ambiguous = ambiguous
        self.retry = retry


class WhatsApp:
    def __init__(self, db):
        self.token = secret_value(db, "whatsapp_access_token", settings.whatsapp_access_token)
        self.phone_id = secret_value(db, "whatsapp_phone_number_id", settings.whatsapp_phone_number_id)
        self.waba = secret_value(db, "whatsapp_waba_id", settings.whatsapp_waba_id)
        version = settings.graph_api_version
        if not re.fullmatch(r"v\d+\.\d+", version):
            raise ValueError("Invalid Graph API version.")
        self.base = "https://graph.facebook.com/" + version

    def request(self, method, route, **kwargs):
        if not self.token:
            raise ProviderError("WhatsApp access token is not configured.")
        try:
            with httpx.Client(timeout=httpx.Timeout(30, connect=10)) as client:
                response = client.request(
                    method,
                    self.base + "/" + route,
                    headers={"Authorization": "Bearer " + self.token},
                    **kwargs,
                )
        except httpx.ConnectError:
            raise ProviderError("Could not connect to Meta.", retry=True)
        except httpx.HTTPError:
            raise ProviderError(
                "Meta send result is uncertain; reconcile before retry.", ambiguous=method == "POST"
            )
        if response.status_code >= 500:
            raise ProviderError(
                "Meta returned a server error; reconcile before retry.", ambiguous=method == "POST"
            )
        if response.status_code == 429:
            raise ProviderError("Meta rate limit reached.", retry=True)
        if response.status_code >= 400:
            try:
                code = response.json().get("error", {}).get("code", response.status_code)
            except ValueError:
                code = response.status_code
            if code == 100:
                raise ProviderError(
                    "Meta rejected request (code 100). Check the account ID, token permissions and system-user asset assignment."
                )
            raise ProviderError(f"Meta rejected request (code {code}).")
        try:
            return response.json()
        except ValueError:
            raise ProviderError("Unexpected Meta response.", ambiguous=method == "POST")

    def send(self, payload):
        result = self.request("POST", self.phone_id + "/messages", json=payload)
        try:
            return result["messages"][0]["id"]
        except (KeyError, IndexError):
            raise ProviderError("Meta response has no message ID; reconcile before retry.", ambiguous=True)

    def templates(self):
        records, after = [], None
        for _ in range(100):
            params = {"fields": "name,status,language,components,category", "limit": 100}
            if after:
                params["after"] = after
            result = self.request("GET", self.waba + "/message_templates", params=params)
            records.extend(result.get("data", []))
            after = (
                result.get("paging", {}).get("cursors", {}).get("after")
                if result.get("paging", {}).get("next")
                else None
            )
            if not after:
                return records
        raise ProviderError("Meta template listing exceeded pagination limit.")

    def upload_image(self, path):
        with path.open("rb") as file:
            result = self.request(
                "POST",
                self.phone_id + "/media",
                data={"messaging_product": "whatsapp", "type": "image/png"},
                files={"file": (path.name, file, "image/png")},
            )
        return result["id"]


def validate_template(record, expected):
    components = record.get("components", [])
    by_type = {c["type"].upper(): c for c in components}
    category = expected.get("category", "MARKETING")
    if record.get("category") != category:
        return f"Template category differs from {category.title()}."
    header_format = expected.get("header_format", "IMAGE")
    if header_format == "NONE":
        if "HEADER" in by_type:
            return "Template must not have a header."
    elif by_type.get("HEADER", {}).get("format") != header_format:
        return "Template must use an image header."
    if by_type.get("BODY", {}).get("text", "").strip() != expected["body"].strip():
        return "Meta body differs from reviewed catalogue."
    if by_type.get("FOOTER", {}).get("text", "").strip() != expected["footer"].strip():
        return "Meta footer differs from reviewed catalogue."
    buttons = by_type.get("BUTTONS", {}).get("buttons", [])
    if [b.get("text") for b in buttons] != [b["label"] for b in expected["options"]] or any(
        b.get("type") != "QUICK_REPLY" for b in buttons
    ):
        return "Meta button labels/order differ from workflow."
    return ""
