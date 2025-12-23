from __future__ import annotations

"""
Version alternative du scraper France Travail utilisant la pagination Range.

Principes:
- On commence toujours par sonder la volumétrie via Content-Range.
- Si le total est <= 3 150, on récupère toutes les offres via des headers Range
  (ex: "offres 0-149") sans subdiviser par département.
- Si le total dépasse 3 150, on descend au niveau département, puis commune si
  nécessaire, en appliquant la même logique range à chaque étage.
- Chaque payload sauvegardé contient un champ `_range_info` pour tracer la plage
  récupérée.
"""

import os
import re
import time
import logging
import threading
import unicodedata
from collections import deque, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd
import requests
from dotenv import load_dotenv
from zoneinfo import ZoneInfo

from connect_minio import MinioLink

# =============================================================================
# Chemins vers les fichiers de références (ROME, départements, villes)
# =============================================================================
DATA_DIR = Path(__file__).resolve().parent.parent.parent / "datas_for_request_ft"


def slugify_city_label(label: str) -> str:
    """Compact a city label like '06 - NICE' into 'nice'."""
    parts = label.split(" - ", 1)
    name = parts[1] if len(parts) == 2 else label
    name = name.strip()
    name = unicodedata.normalize("NFKD", name)
    name = "".join(char for char in name if not unicodedata.combining(char))
    name = name.lower()
    name = re.sub(r"[^a-z0-9]+", "-", name)
    return name.strip("-")


# =============================================================================
# Rate limiter simple (copié du script historique pour homogénéité)
# =============================================================================
class ApiRateLimiter:
    """Contrôle de débit global pour respecter FT_MAX_RPS."""

    def __init__(self, max_requests_per_second: int = 10, window_seconds: float = 1.0):
        self.max_requests_per_second = max_requests_per_second
        self.window_seconds = window_seconds
        self._events = deque()
        self._lock = threading.Lock()

    def acquire_slot(self) -> None:
        while True:
            now = time.time()
            with self._lock:
                while self._events and now - self._events[0] >= self.window_seconds:
                    self._events.popleft()

                if len(self._events) < self.max_requests_per_second:
                    self._events.append(now)
                    return

                wait = self.window_seconds - (now - self._events[0])
            time.sleep(max(wait, 0.005))


# =============================================================================
# Config et client HTTP France Travail
# =============================================================================
@dataclass
class FranceTravailConfig:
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

    minio_service: str
    minio_port: int
    minio_access_key: str
    minio_secret_key: str
    raw_bucket: str
    use_tls: bool
    vdr_bucket: str
    vdr_trigger_prefix: str
    generate_city_triggers: bool
    log_bucket: str

    test_mode: bool
    test_rome: str
    rome_filter: str
    departement_filter: str
    workers: int
    max_rps: int
    range_chunk_size: int
    range_limit: int

    @property
    def request_url(self) -> str:
        return f"{self.base_url}/{self.api_code}/{self.api_version}/{self.resource}"

    @classmethod
    def from_env(cls) -> "FranceTravailConfig":
        endpoint = os.getenv("MINIO_ENDPOINT", "service-minio:9000")
        if ":" in endpoint:
            service, _, port = endpoint.partition(":")
            minio_service = service
            minio_port = int(port or 9000)
        else:
            minio_service = endpoint
            minio_port = int(os.getenv("MINIO_PORT", "9000"))

        return cls(
            client_id=os.getenv("FT_CLIENT_ID", ""),
            client_secret=os.getenv("FT_CLIENT_SECRET", ""),
            scope=os.getenv("SCOPE_API_FT_EMPLOI", ""),
            token_url=os.getenv("TOKEN_URL", ""),
            base_url=os.getenv("BASE_URL", ""),
            api_code=os.getenv("API_CODE", ""),
            api_version=os.getenv("API_VERSION", ""),
            resource=os.getenv("RESOURCE", ""),
            max_retry=int(os.getenv("API_FT_MAX_RETRY", "4")),
            log_level=os.getenv("FT_REQUEST_LOG_LEVEL", "INFO"),
            minio_service=minio_service,
            minio_port=minio_port,
            minio_access_key=os.getenv("MINIO_ACCESS_KEY", os.getenv("MINIO_ROOT_USER", "minio")),
            minio_secret_key=os.getenv("MINIO_SECRET_KEY", os.getenv("MINIO_ROOT_PASSWORD", "MinioPassword123")),
            raw_bucket=os.getenv("MINIO_BUCKET_RAW", "raw-francetravail"),
            use_tls=(os.getenv("MINIO_USE_TLS", "false").lower() == "true"),
            vdr_bucket=os.getenv("MINIO_BUCKET_VDR", "raw-villedereve"),
            vdr_trigger_prefix=os.getenv("MINIO_VDR_CITY_PREFIX", "data/new-city"),
            generate_city_triggers=(os.getenv("FT_GENERATE_CITY_TRIGGERS", "1").strip() == "1"),
            log_bucket=os.getenv("MINIO_BUCKET_LOG", "logs-francetravail"),
            test_mode=(os.getenv("FT_TEST_MODE", "0").strip() == "1"),
            test_rome=os.getenv("FT_TEST_ROME", "").strip(),
            rome_filter=os.getenv("FT_ROME_FILTER", "").strip(),
            departement_filter=os.getenv("FT_DEPARTEMENTS", "").strip(),
            workers=int(os.getenv("FT_WORKERS", "4")),
            max_rps=int(os.getenv("FT_MAX_RPS", "10")),
            range_chunk_size=int(os.getenv("FT_RANGE_CHUNK_SIZE", "150")),
            range_limit=int(os.getenv("FT_RANGE_MAX_INDEX", "3149")),
        )


