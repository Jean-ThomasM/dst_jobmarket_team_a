from minio import Minio
from minio.error import S3Error
from minio.commonconfig import CopySource
import time
import json
import io
import os


class MinioLink:
    def __init__(
        self,
        minio_service,
        minio_port,
        minio_access_key,
        minio_secret_key,
        france_travail_bucket,
        use_tls: bool = False,
    ):
        """Helper MinIO tolérant aux variations d'env:
        - MINIO_SERVICE peut être un host seul ("service-minio") ou "host:port".
        - credentials via MINIO_ACCESS_KEY/MINIO_SECRET_KEY ou MINIO_ROOT_USER/MINIO_ROOT_PASSWORD.
        - supporte TLS via MINIO_USE_TLS=true.
        """
        # Normalise service/port si le service contient déjà ":port".
        svc = str(minio_service)
        prt = int(minio_port)
        if ":" in svc:
            host, _, port_str = svc.partition(":")
            try:
                prt = int(port_str)
            except ValueError:
                pass
            svc = host

        self.service = svc
        self.port = prt
        self.access_key = minio_access_key
        self.secret_key = minio_secret_key
        self.client = None
        self.bucket = france_travail_bucket
        self.run_id = None
        self.use_tls = bool(use_tls)

    @classmethod
    def from_env(cls, bucket_env_var: str) -> "MinioLink":
        # Aligné sur les manifests 08/10 :
        # - MINIO_ENDPOINT (ex: "service-minio:9000") obligatoire côté cluster
        # - MINIO_ROOT_USER / MINIO_ROOT_PASSWORD pour les credentials
        endpoint = os.getenv("MINIO_ENDPOINT", "service-minio:9000")
        if ":" in endpoint:
            host, _, port = endpoint.partition(":")
            svc = host
            try:
                port = int(port)
            except ValueError:
                port = 9000
        else:
            svc = endpoint
            port = 9000

        access_key = os.getenv("MINIO_ACCESS_KEY", "ingestion_user")
        secret_key = os.getenv("MINIO_SECRET_KEY", "mot_de_passe_ingestion")
        use_tls = (os.getenv("MINIO_USE_TLS", "false").lower() == "true")

        return cls(
            minio_service=svc,
            minio_port=int(port),
            minio_access_key=access_key,
            minio_secret_key=secret_key,
            france_travail_bucket=os.getenv(bucket_env_var, "raw-francetravail"),
            use_tls=use_tls,
        )

    # alias agnostique
    def connect(self):
        return self.connect_minio()

    def init_minio_bucket(self, run_id):
        self.minio_endpoint = f"{self.service}:{self.port}"
        client = Minio(
            self.minio_endpoint,
            access_key=self.access_key,
            secret_key=self.secret_key,
            secure=self.use_tls,
        )
        self.client = client
        self.run_id = run_id
        self._ensure_bucket_exists(self.bucket)

        return client
    
    def connect_minio(self):
        self.minio_endpoint = f"{self.service}:{self.port}"
        client = Minio(
            self.minio_endpoint,
            access_key=self.access_key,
            secret_key=self.secret_key,
            secure=self.use_tls,
        )
        self.client = client
        self._ensure_bucket_exists(self.bucket)
        return client

    def send_data_bucket(self, data, file_name):
        payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        buf = io.BytesIO(payload)
        object_name = f"{self.run_id}__{file_name}"
        self.client.put_object(
            bucket_name=self.bucket,
            object_name=object_name,
            data=buf,
            length=len(payload),
            content_type="application/json",
        )

    def _ensure_bucket_exists(self, bucket_name: str):
        if not self.client.bucket_exists(bucket_name):
            self.client.make_bucket(bucket_name)

    def move_object(self, src_key: str, dst_bucket: str = "done-francetravail", dst_key: str | None = None):
        """Move an object to another bucket: copy then delete source.
        If dst_key is None, reuse src_key. Keys are full names like "RUNID__file.json".
        """
        if self.client is None or self.bucket is None:
            raise RuntimeError("MinIO client not initialized")

        if dst_key is None:
            dst_key = src_key

        # Ensure destination bucket exists
        self._ensure_bucket_exists(dst_bucket)

        # Copy server-side
        result = self.client.copy_object(
            bucket_name=dst_bucket,
            object_name=dst_key,
            source=CopySource(self.bucket, src_key),
        )

        # Light verification: ensure destination now exists
        self.client.stat_object(dst_bucket, dst_key)

        # Delete source only after successful copy
        self.client.remove_object(self.bucket, src_key)

        return result

    def list_objects_bucket(self, prefix=None):
        """Yield object keys with up to 3 retries. Fail fast only on permanent auth/config errors."""
        if self.client is None or self.bucket is None:
            raise RuntimeError("MinIO client not initialized")

        # Errors that won't succeed on retry: fail fast
        permanent_codes = {
            "AccessDenied",
            "InvalidAccessKeyId",
            "SignatureDoesNotMatch",
            "NoSuchBucket",
            "NoSuchKey",
            "AuthorizationHeaderMalformed",
            "MethodNotAllowed",
        }

        emitted = set()

        for attempt in range(1, 4):  # 3 attempts
            try:
                for obj in self.client.list_objects(self.bucket, prefix=prefix, recursive=True):
                    name = obj.object_name
                    if name not in emitted:
                        emitted.add(name)
                        yield name
                return  # success, stop retry loop
            except S3Error as e:
                # Fail fast on permanent errors
                if e.code in permanent_codes:
                    raise
                # Otherwise retry if attempts remain
                if attempt < 3:
                    time.sleep(0.5 * attempt)  # small backoff
                    continue
                raise
            except OSError:
                if attempt < 3:
                    time.sleep(0.5 * attempt)
                    continue
                raise

    def get_object_bytes(self, object_name):
        """Return the raw bytes of an object. Expect a fully-qualified key (e.g., "<run_id>/file.json")."""
        if self.client is None or self.bucket is None:
            raise RuntimeError("MinIO client not initialized")

        response = self.client.get_object(self.bucket, object_name)
        try:
            payload = response.read()
        finally:
            response.close()
            response.release_conn()

        return payload

    def get_data_bucket(self, file_name):
        # Expect a fully-qualified key (e.g., "<run_id>/name.json"). No implicit prefixing.
        payload = self.get_object_bytes(file_name)
        return json.loads(payload.decode("utf-8"))

    def put_object_bytes(self, object_name: str, payload: bytes, content_type: str = "application/octet-stream"):
        """Upload raw bytes into the configured bucket."""
        if self.client is None or self.bucket is None:
            raise RuntimeError("MinIO client not initialized")

        buf = io.BytesIO(payload)
        self.client.put_object(
            bucket_name=self.bucket,
            object_name=object_name,
            data=buf,
            length=len(payload),
            content_type=content_type,
        )

    def put_text_object(self, object_name: str, text: str, content_type: str = "text/plain; charset=utf-8"):
        """Upload a UTF-8 text blob into the configured bucket."""
        payload = text.encode("utf-8")
        self.put_object_bytes(object_name, payload, content_type=content_type)

    def object_exists(self, object_name: str) -> bool:
        """Check the existence of an object without raising on common 'not found' codes."""
        if self.client is None or self.bucket is None:
            raise RuntimeError("MinIO client not initialized")

        try:
            self.client.stat_object(self.bucket, object_name)
            return True
        except S3Error as exc:
            if exc.code in ("NoSuchKey", "NoSuchObject"):
                return False
            raise
