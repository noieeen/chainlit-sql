from chainlit.data.storage_clients.s3 import S3StorageClient
from typing import Any, Dict, Union
from chainlit.logger import logger


class SupabaseS3StorageClient(S3StorageClient):
    """Custom S3StorageClient that generates correct Supabase public URLs"""

    def __init__(self, bucket: str, supabase_url: str, **kwargs: Any):
        super().__init__(bucket, **kwargs)
        self.supabase_url = supabase_url.rstrip("/")
        logger.info("SupabaseS3StorageClient initialized")

    def sync_upload_file(
        self,
        object_key: str,
        data: Union[bytes, str],
        mime: str = "application/octet-stream",
        overwrite: bool = True,
        content_disposition: str | None = None,
    ) -> Dict[str, Any]:
        try:
            if content_disposition is not None:
                self.client.put_object(
                    Bucket=self.bucket,
                    Key=object_key,
                    Body=data,
                    ContentType=mime,
                    ContentDisposition=content_disposition,
                )
            else:
                self.client.put_object(
                    Bucket=self.bucket, Key=object_key, Body=data, ContentType=mime
                )
            # Generate correct Supabase public URL
            url = f"{self.supabase_url}/storage/v1/object/public/{self.bucket}/{object_key}"
            logger.info(f"SupabaseS3StorageClient generated URL: {url}")
            return {"object_key": object_key, "url": url}
        except Exception as e:
            logger.warning(f"SupabaseS3StorageClient, upload_file error: {e}")
            return {}

    def sync_get_read_url(self, object_key: str) -> str:
        """Generate correct Supabase public URL for reading"""
        try:
            url = f"{self.supabase_url}/storage/v1/object/public/{self.bucket}/{object_key}"
            logger.info(f"SupabaseS3StorageClient get_read_url: {url}")
            return url
        except Exception as e:
            logger.warning(f"SupabaseS3StorageClient, get_read_url error: {e}")
            return object_key

    async def get_read_url(self, object_key: str) -> str:
        """Async version of get_read_url"""
        return self.sync_get_read_url(object_key)