class FranceTravailClient:
    """Client HTTP responsable des appels et du parsing Content-Range."""

    def __init__(self, config: FranceTravailConfig, logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.session = requests.Session()
        adapter = requests.adapters.HTTPAdapter(pool_connections=16, pool_maxsize=16)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        self.session.headers.update({"Connection": "keep-alive"})
        self.access_token: Optional[str] = None
        self.rate_limiter = ApiRateLimiter(config.max_rps)
        self._auth_lock = threading.Lock()

    def authenticate(self, force: bool = False) -> None:
        with self._auth_lock:
            if self.access_token and not force:
                return
            payload = {
                "grant_type": "client_credentials",
                "client_id": self.config.client_id,
                "client_secret": self.config.client_secret,
                "scope": self.config.scope,
            }
            response = self.session.post(self.config.token_url, data=payload, timeout=10)
            response.raise_for_status()
            data = response.json()
            self.access_token = data["access_token"]
            self.logger.info("Token France Travail obtenu (exp=%s)", data.get("expires_in"))

    def get(
        self,
        params: Dict[str, str],
        range_window: Optional["RangeWindow"],
        context: str,
    ) -> requests.Response:
        if not self.access_token:
            raise RuntimeError("Client non authentifié")

        request_params = dict(params)
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
        }
        if range_window:
            headers["Range"] = range_window.as_header()
            request_params.setdefault("range", range_window.as_query())

        attempt = 0
        reauth_attempted = False
        while attempt < self.config.max_retry:
            self.rate_limiter.acquire_slot()
            try:
                response = self.session.get(
                    self.config.request_url,
                    params=request_params,
                    headers=headers,
                    timeout=10,
                )
            except requests.exceptions.Timeout:
                attempt += 1
                self.logger.warning("Timeout sur %s (tentative %s/%s)", context, attempt, self.config.max_retry)
                time.sleep(0.5 * attempt)
                continue
            except requests.exceptions.RequestException as exc:
                attempt += 1
                self.logger.warning("Erreur réseau %s sur %s (tentative %s/%s)", exc, context, attempt, self.config.max_retry)
                time.sleep(0.5 * attempt)
                continue

            if response.status_code in (401, 403) and not reauth_attempted:
                self.logger.warning("HTTP %s sur %s -> rafraîchissement token", response.status_code, context)
                self.authenticate(force=True)
                reauth_attempted = True
                continue

            if 500 <= response.status_code < 600 and attempt + 1 < self.config.max_retry:
                attempt += 1
                self.logger.warning("HTTP %s sur %s -> retry", response.status_code, context)
                time.sleep(0.5 * attempt)
                continue

            return response

        raise RuntimeError(f"Echec répété sur {context}")


# =============================================================================
# Helpers Content-Range / Range windows
# =============================================================================
@dataclass(frozen=True)
class RangeWindow:
    start_index: int
    end_index: int

    def as_header(self) -> str:
        # France Travail attend un en-tête HTTP Range sous la forme "offres=START-END"
        return f"offres={self.start_index}-{self.end_index}"

    def as_query(self) -> str:
        return f"{self.start_index}-{self.end_index}"


