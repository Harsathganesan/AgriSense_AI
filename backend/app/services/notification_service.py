"""
Farmer-friendly bilingual Notification Service for Crop Tracker, Rainfall & Rescheduling alerts.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List
import uuid
from app.database import get_collection


class NotificationService:
    COLLECTION = "notifications"

    @classmethod
    def create_notification(
        cls,
        user_id: str,
        crop_id: str,
        notif_type: str,
        title_en: str,
        title_ta: str,
        message_en: str,
        message_ta: str,
        severity: str = "info",
        # pyrefly: ignore[bad-function-definition]
        metadata: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        doc = {
            "_id": f"notif_{uuid.uuid4().hex[:12]}",
            "user_id": user_id,
            "crop_id": crop_id,
            "type": notif_type,
            "severity": severity,
            "title_en": title_en,
            "title_ta": title_ta,
            "message_en": message_en,
            "message_ta": message_ta,
            "is_read": False,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        get_collection(cls.COLLECTION).insert_one(doc)
        return doc

    @classmethod
    # pyrefly: ignore[bad-function-definition]
    def list_notifications(cls, user_id: str, crop_id: str = None, limit: int = 30) -> List[Dict[str, Any]]:
        query: Dict[str, Any] = {"user_id": user_id}
        if crop_id:
            query["crop_id"] = crop_id
        return list(get_collection(cls.COLLECTION).find(query).sort("created_at", -1).limit(limit))

