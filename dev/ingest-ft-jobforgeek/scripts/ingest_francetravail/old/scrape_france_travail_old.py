from __future__ import annotations

from dotenv import load_dotenv
import os
import json
import time
import requests
from datetime import datetime
from zoneinfo import ZoneInfo
import logging
from logging import Handler
from dataclasses import dataclass
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import deque
import threading
import pandas as pd
import io
import re
import unicodedata

from minio import Minio
from minio.error import S3Error

from connect_minio import MinioLink as minio_link


# =============================================================================
# Rate limiter global (≤ max_rps, simple et thread-safe)
# =============================================================================
class RateLimiter:
    def __init__(self, max_rps: int = 10, window_s: float = 1.0):
        self.max_rps = max_rps
        self.window = window_s
        self._events = deque()  # timestamps des derniers envois
        self._lock = threading.Lock()

    def acquire(self):
        # bloque tant qu'on a déjà max_rps appels dans la fenêtre glissante
        while True:
            now = time.time()
            with self._lock:
                # purge anciens timestamps hors fenêtre
                while self._events and now - self._events[0] >= self.window:
                    self._events.popleft()

                if len(self._events) < self.max_rps:
                    self._events.append(now)
                    return  # slot réservé, on peut appeler l'API

                # sinon, attendre juste ce qu'il faut (jusqu’à la fin de fenêtre)
                wait = self.window - (now - self._events[0])
            # petit sleep (limite le spin)
            time.sleep(max(wait, 0.005))


# =============================================================================
# Logging (console + mémoire => push MinIO)
# =============================================================================
class InMemoryListHandler(Handler):
    def __init__(self, target_list: list[str], formatter: logging.Formatter):
        super().__init__()
        self._target = target_list
        self.setFormatter(formatter)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._target.append(self.format(record))
        except Exception:
            pass


def setup_logger(level_str: str, log_buffer: list[str]) -> logging.Logger:
    level = getattr(logging, level_str.upper(), logging.INFO)
    logger = logging.getLogger("ingest_ft")
    logger.setLevel(level)
    logger.propagate = False
    logger.handlers.clear()

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    memh = InMemoryListHandler(log_buffer, fmt)
    logger.addHandler(memh)
    return logger


# =============================================================================
# Stats
# =============================================================================
class rapport_scraping:
    def __init__(self):
        self.start_time = None
        self.stop_time = None
        self.total_time = 0
        self.raw_codes = {}
        self.error_codes = {}
        self.final_success = 0
        self.final_partial = 0
        self.final_error = 0
        self._lock = threading.Lock()

    def get_start_time(self):
        self.start_time = time.time()

    def get_stop_time(self):
        self.stop_time = time.time()

    def get_total_time(self):
        self.total_time = round(self.stop_time - self.start_time, 2)

    def add_raw_code(self, code):
        with self._lock:
            self.raw_codes[code] = self.raw_codes.get(code, 0) + 1

    def add_error_code(self, code):
        with self._lock:
            self.error_codes[code] = self.error_codes.get(code, 0) + 1

    def add_final_success(self):
        with self._lock:
            self.final_success += 1

    def add_final_partial(self):
        with self._lock:
            self.final_partial += 1

    def add_final_error(self):
        with self._lock:
            self.final_error += 1


def update_counters_finals(response: requests.Response, context: str) -> None:
    if response.status_code in [200, 204]:
        scrape_ft.add_final_success()
    elif response.status_code == 206 and context == "city":
        scrape_ft.add_final_partial()
    elif response.status_code == 206 and context == "dept":
        return
    else:
        scrape_ft.add_final_error()
        scrape_ft.add_error_code(response.status_code)