def parse_content_range(header_value: Optional[str]) -> Optional[Tuple[Optional[int], Optional[int], int]]:
    if not header_value:
        return None
    try:
        _, range_part = header_value.split(" ", 1)
        indexes, total_str = range_part.split("/")
        indexes = indexes.strip()
        total = int(total_str)

        if indexes == "*":
            # Pattern "offres */0" rencontré quand l'API confirme l'absence de résultat
            return None, None, total

        start_str, end_str = indexes.split("-")
        return int(start_str), int(end_str), total
    except ValueError:
        return None


def build_range_windows(total_results: int, chunk_size: int, max_index: int) -> List[RangeWindow]:
    """Retourne les segments Range nécessaires pour couvrir un total <= max_index+1."""
    last_allowed = min(total_results - 1, max_index)
    windows: List[RangeWindow] = []
    current = 0
    while current <= last_allowed:
        end = min(current + chunk_size - 1, last_allowed)
        windows.append(RangeWindow(start_index=current, end_index=end))
        current = end + 1
    return windows


# =============================================================================
# Lecture des référentiels (ROME, départements, communes)
# =============================================================================
def load_rome_codes() -> List[str]:
    rome_path = DATA_DIR / "code_rome_24M06.xlsx"
    df = pd.read_excel(rome_path, sheet_name="Arbo Principale 24-06-2024")
    df = df.dropna()
    df["rome"] = df.iloc[:, 0].astype(str) + df.iloc[:, 1].astype(str) + df.iloc[:, 2].astype(str)
    return sorted(set(df["rome"].tolist()))


def load_departements() -> List[str]:
    dept_path = DATA_DIR / "departements-france.csv"
    df = pd.read_csv(dept_path)
    return df[df.columns[0]].astype(str).tolist()


def load_cities_by_department() -> Dict[str, List[str]]:
    cities_path = DATA_DIR / "cities_france.csv"
    df = pd.read_csv(cities_path)
    return (
        df.groupby("department_number")["insee_code"]
        .apply(list)
        .to_dict()
    )


# =============================================================================
# Statistiques d'exécution (pour exposition en fin de run)
# =============================================================================
class RangeScrapeSummary:
    def __init__(self):
        self._lock = threading.Lock()
        self.start_time = time.time()
        self.romes = 0
        self.contexts = 0
        self.zero_contexts = 0
        self.range_contexts = 0
        self.direct_contexts = 0
        self.subdivisions = 0
        self.persisted_payloads = 0
        self.requests = 0
        self.success_total = 0
        self.success_200_204 = 0
        self.partial_responses = 0
        self.error_responses = 0
        self.status_counts = defaultdict(int)
        self.error_status_counts = defaultdict(int)
        self.errors = 0

    def start(self) -> None:
        with self._lock:
            self.start_time = time.time()

    def record_rome(self) -> None:
        with self._lock:
            self.romes += 1

    def record_context(self) -> None:
        with self._lock:
            self.contexts += 1

    def record_zero(self) -> None:
        with self._lock:
            self.zero_contexts += 1

    def record_range(self) -> None:
        with self._lock:
            self.range_contexts += 1

    def record_direct(self) -> None:
        with self._lock:
            self.direct_contexts += 1

    def record_subdivision(self) -> None:
        with self._lock:
            self.subdivisions += 1

    def record_payload(self) -> None:
        with self._lock:
            self.persisted_payloads += 1

    def record_request(self, status_code: int) -> None:
        with self._lock:
            self.requests += 1
            code_str = str(status_code)
            self.status_counts[code_str] += 1
            if 200 <= status_code < 300:
                self.success_total += 1
                if status_code == 206:
                    self.partial_responses += 1
                elif status_code in (200, 204):
                    self.success_200_204 += 1
            else:
                self.error_responses += 1
                self.error_status_counts[code_str] += 1

    def record_error(self) -> None:
        with self._lock:
            self.errors += 1

    def snapshot(self) -> Dict[str, float]:
        with self._lock:
            return {
                "romes": self.romes,
                "contexts": self.contexts,
                "zero_contexts": self.zero_contexts,
                "range_contexts": self.range_contexts,
                "direct_contexts": self.direct_contexts,
                "subdivisions": self.subdivisions,
                "persisted_payloads": self.persisted_payloads,
                "requests": self.requests,
                "success_total": self.success_total,
                "success_200_204": self.success_200_204,
                "partial_responses": self.partial_responses,
                "error_responses": self.error_responses,
                "status_counts": dict(self.status_counts),
                "error_status_counts": dict(self.error_status_counts),
                "errors": self.errors,
                "duration": round(time.time() - self.start_time, 2),
            }


