import os
import logging
import shutil
from datetime import timedelta
from typing import Optional

logger = logging.getLogger(__name__)

class StorageAdapter:
    def __init__(self, bucket_name: str = None, use_local: bool = False):
        self.bucket_name = bucket_name or os.getenv("GCS_BUCKET_NAME")
        self.use_local = use_local or os.getenv("USE_LOCAL_STORAGE", "false").lower() == "true" or not self.bucket_name
        self.client = None
        self.bucket = None
        
        # Local storage path
        self.local_base_path = "local_storage"
        if not os.path.exists(self.local_base_path):
            os.makedirs(self.local_base_path)

        if not self.use_local:
            try:
                from google.cloud import storage
                self.client = storage.Client()
                self.bucket = self.client.bucket(self.bucket_name)
                logger.info(f"Connected to GCS Bucket: {self.bucket_name}")
            except Exception as e:
                logger.warning(f"Failed to connect to GCS: {e}. Falling back to Local Storage.")
                self.use_local = True

    def upload_file(self, source_path: str, destination_path: str) -> str:
        """
        Uploads a file to storage and returns the stored path (key).
        """
        if not os.path.exists(source_path):
            logger.error(f"Source file not found: {source_path}")
            return ""

        if self.use_local:
            # Simulate upload by copying to local storage folder
            dest_full_path = os.path.join(self.local_base_path, destination_path)
            os.makedirs(os.path.dirname(dest_full_path), exist_ok=True)
            shutil.copy2(source_path, dest_full_path)
            logger.info(f"[LocalStorage] File saved: {dest_full_path}")
            return destination_path

        try:
            blob = self.bucket.blob(destination_path)
            blob.upload_from_filename(source_path)
            logger.info(f"[GCS] File uploaded: gs://{self.bucket_name}/{destination_path}")
            return destination_path
        except Exception as e:
            logger.error(f"GCS upload error: {e}")
            return ""

    def download_file(self, source_path: str, destination_path: str):
        if self.use_local:
             src_full_path = os.path.join(self.local_base_path, source_path)
             if os.path.exists(src_full_path):
                 shutil.copy2(src_full_path, destination_path)
             return

        try:
            blob = self.bucket.blob(source_path)
            blob.download_to_filename(destination_path)
        except Exception as e:
             logger.error(f"GCS download error: {e}")

    def get_public_url(self, path: str) -> str:
        """
        Returns a accessible URL for the file. 
        For GCS, generates a Signed URL (valid for 1 hour).
        For Local, returns a static route path.
        """
        if not path: return ""
        
        if self.use_local:
            return f"/storage/{path}"
            
        try:
            blob = self.bucket.blob(path)
            # Generate V4 signed URL
            return blob.generate_signed_url(
                version="v4",
                expiration=timedelta(minutes=60),
                method="GET"
            )
        except Exception as e:
            logger.warning(f"Failed to generate signed URL for {path}: {e}")
            return ""

    def delete_folder(self, folder_path: str):
        """
        Deletes a "folder" (prefix) from storage.
        """
        if not folder_path: return

        if self.use_local:
            target_path = os.path.join(self.local_base_path, folder_path)
            if os.path.exists(target_path):
                try:
                    shutil.rmtree(target_path)
                    logger.info(f"[LocalStorage] Deleted folder: {target_path}")
                except Exception as e:
                    logger.error(f"[LocalStorage] Error deleting folder {target_path}: {e}")
            return

        try:
            # GCS doesn't have folders, so we delete all blobs with the prefix
            blobs = self.bucket.list_blobs(prefix=folder_path)
            # Batch deletion is more efficient
            for blob in blobs:
                blob.delete()
            logger.info(f"[GCS] Deleted blobs with prefix: {folder_path}")
        except Exception as e:
            logger.error(f"[GCS] Error deleting folder {folder_path}: {e}")