# =============================================================================
# Config
# =============================================================================
@dataclass
class Config:
    # FT
    client_id: str
    client_secret: str
    scope: str
    token_url: str
    base_url: str
    api_code: str
    api_version: str
    resource: str
    max_retry: int
    log_level: str

    # MinIO
    minio_service: str
    minio_port: int
    minio_access_key: str
    minio_secret_key: str
    bucket_raw: str
    bucket_log: str
    minio_use_tls: bool

    # Filtres / test
    test_mode: bool
    test_rome: str
    rome_filter: str
    dept_filter: str

    # Parallélisme / débit
    workers: int
    max_rps: int

    @property
    def request_url(self) -> str:
        return f"{self.base_url}/{self.api_code}/{self.api_version}/{self.resource}"

    @staticmethod
    def from_env() -> "Config":
        client_id = os.getenv("FT_CLIENT_ID")
        client_secret = os.getenv("FT_CLIENT_SECRET")

        # MinIO: priorité à MINIO_ENDPOINT (host:port) si défini, sinon SERVICE + PORT
        endpoint = os.getenv("MINIO_ENDPOINT")
        if endpoint:
            if ":" in endpoint:
                host, _, port = endpoint.partition(":")
                minio_service = host
                try:
                    minio_port = int(port)
                except ValueError:
                    minio_port = 9000
            else:
                minio_service = endpoint
                minio_port = int(os.getenv("MINIO_PORT", "9000"))
        else:
            minio_service = os.getenv("MINIO_SERVICE", "service-minio")
            minio_port = int(os.getenv("MINIO_PORT", "9000"))

        return Config(
            client_id=client_id,
            client_secret=client_secret,
            scope=os.getenv("SCOPE_API_FT_EMPLOI", ""),
            token_url=os.getenv("TOKEN_URL", ""),
            base_url=os.getenv("BASE_URL", ""),
            api_code=os.getenv("API_CODE", ""),
            api_version=os.getenv("API_VERSION", ""),
            resource=os.getenv("RESOURCE", ""),
            max_retry=int(os.getenv("API_FT_MAX_RETRY", "2")),
            log_level=os.getenv("FT_REQUEST_LOG_LEVEL", "INFO"),

            minio_service=minio_service,
            minio_port=minio_port,
            # creds: on prend ACCESS_KEY/SECRET si fournis, sinon root
            minio_access_key=os.getenv("MINIO_ACCESS_KEY") or os.getenv("MINIO_ROOT_USER", "minio"),
            minio_secret_key=os.getenv("MINIO_SECRET_KEY") or os.getenv("MINIO_ROOT_PASSWORD", "MinioPassword123"),
            bucket_raw=os.getenv("MINIO_BUCKET_RAW", "raw-francetravail"),
            bucket_log=os.getenv("MINIO_BUCKET_LOG", "logs-francetravail"),
            minio_use_tls=(os.getenv("MINIO_USE_TLS", "false").lower() == "true"),

            test_mode=(os.getenv("FT_TEST_MODE") or "0").strip() == "1",
            test_rome=(os.getenv("FT_TEST_ROME") or "").strip(),
            rome_filter=(os.getenv("FT_ROME_FILTER") or "").strip(),
            dept_filter=(os.getenv("FT_DEPARTEMENTS") or "").strip(),

            workers=int(os.getenv("FT_WORKERS", "4")),
            max_rps=int(os.getenv("FT_MAX_RPS", "10")),
        )