class MemoryLogHandler(logging.Handler):
    """Capture log lines in memory so they can be uploaded to MinIO."""

    def __init__(self, formatter: logging.Formatter | None = None) -> None:
        super().__init__()
        self.formatter = formatter or logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        self.lines: List[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.lines.append(self.format(record))
        except Exception:
            self.lines.append(record.getMessage())


# =============================================================================
# Orchestrateur Range
# =============================================================================
class RangeScraper:
    def __init__(self, config: FranceTravailConfig):
        self.config = config
        self.logger, formatter = self._build_logger()
        self.log_capture = MemoryLogHandler(formatter)
        self.logger.addHandler(self.log_capture)
        self.client = FranceTravailClient(config, self.logger)
        self.summary = RangeScrapeSummary()
        self.departments = load_departements()
        self.cities_by_department = load_cities_by_department()
        self.run_id = datetime.now(ZoneInfo("Europe/Paris")).strftime("%Y%m%d_%H%M")
        self.minio_raw = MinioLink(
            minio_service=config.minio_service,
            minio_port=config.minio_port,
            minio_access_key=config.minio_access_key,
            minio_secret_key=config.minio_secret_key,
            france_travail_bucket=config.raw_bucket,
            use_tls=config.use_tls,
        )
        self.minio_raw.init_minio_bucket(self.run_id)
        self.minio_logs: Optional[MinioLink] = None
        if config.log_bucket:
            try:
                self.minio_logs = MinioLink(
                    minio_service=config.minio_service,
                    minio_port=config.minio_port,
                    minio_access_key=config.minio_access_key,
                    minio_secret_key=config.minio_secret_key,
                    france_travail_bucket=config.log_bucket,
                    use_tls=config.use_tls,
                )
                self.minio_logs.init_minio_bucket(self.run_id)
            except Exception as exc:
                self.logger.error("Impossible d'initialiser MinIO pour les logs: %s", exc)
                self.minio_logs = None
        self.city_trigger_prefix = (config.vdr_trigger_prefix or "").strip().strip("/")
        self.minio_vdr: Optional[MinioLink] = None
        if config.generate_city_triggers:
            try:
                self.minio_vdr = MinioLink(
                    minio_service=config.minio_service,
                    minio_port=config.minio_port,
                    minio_access_key=config.minio_access_key,
                    minio_secret_key=config.minio_secret_key,
                    france_travail_bucket=config.vdr_bucket,
                    use_tls=config.use_tls,
                )
                self.minio_vdr.connect_minio()
            except Exception as exc:
                self.logger.error("Impossible d'initialiser MinIO pour VilleDeReve: %s", exc)
                self.minio_vdr = None

    def _build_logger(self) -> Tuple[logging.Logger, logging.Formatter]:
        logger = logging.getLogger("ingest_ft_range")
        level = getattr(logging, self.config.log_level.upper(), logging.INFO)
        logger.setLevel(level)
        handler = logging.StreamHandler()
        formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        handler.setFormatter(formatter)
        logger.handlers = [handler]
        return logger, formatter

    # -------------------------------------------------------------------------
    # Entrée principale
    # -------------------------------------------------------------------------
    def run(self) -> None:
        self.summary.start()
        self.client.authenticate()
        rome_codes = self._resolve_rome_codes()
        departments = self._resolve_departments()

        try:
            for rome_code in rome_codes:
                self.summary.record_rome()
                self.logger.info("Traitement ROME %s", rome_code)
                handled_globally = self._try_range_mode(
                    rome_code=rome_code,
                    extra_params={},
                    context=f"rome:{rome_code}",
                )
                if handled_globally is not None:
                    continue

                self._process_by_departments(rome_code, departments)
        finally:
            stats = self.summary.snapshot()
            codes_detail = stats["status_counts"]
            resume = (
                "Résumé range scraper | requêtes={requests} success(2xx)={success_total} "
                "dont200_204={success_200_204} partial206={partial_responses} errors_http={error_responses} "
                "erreurs_tech={errors} durée={duration}s codes={codes} codes_error={codes_error}"
            ).format(
                requests=stats["requests"],
                success_total=stats["success_total"],
                success_200_204=stats["success_200_204"],
                partial_responses=stats["partial_responses"],
                error_responses=stats["error_responses"],
                errors=stats["errors"],
                duration=stats["duration"],
                codes=codes_detail,
                codes_error=stats["error_status_counts"],
            )
            self.logger.info(resume)
            code_200 = codes_detail.get("200", 0)
            code_204 = codes_detail.get("204", 0)
            code_206 = codes_detail.get("206", 0)
            self._upload_logs(stats)
            if self.config.generate_city_triggers:
                try:
                    created = self._generate_city_triggers()
                    self.logger.info("Triggers VilleDeReve créés: %s", created)
                except Exception as exc:
                    self.logger.error("Echec génération des triggers VilleDeReve: %s", exc)
            print(
                "\nRésumé de l'interrogation :\n"
                f"- Requêtes totales : {stats['requests']}\n"
                f"- Réponses réussies (2xx) : {stats['success_total']} "
                f"(200={code_200}, 204={code_204}, 206={code_206})\n"
                f"- Réponses partielles (206) : {stats['partial_responses']}\n"
                f"- Réponses en erreur (HTTP >= 300) : {stats['error_responses']}\n"
                f"- Erreurs techniques (timeouts, futures, etc.) : {stats['errors']}\n"
                f"- Durée d'exécution : {stats['duration']} secondes\n"
                f"- Détail des codes : {codes_detail}\n"
                f"- Codes d'erreur HTTP : {stats['error_status_counts']}\n"
                f"- Contextes couverts : {stats['contexts']} (range={stats['range_contexts']}, "
                f"direct={stats['direct_contexts']}, zero={stats['zero_contexts']}, "
                f"subdivisions={stats['subdivisions']})\n"
                f"- Payloads persistés : {stats['persisted_payloads']}\n"
            )

    # -------------------------------------------------------------------------
    # Sélection des ROME / départements selon env
    # -------------------------------------------------------------------------
    def _resolve_rome_codes(self) -> List[str]:
        rome_codes = load_rome_codes()
        if self.config.rome_filter:
            prefixes = [part.strip() for part in self.config.rome_filter.split(",") if part.strip()]
            rome_codes = [rome for rome in rome_codes if any(rome.startswith(prefix) for prefix in prefixes)]
        if self.config.test_mode:
            if self.config.test_rome:
                return [self.config.test_rome]
            return rome_codes[:1]
        return rome_codes

    def _resolve_departments(self) -> List[str]:
        if self.config.departement_filter:
            allowed = [part.strip() for part in self.config.departement_filter.split(",") if part.strip()]
            return [dept for dept in self.departments if dept in allowed]
        return self.departments

    # -------------------------------------------------------------------------
    # Process global -> departement -> commune
    # -------------------------------------------------------------------------
    def _process_by_departments(self, rome_code: str, departments: List[str]) -> None:
        for department in departments:
            context = f"rome:{rome_code}:dept:{department}"
            handled = self._try_range_mode(
                rome_code=rome_code,
                extra_params={"departement": department},
                context=context,
            )
            if handled is not None:
                continue
            self._process_by_cities(rome_code, department)

    def _process_by_cities(self, rome_code: str, department: str) -> None:
        cities = self.cities_by_department.get(department, [])
        if not cities:
            self.logger.warning("Pas de carte villes pour %s -> skip", department)
            return

        for city in cities:
            context = f"rome:{rome_code}:dept:{department}:city:{city}"
            handled = self._try_range_mode(
                rome_code=rome_code,
                extra_params={"departement": department, "commune": city, "distance": "0"},
                context=context,
            )

    # -------------------------------------------------------------------------
    # Mode Range générique
    # -------------------------------------------------------------------------
    def _try_range_mode(
        self,
        rome_code: str,
        extra_params: Dict[str, str],
        context: str,
    ) -> Optional[int]:
        """Retourne le total couvert si la stratégie range s'applique, sinon None."""
        params = {"codeROME": rome_code}
        params.update(extra_params)
        self.summary.record_context()
        probe_response = self.client.get(params=params, range_window=None, context=f"{context}:probe")
        self.summary.record_request(probe_response.status_code)
        content_range_header = probe_response.headers.get("Content-Range")
        total_info = parse_content_range(content_range_header)
        try:
            payload = probe_response.json()
        except requests.exceptions.JSONDecodeError:
            body = (probe_response.text or "").strip()
            if probe_response.status_code == 204 or not body:
                self.logger.info("Réponse vide (%s) sur %s -> 0 résultat", probe_response.status_code, context)
                payload = {}
            else:
                raise
        result_count = len(payload.get("resultats") or [])

        if not total_info:
            if result_count == 0:
                if probe_response.status_code == 204:
                    self.logger.info("Content-Range absent et HTTP 204 sur %s -> aucun résultat", context)
                    self.summary.record_zero()
                    return 0
                self.logger.info("Content-Range absent mais payload vide sur %s -> aucun résultat", context)
                self.summary.record_zero()
                return 0
            self.logger.info(
                "Content-Range absent mais %s résultats sur %s -> enregistrement direct",
                result_count,
                context,
            )
            self.summary.record_direct()
            synthetic_window = RangeWindow(start_index=0, end_index=max(result_count - 1, 0))
            self._persist_response(
                rome_code=rome_code,
                department=extra_params.get("departement"),
                city=extra_params.get("commune"),
                response_payload=payload,
                received_range=synthetic_window,
                content_range_header=None,
                range_mode="no_range_header",
            )
            return result_count

        start, end, total = total_info
        if total == 0:
            self.logger.info("Content-Range indique 0 offre pour %s -> stop subdivision", context)
            self.summary.record_zero()
            return 0
        if start is None or end is None:
            self.logger.warning("Plage Content-Range incomplète (%s) sur %s -> fallback", content_range_header, context)
            self.summary.record_subdivision()
            return None
        if total > (self.config.range_limit + 1):
            self.logger.info("Total %s > %s => subdivision requise (%s)", total, self.config.range_limit + 1, context)
            self.summary.record_subdivision()
            return None

        self.logger.info("Mode range pour %s (%s résultats)", context, total)
        self.summary.record_range()
        range_windows = build_range_windows(total, self.config.range_chunk_size, self.config.range_limit)

        first_window = RangeWindow(start_index=start, end_index=end)
        self._persist_response(
            rome_code=rome_code,
            department=extra_params.get("departement"),
            city=extra_params.get("commune"),
            response_payload=payload,
            received_range=first_window,
            content_range_header=content_range_header,
            range_mode="range",
        )

        pending_windows = [window for window in range_windows if window != first_window]
        if pending_windows:
            self._download_windows_in_parallel(
                rome_code=rome_code,
                base_params=params,
                windows=pending_windows,
                department=extra_params.get("departement"),
                city=extra_params.get("commune"),
            )
        return total

    def _download_windows_in_parallel(
        self,
        rome_code: str,
        base_params: Dict[str, str],
        windows: List[RangeWindow],
        department: Optional[str],
        city: Optional[str],
    ) -> None:
        """Télécharge chaque plage Range via ThreadPool pour accélérer la collecte."""
        with ThreadPoolExecutor(max_workers=self.config.workers) as executor:
            future_to_window = {
                executor.submit(
                    self.client.get,
                    params={**base_params, "range": window.as_query()},
                    range_window=window,
                    context=f"{rome_code}:{department}:{city}:{window.start_index}-{window.end_index}",
                ): window
                for window in windows
            }
            for future in as_completed(future_to_window):
                window = future_to_window[future]
                try:
                    response = future.result()
                except Exception as exc:
                    self.logger.error("Echec plage %s-%s: %s", window.start_index, window.end_index, exc)
                    self.summary.record_error()
                    continue
                self.summary.record_request(response.status_code)
                try:
                    payload = response.json()
                except requests.exceptions.JSONDecodeError:
                    body = (response.text or "").strip()
                    if response.status_code == 204 or not body:
                        self.logger.info(
                            "Réponse vide (%s) sur plage %s-%s (%s/%s) -> 0 résultat",
                            response.status_code,
                            window.start_index,
                            window.end_index,
                            department,
                            city,
                        )
                        payload = {}
                    else:
                        self.logger.error(
                            "Réponse illisible sur plage %s-%s (%s/%s): %s",
                            window.start_index,
                            window.end_index,
                            department,
                            city,
                            body[:200],
                        )
                        self.summary.record_error()
                        continue
                self._persist_response(
                    rome_code=rome_code,
                    department=department,
                    city=city,
                    response_payload=payload,
                    received_range=window,
                    content_range_header=response.headers.get("Content-Range"),
                    range_mode="range",
                )

    # -------------------------------------------------------------------------
    # Persistance + meta
    # -------------------------------------------------------------------------
    def _persist_response(
        self,
        rome_code: str,
        department: Optional[str],
        city: Optional[str],
        response_payload: dict,
        received_range: RangeWindow,
        content_range_header: Optional[str],
        range_mode: str = "range",
    ) -> None:
        file_suffix = ["offres", rome_code]
        if department:
            file_suffix.append(department)
        else:
            file_suffix.append("FR")
        if city:
            file_suffix.append(city)
        file_suffix.append(f"{received_range.start_index}-{received_range.end_index}")
        file_name = "_".join(file_suffix) + ".json"

        payload_copy = dict(response_payload)
        payload_copy["_range_info"] = {
            "requested_range": received_range.as_header(),
            "content_range": content_range_header,
            "rome": rome_code,
            "department": department,
            "city": city,
            "retrieved_at": datetime.utcnow().isoformat() + "Z",
            "mode": range_mode,
        }
        self.minio_raw.send_data_bucket(payload_copy, file_name)
        self.logger.debug("Enregistré %s", file_name)
        self.summary.record_payload()

    def _generate_city_triggers(self) -> int:
        """Parse RAW payloads and drop VilleDeReve trigger files in MinIO."""
        if not self.config.generate_city_triggers:
            return 0
        if not self.minio_vdr:
            self.logger.warning("Client MinIO VilleDeReve indisponible, skip génération des villes.")
            return 0

        prefix_run = f"{self.run_id}__"
        commune_ids: Set[str] = set()
        try:
            object_names = list(self.minio_raw.list_objects_bucket(prefix=prefix_run))
        except Exception as exc:
            self.logger.error("Impossible de lister les objets RAW pour %s: %s", prefix_run, exc)
            return 0

        for object_name in object_names:
            try:
                payload = self.minio_raw.get_data_bucket(object_name)
            except Exception as exc:
                self.logger.warning("Lecture impossible de %s: %s", object_name, exc)
                continue

            offers = payload.get("resultats") or []
            if not isinstance(offers, list):
                continue

            for offer in offers:
                if not isinstance(offer, dict):
                    continue
                lieu = offer.get("lieuTravail") or {}
                code_insee = str(lieu.get("commune") or "").strip()
                label = str(lieu.get("libelle") or "").strip()
                if not code_insee or not label:
                    continue
                slug = slugify_city_label(label)
                if not slug:
                    continue
                commune_ids.add(f"{code_insee}-{slug}")

        if not commune_ids:
            self.logger.info("Aucune ville détectée dans le run %s.", self.run_id)
            return 0

        prefix = self.city_trigger_prefix
        if prefix:
            prefix = prefix.rstrip("/") + "/"

        created = 0
        for commune_id in sorted(commune_ids):
            object_name = f"{prefix}{commune_id}.txt" if prefix else f"{commune_id}.txt"
            try:
                if self.minio_vdr.object_exists(object_name):
                    continue
            except Exception as exc:
                self.logger.warning("Impossible de vérifier %s: %s", object_name, exc)
                continue

            try:
                self.minio_vdr.put_text_object(object_name, commune_id + "\n")
                created += 1
            except Exception as exc:
                self.logger.warning("Echec création trigger %s: %s", object_name, exc)

        return created

    def _upload_logs(self, stats: Dict[str, float]) -> None:
        """Serialize summary + log lines into the logs bucket."""
        if not self.minio_logs:
            return
        payload = {
            "run_id": self.run_id,
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "summary": stats,
            "log_lines": self.log_capture.lines[-1000:],
        }
        try:
            self.minio_logs.send_data_bucket(payload, "ingest_ft.log.json")
            self.logger.info("Logs envoyés dans MinIO (bucket LOGS).")
        except Exception as exc:
            self.logger.error("Echec envoi logs MinIO: %s", exc)


# =============================================================================
# Bootstrap
# =============================================================================
def main():
    load_dotenv()
    config = FranceTravailConfig.from_env()
    scraper = RangeScraper(config)
    scraper.run()


if __name__ == "__main__":
    main()
