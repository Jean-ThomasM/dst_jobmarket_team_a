import os
import mimetypes
from minio import Minio
from minio.commonconfig import CopySource
from minio.error import S3Error
import re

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

def load_file(bucket_name: str, object_path: str):
   """ Return the file content present in the specified bucket.
   """
   result = ""
   try:
      # Streaming read of the file content
      with client.get_object(bucket_name, object_path) as resp:
         data_bytes = resp.read()          # b'...'
         result     = data_bytes.decode("utf-8")   # For texte/JSON file

   except S3Error as e:
      print(f"[MinIO] Erreur S3: {e}")

   return result

def get_bucket_files_list(bucket_name: str):
   """ Return the list of all files present in the specified bucket with their 
   informations (name, size, last modified date, and etag)
   """
   result = []
   try:
      # recursive=True to parse all folders and sub-folders
      for obj in client.list_objects(bucket_name, recursive=True):
         result.append({"name": obj.object_name, "size": obj.size, "last_modified": obj.last_modified, "ETag": obj.etag})
   except S3Error as e:
      print("Erreur MinIO:", e)

   return result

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

def move_to_archive(bucket_name : str, object_path: str) -> bool:
   """ Move a file of the specified bucket from the data folder to archive
   folder.
   """
   res = False

   # Insure that the object_path comes from data folder
   x = re.search(r"^(data/)(.*)", object_path)
   if (x != None and len(x.groups()) == 2):
      try:
         # Copy object_path to archive folder)
         client.copy_object(
            bucket_name,
            f"archive/{x[2]}",
            CopySource(bucket_name, object_path)
         )
         # Delete object_path
         client.remove_object(bucket_name, object_path)

         res = True

      except S3Error as e:
         print("Erreur MinIO:", e)

   return res

def move_to_data(bucket_name : str, object_path: str) -> bool:
   """ Move a file of the specified bucket from the archive folder to data
   folder.
   """
   res = False

   # Insure that the object_path comes from data folder
   x = re.search(r"^(archive/)(.*)", object_path)
   if (x != None and len(x.groups()) == 2):
      try:
         # Copy object_path to archive folder)
         client.copy_object(
            bucket_name,
            f"data/{x[2]}",
            CopySource(bucket_name, object_path)
         )
         # Delete object_path
         client.remove_object(bucket_name, object_path)

         res = True

      except S3Error as e:
         print("Erreur MinIO:", e)

   return res