# =============================================================================
# Client FT (utilise RateLimiter)
# =============================================================================
class FTClient:
    def __init__(self, cfg: Config, logger: logging.Logger, limiter: RateLimiter):
        self.cfg = cfg
        self.log = logger
        self.session = requests.Session()
        # Keep-alive + connection pool to reuse TCP sockets (minimal, safe)
        from requests.adapters import HTTPAdapter
        pool = max(8, cfg.workers * 4)
        adapter = HTTPAdapter(pool_connections=pool, pool_maxsize=pool)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        self.session.headers.update({"Connection": "keep-alive"})
        self.access_token: str | None = None
        self.limiter = limiter

    def get_token(self) -> str | None:
        data = {
            "grant_type": "client_credentials",
            "client_id": self.cfg.client_id,
            "client_secret": self.cfg.client_secret,
            "scope": self.cfg.scope,
        }
        attempts = 0
        max_retry = 3
        while attempts < max_retry:
            try:
                self.log.debug("Auth: requesting token")
                # pas de rate-limit pour le token (rare), mais on pourrait l'ajouter si besoin
                resp = self.session.post(self.cfg.token_url, data=data, timeout=10)
            except requests.exceptions.RequestException as e:
                err = type(e).__name__
                self.log.warning(f"Auth: token request failed ({err}) attempt {attempts+1}/{max_retry}")
                scrape_ft.add_raw_code(err)
                attempts += 1
                time.sleep(0.5 * attempts)
                continue
            if resp.status_code == 200:
                self.access_token = resp.json().get("access_token")
                self.log.info("Auth: token obtained")
                return self.access_token
            attempts += 1
            self.log.warning(f"Auth: HTTP {resp.status_code} while getting token (attempt {attempts}/{max_retry})")
            time.sleep(0.5 * attempts)

        self.log.error("Auth: failed to obtain token after retries")
        scrape_ft.add_final_error()
        scrape_ft.add_error_code("TokenFail")
        return None

    def get(self, params: dict, context: str) -> requests.Response | None:
        attempts = 0
        attempts_429 = 0
        while True:
            headers = {"Authorization": f"Bearer {self.access_token}", "Accept": "application/json"}
            self.log.debug(f"GET {self.cfg.request_url} | context={context} | params={params}")
            # Limitation globale (≤ max_rps)
            self.limiter.acquire()
            try:
                response = self.session.get(self.cfg.request_url, headers=headers, params=params, timeout=5)
            except requests.exceptions.Timeout:
                err = "Timeout"
                self.log.warning(f"GET timeout (attempt {attempts+1}/{self.cfg.max_retry}) | context={context} | params={params}")
                scrape_ft.add_raw_code(err)
                attempts += 1
                if attempts >= self.cfg.max_retry:
                    self.log.error("Abandon after repeated timeouts")
                    scrape_ft.add_final_error()
                    scrape_ft.add_error_code(err)
                    return None
                time.sleep(0.5)
                continue
            except requests.exceptions.RequestException as e:
                err = type(e).__name__
                self.log.error(f"Network error {err} | context={context} | params={params}")
                scrape_ft.add_raw_code(err)
                scrape_ft.add_final_error()
                scrape_ft.add_error_code(err)
                return None

            scrape_ft.add_raw_code(response.status_code)
            code = response.status_code

            if code in (200, 204, 206):
                if code == 206 and context == "dept":
                    self.log.warning(f"HTTP 206 at dept level -> will subdivide | params={params}")
                elif code == 206 and context == "city":
                    self.log.info(f"HTTP 206 at city level (partial) | params={params}")
                else:
                    self.log.info(f"HTTP {code} OK | params={params}")
                update_counters_finals(response, context)
                time.sleep(0.1)  # EXIGENCE: 0.1 s après chaque requête réussie
                return response

            if code == 429:
                attempts_429 += 1
                max_429 = 10
                if attempts_429 >= max_429:
                    self.log.error(f"HTTP 429 repeated (≥{max_429}) -> giving up | params={params}")
                    update_counters_finals(response, context)
                    return response
                wait_time = 2 * attempts_429
                self.log.warning(f"HTTP 429 Too Many Requests -> waiting {wait_time}s (attempt {attempts_429}/{max_429})")
                time.sleep(wait_time)
                continue

            if code == 401:
                if attempts >= self.cfg.max_retry:
                    self.log.error(f"HTTP 401 repeated (≥{self.cfg.max_retry}) -> giving up | params={params}")
                    update_counters_finals(response, context)
                    return response
                self.log.warning("HTTP 401 Unauthorized -> refreshing token")
                if not self.get_token():
                    self.log.error("Token refresh failed -> giving up")
                    update_counters_finals(response, context)
                    return response
                attempts += 1
                time.sleep(0.1)
                continue

            if 500 <= code < 600:
                attempts += 1
                if attempts >= self.cfg.max_retry:
                    self.log.error(f"HTTP {code} server errors repeated (≥{self.cfg.max_retry}) -> giving up | params={params}")
                    update_counters_finals(response, context)
                    return response
                self.log.warning(f"HTTP {code} server error -> retry (attempt {attempts}/{self.cfg.max_retry})")
                time.sleep(0.5)
                continue

            self.log.error(f"HTTP {code} client error -> giving up | params={params}")
            update_counters_finals(response, context)
            return response


