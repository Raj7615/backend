from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.config import settings


def _json_default(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def _normalize(document: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(document, default=_json_default))


class MongoService:
    def __init__(self) -> None:
        self.root = settings.local_mongo_root

    def _use_real_mongo(self) -> bool:
        return bool(settings.mongo_uri)

    def _get_collection_file(self, collection_name: str) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        return self.root / f"{collection_name}.json"

    def _load_local_collection(self, collection_name: str) -> list[dict[str, Any]]:
        file_path = self._get_collection_file(collection_name)
        if not file_path.exists():
            return []
        return json.loads(file_path.read_text(encoding="utf-8"))

    def _save_local_collection(self, collection_name: str, documents: list[dict[str, Any]]) -> None:
        file_path = self._get_collection_file(collection_name)
        file_path.write_text(json.dumps(documents, indent=2), encoding="utf-8")

    def _get_real_collection(self, collection_name: str):
        from pymongo import MongoClient

        client = MongoClient(settings.mongo_uri)
        db = client[settings.mongo_db_name]
        return client, db[collection_name]

    def insert_one(self, collection_name: str, document: dict[str, Any]) -> dict[str, Any]:
        normalized = _normalize(document)
        normalized.setdefault("_id", uuid4().hex)

        if self._use_real_mongo():
            client, collection = self._get_real_collection(collection_name)
            try:
                collection.insert_one(normalized)
            finally:
                client.close()
            return normalized

        documents = self._load_local_collection(collection_name)
        documents.append(normalized)
        self._save_local_collection(collection_name, documents)
        return normalized

    def latest_by_farm(self, collection_name: str, farm_id: str, sort_field: str = "timestamp") -> dict[str, Any] | None:
        if self._use_real_mongo():
            client, collection = self._get_real_collection(collection_name)
            try:
                document = collection.find_one({"farm_id": farm_id}, sort=[(sort_field, -1)])
                return _normalize(document) if document else None
            finally:
                client.close()

        documents = [doc for doc in self._load_local_collection(collection_name) if doc.get("farm_id") == farm_id]
        if not documents:
            return None
        documents.sort(key=lambda item: item.get(sort_field) or "", reverse=True)
        return documents[0]

    def list_by_farm(
        self,
        collection_name: str,
        farm_id: str,
        *,
        limit: int = 20,
        sort_field: str = "timestamp",
    ) -> list[dict[str, Any]]:
        if self._use_real_mongo():
            client, collection = self._get_real_collection(collection_name)
            try:
                return [_normalize(document) for document in collection.find({"farm_id": farm_id}).sort(sort_field, -1).limit(limit)]
            finally:
                client.close()

        documents = [doc for doc in self._load_local_collection(collection_name) if doc.get("farm_id") == farm_id]
        documents.sort(key=lambda item: item.get(sort_field) or "", reverse=True)
        return documents[:limit]

    def find_one(
        self,
        collection_name: str,
        filters: dict[str, Any],
        *,
        sort_field: str | None = None,
    ) -> dict[str, Any] | None:
        if self._use_real_mongo():
            client, collection = self._get_real_collection(collection_name)
            try:
                if sort_field:
                    document = collection.find_one(filters, sort=[(sort_field, -1)])
                else:
                    document = collection.find_one(filters)
                return _normalize(document) if document else None
            finally:
                client.close()

        documents = self._load_local_collection(collection_name)
        filtered = [
            document
            for document in documents
            if all(document.get(key) == value for key, value in filters.items())
        ]
        if not filtered:
            return None
        if sort_field:
            filtered.sort(key=lambda item: item.get(sort_field) or "", reverse=True)
        return filtered[0]

    def list_documents(
        self,
        collection_name: str,
        *,
        filters: dict[str, Any] | None = None,
        limit: int = 20,
        sort_field: str = "created_at",
    ) -> list[dict[str, Any]]:
        filters = filters or {}
        if self._use_real_mongo():
            client, collection = self._get_real_collection(collection_name)
            try:
                cursor = collection.find(filters).sort(sort_field, -1).limit(limit)
                return [_normalize(document) for document in cursor]
            finally:
                client.close()

        documents = [
            document
            for document in self._load_local_collection(collection_name)
            if all(document.get(key) == value for key, value in filters.items())
        ]
        documents.sort(key=lambda item: item.get(sort_field) or "", reverse=True)
        return documents[:limit]

    def count_documents(self, collection_name: str) -> int:
        if self._use_real_mongo():
            client, collection = self._get_real_collection(collection_name)
            try:
                return collection.count_documents({})
            finally:
                client.close()
        return len(self._load_local_collection(collection_name))

    def create_activity_log(self, *, user_id: str, action: str, entity: str, timestamp: datetime, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.insert_one(
            "activity_logs",
            {
                "user_id": user_id,
                "action": action,
                "entity": entity,
                "timestamp": timestamp,
                "metadata": metadata or {},
            },
        )

    def create_sensor_data(self, document: dict[str, Any]) -> dict[str, Any]:
        return self.insert_one("sensor_data", document)

    def create_weather_data(self, document: dict[str, Any]) -> dict[str, Any]:
        return self.insert_one("weather_data", document)

    def create_satellite_data(self, document: dict[str, Any]) -> dict[str, Any]:
        return self.insert_one("satellite_data", document)

    def create_ml_run(self, document: dict[str, Any]) -> dict[str, Any]:
        return self.insert_one("ml_runs", document)

    def create_farm_snapshot(self, document: dict[str, Any]) -> dict[str, Any]:
        return self.insert_one("farms_snapshots", document)

    def create_pipeline_run(self, document: dict[str, Any]) -> dict[str, Any]:
        return self.insert_one("pipeline_runs", document)


mongo_service = MongoService()
