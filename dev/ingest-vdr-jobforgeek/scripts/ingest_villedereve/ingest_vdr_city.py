import os
import time
import re
import json
import argparse
from datetime import datetime, timezone, timedelta
import asyncio
from playwright.async_api import async_playwright, TimeoutError as PWTimeout
import my_minio
import random
import urllib.request
import urllib.error


class VDRCityLoader:
    """
    Automated ingestion class for VilleDeReve municipal JSON data.
    Handles:
      - automatic browser session management via Playwright,
      - JSON capture for each available year,
      - atomic file writing and optional upload to MinIO,
      - automatic cleanup of obsolete metadata/error files.
    """

    # Const
    CHROME_UA        = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    URL_BASE         = "https://villedereve.fr/ville/"
    STATIC_HOST_HINT = "static.villedereve.fr"
    STATE_FILE       = "state_vdr.json"
    OUT_DIR          = "download_city"
    BUCKET           = "raw-villedereve"
    MINIO_NEW_CITY   = "data/new-city/"
    ARCHIVE_CITY     = "archive/city/request/"
    COMMUNE_FILE_RE  = re.compile(r"commune_(\d{4})(?:_fast)?_(\d{8})\.json$", re.IGNORECASE)

    def __init__(self, commune_id, years=None, headless=True):
        """
        Initialize the ingestion context.
        Args:
            commune_id (str): Commune identifier (e.g. '69123-lyon').
            years (list[int] | None): Optional list of years to process.
            headless (bool): Whether to run Playwright in headless mode.
        """
        self.commune_id = commune_id.strip()
        self.years = [int(y) for y in (years or [])]
        self.base_url = self.URL_BASE + self.commune_id
        self.headless = headless

    @classmethod
    def run_from_minio(cls, years=None, headless=True):
        """
        Batch runner:
          - lit data/new-city/*.txt dans MinIO,
          - pour chaque fichier, utilise le nom (sans .txt) comme commune_id,
          - lance l'ingest,
          - déplace le fichier traité vers archive/city/request/.
        """
        bucket = cls.BUCKET
        prefix = cls.MINIO_NEW_CITY
        archive_prefix = cls.ARCHIVE_CITY

        # Get txt files from new-city and archive
        txts = my_minio.list_new_city_txt(bucket, prefix)
        archived = my_minio.list_new_city_txt(bucket, archive_prefix)
        archived_basenames = {os.path.basename(a) for a in archived}

        # Clean txt files already present in archive to not process them
        duplicates_to_delete = [t for t in txts if os.path.basename(t) in archived_basenames]
        if duplicates_to_delete:
            print(f"[CLEAN] {len(duplicates_to_delete)} duplicate .txt in new-city already archived — deleting them.")
            for obj in duplicates_to_delete:
                try:
                    my_minio.delete_object(bucket, obj)
                except Exception as e:
                    print(f"[WARN] Unable to delete s3://{bucket}/{obj}: {e}")

        # Get the new list of txt file to process
        txts = my_minio.list_new_city_txt(bucket, prefix)
        pending = [t for t in txts if os.path.basename(t) not in archived_basenames]

        if not pending:
            print(f"[INFO] No .txt file found in MinIO folder {prefix}")
            return

        print(f"[INFO] Found {len(pending)} .txt file(s) to process in s3://{bucket}/{prefix}")
        ok = 0
        for obj in pending:
            basename = os.path.basename(obj)             # "69123-lyon.txt"
            commune_id = os.path.splitext(basename)[0]   # "69123-lyon"
            print(f"\n[COMMUNE] {commune_id} (from {obj})")

            try:
                inst = cls(commune_id, years=years, headless=headless)
                asyncio.run(inst.run())
                # move the trigger file to archive
                my_minio.move_to_archive(obj, bucket, archive_prefix)
                ok += 1
            except Exception as e:
                # on log l'erreur et on continue avec les autres
                print(f"[ERR] while processing {commune_id}: {e}")

        print(f"\n[SUMMARY] {ok}/{len(pending)} file(s) processed and archived.")

    def __utcnow_iso(self):
        """Return the current UTC timestamp in ISO format."""
        return datetime.now(timezone.utc).isoformat()

    def __ensure_outdir(self):
        """Ensure that the local output directory exists."""
        if not os.path.isdir(self.OUT_DIR):
            os.makedirs(self.OUT_DIR, exist_ok=True)

    def __derive_target_name(self, commune_id, url_tail):
        """
        Build the output file name based on commune ID and JSON URL.
        Example:
            'commune_2024_20240220.json' -> 'commune_69123-lyon_2024_20240220.json'
        """
        m = self.COMMUNE_FILE_RE.search(url_tail)
        if m:
            year = m.group(1)
            yyyymmdd = m.group(2)
            return f"commune_{commune_id}_{year}_{yyyymmdd}.json"
        return f"commune_{commune_id}__{url_tail}"

    async def __ensure_state(self):
        """
        Create the Playwright storage state file if it does not exist.
        This file stores cookies and localStorage data, preventing 403 errors
        and cookie consent prompts on subsequent runs.
        """
        if not os.path.exists(self.STATE_FILE):
            print("[AUTO] Create storage_state file...")
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                ctx = await browser.new_context()
                page = await ctx.new_page()
                await page.goto(self.base_url, wait_until="domcontentloaded")
                await ctx.storage_state(path=self.STATE_FILE)
                await browser.close()
            print("[OK] state_vdr.json created.")

    def __write_atomic(self, path: str, data: bytes):
        """
        Write data atomically to disk to avoid partial reads by other processes.
        1. Write to a temporary file in the same directory.
        2. Flush and sync to disk.
        3. Replace the target file atomically.
        """
        dirpath = os.path.dirname(path) or "."
        base = os.path.basename(path)
        tmp = os.path.join(
            dirpath,
            f".{base}.tmp.{os.getpid()}.{int(time.time())}.{random.randint(0, 1_000_000)}"
        )
        # 1) Write temporary file
        with open(tmp, "wb") as f:
            if data:
                f.write(data)
            f.flush()
            os.fsync(f.fileno())
        # 2) Atomic swap
        os.replace(tmp, path)

    async def __on_response(self, resp):
        """
        Playwright response handler.
        Called automatically whenever a network response occurs.
        It filters relevant JSON requests, writes them to disk,
        uploads successful ones to MinIO, and stores metadata.

        Update:
          - If status==200 and length==0, try with direct http.
          - If the body is empty, do not write JSON, do not upload un MinIO.
        """
        try:
            url = resp.url
            if not url.endswith(".json"):
                return
            if "_fast_" in url:
                return
            if self.STATIC_HOST_HINT not in url:
                return

            status = resp.status
            headers = {k.lower(): v for k, v in resp.headers.items()}
            try:
                body = await resp.body()
            except Exception:
                body = b""

            body_len = len(body or b"")
            
            tail = url.split("/")[-1].split("?")[0]
            out_name = self.__derive_target_name(self.commune_id, tail)
            out_path = os.path.join(self.OUT_DIR, out_name)

            # Atomic write for JSON
            self.__write_atomic(out_path, body or b"")

            if status == 200 and body_len == 0:
                print(f"[WARN] {tail}: status 200 but empty body from Playwright — trying HTTP fallback...")
                try:
                    # Fallback HTTP "curl-like" to get the content
                    with urllib.request.urlopen(url, timeout=30) as r:
                        fb_body = r.read()
                    fb_len = len(fb_body or b"")
                    if fb_len > 0:
                        print(f"[FALLBACK] {tail}: downloaded {fb_len} bytes via HTTP.")
                        body = fb_body
                        body_len = fb_len
                    else:
                        print(f"[ERR] {tail}: HTTP fallback also returned empty body.")
                except Exception as e:
                    print(f"[ERR] {tail}: HTTP fallback failed: {e}")

            minio_status = "No file to send to minio."

            if status == 200:
                if body_len > 0:
                    # Save file
                    self.__write_atomic(out_path, body)
                    print(f"[SAVE] {status} {tail} -> {out_name}")
                    # Push file to minio
                    try:
                        my_minio.upload_file(
                            self.BUCKET,
                            f"./download_city/{out_name}",
                            object_name=f"data/city/{out_name}"
                        )
                        minio_status = "File uploaded to minio."
                    except Exception as e:
                        print(f"[ERR] Error during upload to minio: {e}")
                        minio_status = "Upload failed."
                else:
                    # Still nothing even after fallback -> log a warning.
                    print(f"[WARN] {tail}: status 200 but body is empty — no JSON saved, no upload.")

            else:
                # status != 200 : store error.
                self.__write_atomic(out_path, body or b"")
                if body and len(body) < 1024 * 1024:
                    self.__write_atomic(out_path + ".err", body)
                print(f"[ERR]  {status} {tail} -> {out_name} (.err)")

            meta_obj = {
                "label": "auto",
                "url": url,
                "status": status,
                "saved_at": self.__utcnow_iso(),
                "content_type": headers.get("content-type", ""),
                "file": out_name,
                "minio": minio_status,
                "body_len": body_len,
            }

            meta_bytes = json.dumps(meta_obj, ensure_ascii=False, indent=2).encode("utf-8")
            self.__write_atomic(out_path + ".meta", meta_bytes)

        except Exception as e:
            print(f"[ERR] on_response: {e}")

    async def run(self):
        """
        Main execution routine.
        - Prepares directories and browser session.
        - Detects available years from the page if none provided.
        - Iterates over each year and triggers JSON downloads.
        - Handles file writing, metadata, and optional MinIO uploads.
        - Cleans up .meta and .err files older than 7 days.
        """
        self.__ensure_outdir()

        # Est-ce qu'on a déjà un storage_state ?
        state_exists = os.path.exists(self.STATE_FILE)

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=self.headless)

            ctx_kwargs = {
                "user_agent": self.CHROME_UA,
                "locale": "fr-FR",
                "ignore_https_errors": True,
                "extra_http_headers": {
                    "Accept": "*/*",
                    "Accept-Language": "fr-FR,fr;q=0.9",
                    "Referer": self.base_url,
                    "Origin": "https://villedereve.fr",
                    "Upgrade-Insecure-Requests": "1",
                },
            }

            # On n’utilise storage_state que s’il existe déjà
            if state_exists:
                ctx_kwargs["storage_state"] = self.STATE_FILE

            ctx = await browser.new_context(**ctx_kwargs)
            page = await ctx.new_page()

            # Handler async pour les réponses
            page.on(
                "response",
                lambda r: asyncio.create_task(self.__on_response(r))
            )

            await page.goto(self.base_url, wait_until="domcontentloaded", timeout=60000)

            # Si on n’avait pas encore de state_vdr.json, on le crée maintenant
            if not state_exists:
                print("[AUTO] Create storage_state file...")
                await ctx.storage_state(path=self.STATE_FILE)
                print("[OK] state_vdr.json created.")

            # --- À partir d'ici, ton code existant reste inchangé ---

            if not self.years:
                try:
                    opts = await page.eval_on_selector_all(
                        "select.year option",
                        "opts => opts.map(o => (o.value || o.textContent || '').trim())"
                    )
                    years = sorted(
                        {int(m.group(1)) for o in opts if (m := re.search(r'(20\\d{2})', o))}
                    )
                    self.years = years or [2022, 2023, 2024, 2025, 2026]
                    print(f"[AUTO] Detected Year(s) : {self.years}")
                except Exception as e:
                    print(f"[WARN] Year detection failed : {e}")
                    self.years = [2022, 2023, 2024, 2025, 2026]

            for y in self.years:
                print(f"[YEAR] {y}")
                try:
                    await page.select_option("select.year", str(y))
                    await page.dispatch_event("select.year", "change")
                    await page.wait_for_event(
                        "response",
                        predicate=lambda r: (
                            r.url.endswith(".json")
                            and "_fast_" not in r.url
                            and r.status == 200
                        ),
                        timeout=25000
                    )
                except Exception as e:
                    print(f"[WARN] {y}: {e}")

            cutoff = datetime.now() - timedelta(days=7)
            removed = 0
            try:
                for name in os.listdir(self.OUT_DIR):
                    if name.endswith(".meta") or name.endswith(".err"):
                        path = os.path.join(self.OUT_DIR, name)
                        try:
                            mtime = datetime.fromtimestamp(os.stat(path).st_mtime)
                            if mtime < cutoff:
                                os.remove(path)
                                removed += 1
                        except Exception:
                            pass
                if removed:
                    print(f"[CLEANUP] {removed} files .meta/.err deleted (>7days).")
            except FileNotFoundError:
                pass

            await ctx.close()
            await browser.close()


def main():
    p = argparse.ArgumentParser(description="Ingest VilleDeReve commune JSON")
    # Positional becomes optional to allow batch mode
    p.add_argument("commune_id", nargs="?", help="e.g. 69123-lyon")
    p.add_argument("--years", nargs="*", help="Force specific years (e.g. 2024 2025)")
    p.add_argument("--headed", action="store_true", help="Run with visible browser")
    p.add_argument(
        "--from-minio",
        action="store_true",
        help="Batch: read commune IDs from MinIO (raw-villedereve/data/new-city/*.txt)"
    )
    a = p.parse_args()

    if a.from_minio or not a.commune_id:
        VDRCityLoader.run_from_minio(
            years=a.years,
            headless=not a.headed
        )
    else:
        loader = VDRCityLoader(a.commune_id, years=a.years, headless=not a.headed)
        asyncio.run(loader.run())


if __name__ == "__main__":
    main()