# =============================================================================
# Chargement données statiques
# =============================================================================
# On remonte à la racine du projet ingest (dev/ingest-ft-jobforgeek ou /app)
# puis on pointe vers le dossier `datas_for_request_ft` qui y est situé.
DATA_DIR = Path(__file__).resolve().parent.parent.parent / "datas_for_request_ft"

def load_rome_codes() -> list[str]:
    rome_path = DATA_DIR / "code_rome_24M06.xlsx"
    # Met à jour le nom de l’onglet si tu l’as aussi renommé
    df = pd.read_excel(rome_path, sheet_name="Arbo Principale 24-06-2024")
    cols = df.columns[:3]
    df_clean = df[
        df[cols[0]].astype(str).str.strip().ne("")
        & df[cols[1]].astype(str).str.strip().ne("")
        & df[cols[2]].astype(str).str.strip().ne("")
        & df[cols[0]].notna()
        & df[cols[1]].notna()
        & df[cols[2]].notna()
    ]
    df_clean = df_clean[df.columns[:3]]
    df_clean["rome_complet"] = (
        df_clean[df_clean.columns[0]].astype(str)
        + df_clean[df_clean.columns[1]].astype(str)
        + df_clean[df_clean.columns[2]].astype(str)
    )
    romes = df_clean[df_clean.columns[3]].tolist()
    return list(set(romes))

def load_departements() -> list[str]:
    dept_path = DATA_DIR / "departements-france.csv"
    df_dept = pd.read_csv(dept_path)
    return df_dept[df_dept.columns[0]].astype(str).tolist()

def load_villes() -> dict[str, list[str]]:
    cities_path = DATA_DIR / "cities_france.csv"
    df_cities = pd.read_csv(cities_path)
    df_cities_clean = df_cities[["insee_code", "department_number"]]
    return df_cities_clean.groupby("department_number")["insee_code"].apply(list).to_dict()


def _slugify_city_label(label: str) -> str:
    """
    Transforme un libellé de ville France Travail du type
    \"06 - VALBONNE\" en slug \"valbonne\" compatible avec VilleDeReve.
    """
    # On enlève le préfixe \"XX - \"
    parts = label.split(" - ", 1)
    name = parts[1] if len(parts) == 2 else label
    name = name.strip()

    # Normalisation unicode -> ASCII
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = name.lower()

    # On remplace tout ce qui n'est pas alphanumérique par des tirets
    name = re.sub(r"[^a-z0-9]+", "-", name)
    name = name.strip("-")
    return name


# =============================================================================
# Sauvegarde MinIO (préfixée par run_id côté MinioLink)
# =============================================================================
def save_response_json(minio_client: minio_link, data: dict, rome: str, dept: str, city: str | None = None) -> None:
    if city:
        fname = f"offres_{rome}_{dept}_{city}.json"
    else:
        fname = f"offres_{rome}_{dept}.json"
    minio_client.send_data_bucket(data, fname)
    log.info(f"Enregistré: {fname}")


# =============================================================================
# Workers
# =============================================================================
def worker_dept(ft: FTClient, minio_raw: minio_link, rome: str, dept: str, cities_map: dict[str, list[str]], executor: ThreadPoolExecutor):
    params = {"codeROME": rome, "departement": dept}
    response = ft.get(params, context="dept")
    if response is None:
        log.error(f"Echec réseau/timeout pour {rome}/{dept}")
        return

    if response.status_code == 200:
        save_response_json(minio_raw, response.json(), rome, dept)
    elif response.status_code == 206:
        log.warning(f"HTTP 206: trop de résultats pour {rome}/{dept} -> subdivision communes")
        # on crée des tâches "city"
        for city in cities_map.get(dept, []):
            executor.submit(worker_city, ft, minio_raw, rome, dept, city)
    elif response.status_code == 204:
        log.info(f"HTTP 204: pas de contenu pour {rome}/{dept}")


def worker_city(ft: FTClient, minio_raw: minio_link, rome: str, dept: str, city: str):
    params = {"codeROME": rome, "commune": city, "distance": "0"}
    response = ft.get(params, context="city")
    if response is None:
        log.error(f"Echec réseau/timeout pour {rome}/{dept}/{city}")
        return

    if response.status_code == 200:
        save_response_json(minio_raw, response.json(), rome, dept, city)
    elif response.status_code == 206:
        # on garde simple (pas de subdivision supplémentaire)
        pass
    elif response.status_code == 204:
        log.info(f"HTTP 204: pas de contenu pour {rome}/{dept}/{city}")

