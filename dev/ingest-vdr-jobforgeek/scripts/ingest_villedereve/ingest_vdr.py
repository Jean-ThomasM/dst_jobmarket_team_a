import os
import re
import sys
import time
import json
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urldefrag, urlparse
from playwright.sync_api import sync_playwright
import my_minio

class VDR_GlobalLoader:
   # Const
   DEFAULT_UA = (
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/120.0.0.0 Safari/537.36"
   )
   DOWNLOAD_DIR  = "./download"
   HISTORY_FILE  = './history.json'
   URL_OPEN_DATA = 'https://villedereve.fr/open-data-donnees-libres-sur-les-communes'
   BUCKET        = "raw-villedereve"

   def __init__(self, verbose = False):
      self.verbose = verbose
      self.user_agent = self.DEFAULT_UA
      self.history = self.__load_history()
      if not os.path.exists(self.DOWNLOAD_DIR):
         os.makedirs(self.DOWNLOAD_DIR)

   def run(self):
      """
      Main function for this object.
      It opens the open data page of villedereve and extract all links present in the page.
      """
      html = self.__get_page_content(self.URL_OPEN_DATA)
      links = self.__extract_hrefs_by_link_text(html)
      if self.verbose:
         print(links)
      self.__download_if_needed(links)
      self.__write_history_atomic({ "version" : 1, "items" : self.history })

   def __get_filename_from_url(self, url: str):
      """ Extract file name from URL. """
      parsed = urlparse(url)
      return os.path.basename(parsed.path)

   def __load_history(self) -> dict:
      """
      Load history.json content file if the file exists
      """
      if os.path.exists(self.HISTORY_FILE):
         try:
            history = json.loads(open(self.HISTORY_FILE, "r", encoding="utf-8").read())
            if (self.verbose):
               print("history = ", history)
         except Exception as err:
            history = {"version": 1, "items": {}}
      else:
         history = {"version": 1, "items": {}}
      return history.get("items", {})

   def __write_history_atomic(self, new_history: str):
      """
      Write history file content on disk
      """
      # Ensure that path to HISTORY_FILE exists
      dirpath = os.path.dirname(self.HISTORY_FILE)
      if dirpath and not os.path.exists(dirpath):
         os.makedirs(dirpath, exist_ok=True)

      tmp_path = self.HISTORY_FILE + ".tmp"

      # Write + flush + fsync to ensure persistence on disk
      with open(tmp_path, "w", encoding="utf-8") as f:
         f.write(json.dumps(new_history, ensure_ascii=False, indent=2))
         f.flush()
         os.fsync(f.fileno())

      # Atomic replacement
      os.replace(tmp_path, self.HISTORY_FILE)

   def __http_session(self) -> requests.Session:
      """
      Create and return a requests session.
      """
      s = requests.Session()
      s.headers.update({
         "User-Agent": self.user_agent,
         "Accept": "*/*",
         "Accept-Encoding": "gzip, deflate, br",
         "Connection": "keep-alive",
      })
      return s

   def __get_etag(self, url: str, timeout: int = 10, allow_get_fallback: bool = True):
      """
      Get metadata information (etag, last_modified, status, content_length) as a dict for the specified URL
      - First try (light one) is based on HEAD request.
      - If no ETag present, send a partial GET (Range: bytes=0-0) to minimize the download.
      """
      ses = self.__http_session()
      meta = {"url" : url, "etag": None, "last_modified": None, "status": None, "content_length": None, "error": None}

      try:
         # Plan A: try to get meta with HEAD
         r = ses.head(url, allow_redirects=True, timeout=timeout)
         meta["status"] = r.status_code
         meta["etag"] = r.headers.get("ETag")
         meta["last_modified"] = r.headers.get("Last-Modified")
         cl = r.headers.get("Content-Length")
         meta["content_length"] = int(cl) if (cl and cl.isdigit()) else None

         # Plan B: HEAD not allowed or no ETag returned, try to get size
         if not meta["etag"] and allow_get_fallback:
               r2 = ses.get(
                  url,
                  headers={"Range": "bytes=0-0"},
                  stream=True,
                  allow_redirects=True,
                  timeout=timeout,
               )
               meta["status"] = r2.status_code
               meta["etag"] = r2.headers.get("ETag") or meta["etag"]
               meta["last_modified"] = r2.headers.get("Last-Modified") or meta["last_modified"]
               cl = r2.headers.get("Content-Length") or r2.headers.get("Content-Range")
               # Content-Range: bytes 0-0/12345 -> extract full size if possible
               if cl and "/" in cl:
                  total = cl.split("/", 1)[-1]
                  meta["content_length"] = int(total) if total.isdigit() else meta["content_length"]

      except Exception as e:
         meta["error"] = str(e)

      return meta

   def __download_if_needed(self, urls: list[str], timeout: int=10000):
      """
      Download the files specified in the list if it's needed: 
      - if it's a new file
      - if something has changed (ETag, file size, last modified)
      """
      # Foreach URL in the list
      for u in urls:
         # Retrieve all file info (ETag, Last Modified, Size) of the link
         meta = self.__get_etag(u, timeout=timeout)

         downloaded = False
         if self.__need_download(u, meta):
            if (self.verbose):
               print( f"Something change for {u}: download it." )

            # Download the file
            ok, err = self.__download_atomic(u)
            downloaded = ok
            if not ok:
               if self.verbose:
                  print( f"Error during download: {err}")
               meta["error"] = (meta.get("error") or "") + f" | download: {err}"
         
         if downloaded or self.__need_upload(u):
            # Push file to minio
            name = self.__get_filename_from_url(u)
            try:
               my_minio.upload_file(self.BUCKET, f"./download/{name}", object_name=f"data/{name}")
               meta["uploaded"] = "Success"
            except Exception as e:
               print( f"Error during upload to minio: {e}")
               meta["uploaded"] = "Failed"
         
         self.__update_history_entry(u, meta, downloaded)

   def __need_download(self, url:str, meta: dict) -> bool:
      """Check if the file (from the url) needs to be downloaded."""
      previous = self.history.get(url)

      if (self.verbose):
         new = "New"
         old = "Old"
         new_tag = meta.get("etag")
         old_tag = previous.get("etag", "") if previous else ""
         new_lm = meta.get("last_modified", "")
         old_lm = previous.get("last_modified", "") if previous else ""
         new_len = meta.get("content_length", "")
         old_len = previous.get("content_length", "") if previous else ""
         print("")
         print(url)
         print("+========================================+========================================+")
         print(f"|{new:^40}|{old:^40}|")
         print("+========================================+========================================+")
         print(f"|{new_tag:<40}|{old_tag:<40}|")
         print("+----------------------------------------+----------------------------------------+")
         print(f"|{new_lm:<40}|{old_lm:<40}|")
         print("+----------------------------------------+----------------------------------------+")
         print(f"|{new_len:<40}|{old_len:<40}|")
         print("+----------------------------------------+----------------------------------------+")

      if previous is None:
         # New URL
         return True
      
      if (meta.get("etag") and previous.get("etag") != meta.get("etag")):
         # ETag change
         return True 
      
      if (meta.get("last_modified") and previous.get("last_modified") != meta.get("last_modified")):
         # Last Modified change
         return True

      prev_len = previous.get("content_length")
      curr_len = meta.get("content_length")
      if (prev_len is not None and curr_len is not None) and (prev_len != curr_len):
         # Size change
         return True
      
      # Nothing change
      return False

   def __need_upload(self, url:str) -> bool:
      """Check if the file (from the url) needs to be uploaded."""
      previous = self.history.get(url)

      if previous is None:
         # New URL
         return True
      
      if ((previous.get("uploaded") is None) or (previous.get("uploaded") != "Success")):
         # Need to upload 
         return True 

      # Nothing change
      return False

   def __get_page_content(self, url: str, wait_selector: str = None, timeout: int = 20000) -> str:
      """
      Open the web page with Chromium headless, run the JS and return the complete HTML.
      
      Args:
         url (str): URL that must be loaded.
         wait_selector (str, optional): Wait for a specific CSS selector (ex: "#app" ou ".loaded").
         timeout (int, optional): Timeout in ms (défaut = 10000).
      
      Returns:
         str: The complete HTML complet given after JS execution.
      """
      with sync_playwright() as p:
         browser = p.chromium.launch(headless=True)
         page = browser.new_page()
         page.goto(url, wait_until="domcontentloaded", timeout=timeout)

         # Let initial JS run
         page.wait_for_load_state("networkidle", timeout=timeout)

         # Scroll down a bit in case content lazy-loads
         page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
         page.wait_for_timeout(500)

         # attend un élément spécifique si demandé
         if wait_selector:
            page.wait_for_selector(wait_selector, timeout=timeout)

         # Ensure the links exist *and* have hrefs
         page.wait_for_function("""
            () => Array.from(document.querySelectorAll('a'))
                  .filter(a => a.textContent.trim() === 'Avec polygone json (.json)' && a.getAttribute('href')) 
                  .length > 0
         """, timeout=timeout)

         html = page.content()  # le HTML complet rendu
         browser.close()
         return html

   def __extract_hrefs_by_link_text(self, html):
      """Extract from HTML links based on their text 'Avec polygone json (.json)' 
      """
      soup = BeautifulSoup(html, "html.parser")

      l = []
      for a in soup.find_all("a", href=True):
         txt = a.get_text(separator=" ", strip=True)
         txt = " ".join((txt or "").split())
         if (txt == "Avec polygone json (.json)"):
            l.append(a.get("href").strip())

      return sorted(l)

   def __update_history_entry(self, url: str, meta: dict, downloaded : bool) -> None:
      """Update url history information"""
      now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
      prev = self.history.get(url, {})
      entry = {
         "first_seen": prev.get("first_seen", now),
         "last_seen": now,
         "etag": meta.get("etag"),
         "last_modified": meta.get("last_modified"),
         "content_length": meta.get("content_length"),
         "status": meta.get("status"),
         "last_download": now if downloaded else prev.get("last_download"),
         "error": meta.get("error"),
         "uploaded": meta.get("uploaded"),
      }
      self.history[url] = entry

   def __download_atomic(self, url: str):
      # Get file name
      name = self.__get_filename_from_url(url)
      tmp_file = f"{self.DOWNLOAD_DIR}/{name}.tmp"
      ses = self.__http_session()
      try:
         with ses.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(tmp_file, "wb") as f:
               for chunk in r.iter_content(131072):
                  if chunk:
                     f.write(chunk)
            with open(tmp_file, "rb") as f:
               os.fsync(f.fileno())
            os.replace(tmp_file, f"{self.DOWNLOAD_DIR}/{name}")
         return True, None
      except Exception as e:
         try:
            if os.path.exists(tmp_file):
               os.remove(tmp_file)
         except Exception:
            pass
         return False, str(e)

vdr = VDR_GlobalLoader(verbose = True)
vdr.run()


