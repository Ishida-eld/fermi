import os
import logging
from typing import Dict, Optional, Any
from datetime import datetime

try:
    from google.cloud import firestore
except ImportError:
    firestore = None

logger = logging.getLogger(__name__)

class FirestoreAdapter:
    def __init__(self, collection_name: str = "jobs", use_mock: bool = False):
        self.collection_name = collection_name
        self.use_mock = use_mock or os.getenv("USE_MOCK_DB", "false").lower() == "true"
        self.client = None
        self._mock_db: Dict[str, Any] = {}

        if not self.use_mock:
            if firestore:
                try:
                    self.client = firestore.Client()
                    logger.info("Connected to Google Cloud Firestore")
                except Exception as e:
                    logger.warning(f"Failed to connect to Firestore: {e}. Falling back to Mock DB.")
                    self.use_mock = True
            else:
                logger.warning("google-cloud-firestore not installed. Falling back to Mock DB.")
                self.use_mock = True

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        if self.use_mock:
            return self._mock_db.get(job_id)
        
        try:
            doc_ref = self.client.collection(self.collection_name).document(job_id)
            doc = doc_ref.get()
            if doc.exists:
                return doc.to_dict()
            return None
        except Exception as e:
            logger.error(f"Firestore get error: {e}")
            return None

    def create_job(self, job_id: str, data: Dict[str, Any]):
        data["created_at"] = datetime.now().isoformat()
        data["updated_at"] = datetime.now().isoformat()
        
        if self.use_mock:
            self._mock_db[job_id] = data
            logger.info(f"[MockDB] Job created: {job_id}")
            return
            
        try:
            doc_ref = self.client.collection(self.collection_name).document(job_id)
            doc_ref.set(data)
        except Exception as e:
            logger.error(f"Firestore create error: {e}")
            # Fallback to keep system running
            self._mock_db[job_id] = data

    def update_job(self, job_id: str, data: Dict[str, Any]):
        data["updated_at"] = datetime.now().isoformat()
        
        if self.use_mock:
            if job_id in self._mock_db:
                self._mock_db[job_id].update(data)
                logger.info(f"[MockDB] Job updated: {job_id} -> {data.get('status')}")
            return

        try:
            doc_ref = self.client.collection(self.collection_name).document(job_id)
            doc_ref.update(data)
        except Exception as e:
            logger.error(f"Firestore update error: {e}")

    def list_jobs(self, limit: int = 20) -> list[Dict[str, Any]]:
        if self.use_mock:
            # Sort by created_at desc (if possible), or just return list
            return list(self._mock_db.values())[:limit]
        
        try:
            # Sort by created_at desc
            logger.info("DEBUG: Calling list_jobs (Sort by created_at DESC)")
            docs_stream = self.client.collection(self.collection_name)\
                .order_by("created_at", direction=firestore.Query.DESCENDING)\
                .limit(limit)\
                .stream()
            results = [doc.to_dict() for doc in docs_stream]
            # Force sort in Python to guarantee order (handles cases where Firestore sort might be ambiguous or limited)
            results.sort(key=lambda x: x.get('created_at', ''), reverse=True)
            logger.info(f"Found {len(results)} jobs")
            return results
        except Exception as e:
            logger.error(f"Firestore list error: {e}")
            return []

    def delete_job(self, job_id: str):
        if self.use_mock:
            if job_id in self._mock_db:
                del self._mock_db[job_id]
                logger.info(f"[MockDB] Job deleted: {job_id}")
            return

        try:
            self.client.collection(self.collection_name).document(job_id).delete()
            logger.info(f"Firestore Job deleted: {job_id}")
        except Exception as e:
            logger.error(f"Firestore delete error: {e}")

    # Config Persistence Methods
    def get_config(self, key: str = "main") -> dict:
        """Get system configuration (e.g. char settings) from 'configs' collection."""
        if self.use_mock:
            # For mock, we can just return what we have or an empty dict
            # If we wanted to mock it properly, we'd need another dict.
            # For now, let's fallback to returning empty (meaning use default config.json locally)
            return {}
        
        try:
            doc = self.client.collection("configs").document(key).get()
            if doc.exists:
                return doc.to_dict()
            return {}
        except Exception as e:
            logger.error(f"Firestore get_config error: {e}")
            return {}

    def save_config(self, data: dict, key: str = "main"):
        """Save system configuration."""
        if self.use_mock:
            return
        
        try:
            self.client.collection("configs").document(key).set(data)
            logger.info(f"Saved config to Firestore: {key}")
        except Exception as e:
            logger.error(f"Firestore save_config error: {e}")