# =============================================================================
# Post-traitement : génération des triggers VilleDeReve dans MinIO
# =============================================================================
def generate_vdr_city_triggers_from_raw(minio_raw: minio_link, run_id: str) -> None:
    """
    Parcourt les fichiers du bucket RAW France Travail pour un run donné
    et crée, dans le bucket raw-villedereve, des petits fichiers de trigger
    au format \"data/new-city/<codeinsee>-<ville>.txt\" pour chaque ville
    trouvée dans les offres (lieuTravail.commune / lieuTravail.libelle).
    """
    bucket_vdr = "raw-villedereve"
    prefix_run = f"{run_id}__"

    try:
        vdr_client = Minio(
            f"{cfg.minio_service}:{cfg.minio_port}",
            access_key=cfg.minio_access_key,
            secret_key=cfg.minio_secret_key,
            secure=cfg.minio_use_tls,
        )
    except Exception as e:
        log.error(f"Echec initialisation client MinIO pour VilleDeReve: {e}")
        return

    try:
        if not vdr_client.bucket_exists(bucket_vdr):
            vdr_client.make_bucket(bucket_vdr)
    except S3Error as e:
        log.error(f"Echec accès/creation bucket {bucket_vdr} : {e}")
        return

    commune_ids: set[str] = set()

    # Parcours des fichiers RAW du run courant
    try:
        for obj_name in minio_raw.list_objects_bucket(prefix=prefix_run):
            try:
                data = minio_raw.get_data_bucket(obj_name)
            except Exception as e:
                log.warning(f"Impossible de lire l'objet {obj_name} depuis RAW: {e}")
                continue

            if not isinstance(data, dict):
                continue

            offres = data.get("resultats") or []
            if not isinstance(offres, list):
                continue

            for offre in offres:
                lieu = offre.get("lieuTravail") or {}
                code_insee = (lieu.get("commune") or "").strip()
                libelle = (lieu.get("libelle") or "").strip()
                if not code_insee or not libelle:
                    continue

                slug = _slugify_city_label(libelle)
                if not slug:
                    continue

                commune_id = f"{code_insee}-{slug}"
                commune_ids.add(commune_id)
    except Exception as e:
        log.error(f"Echec lors de l'analyse des fichiers RAW pour VilleDeReve: {e}")
        return

    if not commune_ids:
        log.info("Aucune ville détectée dans les fichiers RAW pour générer des triggers VilleDeReve.")
        return

    created = 0
    for commune_id in sorted(commune_ids):
        object_name = f"data/new-city/{commune_id}.txt"

        # Ne pas recréer si déjà présent
        try:
            vdr_client.stat_object(bucket_vdr, object_name)
            continue
        except S3Error:
            # pas présent -> on crée
            pass

        payload = (commune_id + "\n").encode("utf-8")
        buf = io.BytesIO(payload)
        try:
            vdr_client.put_object(
                bucket_name=bucket_vdr,
                object_name=object_name,
                data=buf,
                length=len(payload),
                content_type="text/plain; charset=utf-8",
            )
            created += 1
        except Exception as e:
            log.warning(f"Echec création trigger VilleDeReve {object_name}: {e}")

    log.info(f"Triggers VilleDeReve créés dans MinIO: {created} fichier(s) dans {bucket_vdr}.")


