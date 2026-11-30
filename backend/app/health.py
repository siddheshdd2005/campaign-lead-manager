from .config import settings
from .db import now
from .security import secret_value, store_setting
from .whatsapp import ProviderError, WhatsApp


def refresh_phone_health(db):
    phone_id = secret_value(db, "whatsapp_phone_number_id", settings.whatsapp_phone_number_id)
    try:
        response = WhatsApp(db).request(
            "GET", phone_id, params={"fields": "id,display_phone_number,verified_name,quality_rating"}
        )
        health = {
            "phone_id": phone_id,
            "rating": response.get("quality_rating", "UNKNOWN").upper(),
            "number_ending": response.get("display_phone_number", "")[-4:],
            "verified_name": response.get("verified_name", ""),
            "checked_at": now().isoformat(),
            "error": "",
        }
    except ProviderError as exc:
        health = {
            "phone_id": phone_id,
            "rating": "UNKNOWN",
            "checked_at": now().isoformat(),
            "error": str(exc),
        }
    store_setting(db, "phone_health", health)
    # Number quality is displayed for information; it does not gate or pause sends.
    return health
