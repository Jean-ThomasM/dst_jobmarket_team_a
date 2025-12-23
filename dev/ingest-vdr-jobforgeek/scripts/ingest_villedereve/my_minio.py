import os
import mimetypes
from minio import Minio
from minio.error import S3Error
from minio.commonconfig import CopySource

# ---- Settings (should comes from env variables) ----
ENDPOINT = os.getenv("MINIO_ENDPOINT")
ACCESS_KEY = os.getenv("MINIO_ROOT_USER")
SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD")
USE_TLS = os.getenv("MINIO_USE_TLS", "false").lower() == "true"  # use true if HTTPS

client = Minio(
    ENDPOINT,
    access_key=ACCESS_KEY,
    secret_key=SECRET_KEY,
    secure=USE_TLS
)

def ensure_bucket(bucket_name: str):
    """Create the bucket if it doesn't exist."""
    exists = client.bucket_exists(bucket_name)
    if not exists:
        client.make_bucket(bucket_name)

def upload_file(bucket_name: str, local_path: str, object_name: str | None = None, overwrite: bool = True):
    """Upload one file."""
    if object_name is None:
        object_name = os.path.basename(local_path)

    # Avoid download same file: compare stat_object (ETag/size)
    if not overwrite:
        try:
            st = client.stat_object(bucket_name, object_name)
            # if same size, consider it as up to date
            if st.size == os.path.getsize(local_path):
                print(f"[skip] {object_name} already exists with same size.")
                return
        except S3Error:
            pass  # doesn't exist: continue

    content_type, _ = mimetypes.guess_type(local_path)
    client.fput_object(
        bucket_name=bucket_name,
        object_name=object_name,
        file_path=local_path,
        content_type=content_type or "application/octet-stream",
    )
    print(f"[OK] Uploaded: {local_path} -> s3://{bucket_name}/{object_name}")

def upload_directory(bucket_name: str, local_dir: str, prefix: str = "", overwrite: bool = True):
    """Upload folder content recursively keeping folder structure."""
    for root, _, files in os.walk(local_dir):
        for f in files:
            full = os.path.join(root, f)
            # objet = prefix/path_rel
            rel = os.path.relpath(full, start=local_dir).replace("\\", "/")
            object_name = f"{prefix.rstrip('/')}/{rel}" if prefix else rel
            upload_file(bucket_name, full, object_name, overwrite=overwrite)

def get_bucket_folder_list(bucket_name: str, folder: str):
   """ Return the list of all files present in the specified folder in the bucket, with their 
   informations (name, size, last modified date, and etag)
   """
   result = []
   try:
      # recursive=False to show only current folder.
      for obj in client.list_objects(bucket_name, prefix=folder, recursive=False):
         result.append({"name": obj.object_name, "size": obj.size, "last_modified": obj.last_modified, "ETag": obj.etag})
   except S3Error as e:
      print("Erreur MinIO:", e)

   return result

def list_new_city_txt(bucket_name: str, folder: str) -> list[str]:
    """
    Liste les objets .txt directement sous data/new-city/ (non récursif, ignore 'archive/').
    Retourne la liste des object_names complets (avec le préfixe).
    """
    items = get_bucket_folder_list(bucket_name, folder)
    out = []
    for it in items:
        name = it.get("name", "")
        # ignore sous-dossiers et fichiers non .txt
        if not name or not name.lower().endswith(".txt"):
            continue
        # ignore la branche 'archive' si jamais remontée comme objet
        if "/archive/" in name:
            continue
        out.append(name)
    return sorted(out)

def move_to_archive(object_name: str,
                    bucket: str = "raw-villedereve",
                    archive_prefix: str = "data/new-city/archive/") -> str:
    """
    Déplace un objet vers le dossier archive (copy + delete).
    Renvoie le nom d'objet d'archive créé.
    """
    base = os.path.basename(object_name)  # ex: "69123-lyon.txt"
    dest = f"{archive_prefix.rstrip('/')}/{base}"

    # copy
    client.copy_object(
        bucket,
        dest,
        CopySource(bucket, object_name)
    )
    # delete source
    client.remove_object(bucket, object_name)
    print(f"[OK] Moved to archive: s3://{bucket}/{object_name} -> s3://{bucket}/{dest}")
    return dest

def delete_object(bucket_name: str, object_name: str):
    """Delete a single object in MinIO."""
    client.remove_object(bucket_name, object_name)
    print(f"[OK] Deleted: s3://{bucket_name}/{object_name}")

if __name__ == "__main__":
    try:
        ensure_bucket(BUCKET)

        # --- Exemple 1 : un fichier ---
        upload_file(BUCKET, "./history.json", object_name="data/history.json")

        # --- Exemple 2 : un dossier complet ---
        #upload_directory(BUCKET, "/path/vers/mon_dossier", prefix="datasets/", overwrite=False)

        # --- Exemple bonus : URL de téléchargement signé 1h ---
        #url = client.presigned_get_object(BUCKET, "data/mon_fichier.json", expires=3600)
        #print("URL signé (1h) :", url)

    except S3Error as e:
        print("Erreur MinIO/S3:", e)