# =============================================================================
# Orchestration
# =============================================================================
def main_parallel() -> None:
    tz = ZoneInfo("Europe/Paris")
    run_id = datetime.now(tz).strftime("%Y%m%d_%H%M")

    # Init MinIO (RAW + LOGS)
    minio_raw = minio_link(
        minio_service=cfg.minio_service,
        minio_port=cfg.minio_port,
        minio_access_key=cfg.minio_access_key,
        minio_secret_key=cfg.minio_secret_key,
        france_travail_bucket=cfg.bucket_raw,
        use_tls=cfg.minio_use_tls,
    )
    minio_logs = minio_link(
        minio_service=cfg.minio_service,
        minio_port=cfg.minio_port,
        minio_access_key=cfg.minio_access_key,
        minio_secret_key=cfg.minio_secret_key,
        france_travail_bucket=cfg.bucket_log,
        use_tls=cfg.minio_use_tls,
    )
    minio_raw.init_minio_bucket(run_id)
    minio_logs.init_minio_bucket(run_id)

    scrape_ft.get_start_time()
    log.info(f"Début du scraping | run_id={run_id} | workers={cfg.workers} | max_rps={cfg.max_rps}")

    limiter = RateLimiter(max_rps=cfg.max_rps)
    ft = FTClient(cfg, log, limiter)

    if ft.get_token():
        log.info("Jeton d'accès obtenu avec succès")
        with ThreadPoolExecutor(max_workers=cfg.workers) as executor:
            futures = []
            for rome in romes:
                for dept in depts:
                    futures.append(executor.submit(worker_dept, ft, minio_raw, rome, dept, cities, executor))

            # Consommer les futures (synchronisation de fin)
            for _ in as_completed(futures):
                pass

    scrape_ft.get_stop_time()
    scrape_ft.get_total_time()

    stat_codes = {
        str(k): v
        for k, v in sorted(
            scrape_ft.raw_codes.items(),
            key=lambda kv: (isinstance(kv[0], str), str(kv[0])),
        )
    }

    log.info(
        f"Résumé: success={scrape_ft.final_success} partial={scrape_ft.final_partial} "
        f"errors={scrape_ft.final_error} durée={scrape_ft.total_time}s codes={stat_codes}"
    )

    # Envoi des logs en JSON dans le bucket LOGS
    try:
        payload_logs = {
            "run_id": run_id,
            "summary": {
                "success": scrape_ft.final_success,
                "partial": scrape_ft.final_partial,
                "errors": scrape_ft.final_error,
                "duration_s": scrape_ft.total_time,
                "codes": stat_codes,
            },
            "log_lines": log_buffer,
        }
        minio_logs.send_data_bucket(payload_logs, "ingest_ft.log.json")
        log.info("Logs envoyés dans MinIO (bucket LOG).")
    except Exception as e:
        log.error(f"Echec envoi logs MinIO: {e}")

    # Génération des triggers VilleDeReve à partir des fichiers RAW
    try:
        generate_vdr_city_triggers_from_raw(minio_raw, run_id)
    except Exception as e:
        log.error(f"Echec génération triggers VilleDeReve: {e}")

    # Affichage console
    print(
        f"\nRésumé de l'interrogation :\n"
        f"- Requêtes réussies (200 ou 204) : {scrape_ft.final_success}\n"
        f"- Réponses partielles (206) : {scrape_ft.final_partial}\n"
        f"- Erreurs : {scrape_ft.final_error}\n"
        f"- Durée d'exécution : {scrape_ft.total_time} secondes\n"
        f"- Détail des codes : {stat_codes}\n"
    )


# =============================================================================
# Bootstrap
# =============================================================================
if __name__ == "__main__":
    load_dotenv()

    cfg = Config.from_env()

    log_buffer: list[str] = []
    log = setup_logger(cfg.log_level, log_buffer)

    scrape_ft = rapport_scraping()

    romes_all = load_rome_codes()
    depts_all = load_departements()
    cities = load_villes()

    if cfg.rome_filter:
        prefixes = [p.strip() for p in cfg.rome_filter.split(",") if p.strip()]
        romes_filtered = [r for r in romes_all if any(r.startswith(p) for p in prefixes)]
    else:
        romes_filtered = romes_all

    if cfg.test_mode:
        if cfg.test_rome:
            romes = [cfg.test_rome]
        else:
            if not romes_filtered:
                raise RuntimeError("Aucun code ROME après filtrage, impossible de fonctionner en mode test.")
            romes = [romes_filtered[0]]
    else:
        romes = romes_filtered

    if cfg.dept_filter:
        depts = [d.strip() for d in cfg.dept_filter.split(",") if d.strip()]
    else:
        depts = depts_all

    main_parallel()
