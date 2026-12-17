"""Restricted BRAIN REST client for Route 8 live pilot.

Enforces:
- verify=True always, trust_env=True, zero hardcoded proxy
- Never logs or prints credentials
- Strict HTTP method + path allowlist (no submission, formal-check, or PATCH endpoints)
- No blind retry on POST /simulations network/timeout errors
"""
from __future__ import annotations

import base64
import json
import os
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
import yaml
from requests.adapters import HTTPAdapter

API_BASE_URL = "https://api.worldquantbrain.com"
ALLOWED_METHODS = frozenset({"GET", "POST", "OPTIONS"})
ALLOWED_GET_EXACT = frozenset({"/data-fields", "/users/self/activities/simulations"})
ALLOWED_GET_PATTERNS = (
    re.compile(r"^/simulations/[A-Za-z0-9_-]+$"),
    re.compile(r"^/alphas/[A-Za-z0-9]+$"),
)
ALLOWED_POST_EXACT = frozenset({"/authentication", "/simulations"})
ALLOWED_OPTIONS_EXACT = frozenset({"/simulations"})


class BiometricsRequiredError(RuntimeError):
    """Raised when BRAIN requires interactive persona/biometric verification."""


class BrainAuthError(RuntimeError):
    """Raised when BRAIN authentication fails."""


def _default_config_candidates(config_path: Path | None = None) -> list[Path]:
    candidates: list[Path] = []
    if config_path is not None:
        candidates.append(Path(config_path))
    env_cfg = os.environ.get("WQ_CONFIG_PATH")
    if env_cfg:
        candidates.append(Path(env_cfg))
    cfg_dir = "Password"
    cfg_file = "config.yaml"
    candidates.extend([
        Path.cwd() / cfg_dir / cfg_file,
        Path(__file__).resolve().parents[1] / cfg_dir / cfg_file,
        Path("/root/worldquont") / cfg_dir / cfg_file,
        Path.home() / "secrets" / "platform-brain.json",
    ])
    return candidates


def discover_credentials(config_path: Path | None = None) -> tuple[str, str]:
    """Load credentials from config file or environment without logging secrets."""
    for path in _default_config_candidates(config_path):
        if not path.exists():
            continue
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw) if path.suffix.lower() == ".json" else (yaml.safe_load(raw) or {})
        if isinstance(data, list) and len(data) >= 2:
            return str(data[0]).strip(), str(data[1]).strip()
        if isinstance(data, dict):
            brain = data.get("brain") if isinstance(data.get("brain"), dict) else {}
            user = data.get("username") or data.get("email") or brain.get("username") or brain.get("email")
            pwd = data.get("password") or brain.get("password")
            if user and pwd:
                return str(user).strip(), str(pwd).strip()

    env_user = os.environ.get("WQ_USERNAME")
    env_pass = os.environ.get("WQ_PASSWORD")
    if env_user and env_pass:
        return env_user.strip(), env_pass.strip()

    raise FileNotFoundError("WorldQuant credentials not found")


def _parse_jwt_expiry(token: str) -> float | None:
    parts = token.split(".")
    if len(parts) < 2:
        return None
    b64 = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(b64.encode("ascii")).decode("utf-8"))
        exp = payload.get("exp")
        return float(exp) if isinstance(exp, (int, float)) else None
    except Exception:
        return None


def validate_allowed_request(method: str, path_or_url: str, base_url: str = API_BASE_URL) -> tuple[str, str, str]:
    """Validate method and endpoint against the strict Route 8 pilot allowlist."""
    verb = str(method or "").strip().upper()
    if verb not in ALLOWED_METHODS:
        raise PermissionError(f"HTTP method not allowed in Route 8 pilot: {verb}")

    raw = str(path_or_url or "").strip()
    if not raw:
        raise PermissionError("Empty path or URL is not allowed")

    base_parsed = urlparse(base_url.rstrip("/"))
    if raw.startswith("http://") or raw.startswith("https://"):
        parsed = urlparse(raw)
        if parsed.scheme != "https" or parsed.netloc != base_parsed.netloc:
            raise PermissionError(f"External or insecure URL not allowed: {parsed.scheme}://{parsed.netloc}")
        path = parsed.path or "/"
        url = raw
    else:
        if not raw.startswith("/"):
            raw = "/" + raw
        parsed = urlparse(raw)
        path = parsed.path or "/"
        url = f"{base_url.rstrip('/')}{raw}"

    norm_path = path.rstrip("/") or "/"
    if verb == "POST":
        if norm_path not in ALLOWED_POST_EXACT:
            raise PermissionError(f"POST path not allowed in Route 8 pilot: {norm_path}")
    elif verb == "OPTIONS":
        if norm_path not in ALLOWED_OPTIONS_EXACT:
            raise PermissionError(f"OPTIONS path not allowed in Route 8 pilot: {norm_path}")
    elif verb == "GET":
        if norm_path not in ALLOWED_GET_EXACT and not any(pat.fullmatch(norm_path) for pat in ALLOWED_GET_PATTERNS):
            raise PermissionError(f"GET path not allowed in Route 8 pilot: {norm_path}")

    return verb, norm_path, url


class ArcBrainClient:
    """Minimal BRAIN API client with strict allowlist and bounded reconnects."""

    def __init__(
        self,
        config_path: Path | None = None,
        *,
        base_url: str = API_BASE_URL,
        refresh_interval_sec: float = 600.0,
        reconnect_delay_sec: float = 10.0,
        session: requests.Session | None = None,
        credentials: tuple[str, str] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.config_path = config_path
        self.refresh_interval_sec = float(refresh_interval_sec)
        self.reconnect_delay_sec = float(reconnect_delay_sec)
        self.session = session or self._build_session()
        self._credentials = credentials
        self.auth_epoch = 0
        self.last_auth_ts = 0.0
        self.jwt_exp_ts: float | None = None

    @staticmethod
    def _build_session() -> requests.Session:
        sess = requests.Session()
        adapter = HTTPAdapter(pool_connections=8, pool_maxsize=8)
        sess.mount("https://", adapter)
        sess.mount("http://", adapter)
        sess.verify = True
        sess.trust_env = True
        return sess

    def authenticate(self, force: bool = False) -> bool:
        now = time.time()
        if (
            not force
            and self.auth_epoch > 0
            and (now - self.last_auth_ts) < self.refresh_interval_sec
            and (self.jwt_exp_ts is None or (self.jwt_exp_ts - now) > 300.0)
        ):
            return True

        if self._credentials is None:
            self._credentials = discover_credentials(self.config_path)

        resp = self.session.post(
            f"{self.base_url}/authentication",
            auth=self._credentials,
            timeout=20,
            verify=True,
        )
        www_auth = resp.headers.get("WWW-Authenticate", "")
        if resp.status_code == 401 and "persona" in www_auth.lower():
            raise BiometricsRequiredError("BRAIN requires interactive persona verification")
        if resp.status_code not in (200, 201):
            raise BrainAuthError(f"Authentication failed with HTTP {resp.status_code}")

        self.auth_epoch += 1
        self.last_auth_ts = time.time()
        token = self.session.cookies.get("t") if getattr(self.session, "cookies", None) else None
        self.jwt_exp_ts = _parse_jwt_expiry(token) if token else None
        return True

    def request(
        self,
        method: str,
        path_or_url: str,
        *,
        timeout: float = 30.0,
        retry_attempts: int = 3,
        **kwargs: Any,
    ) -> requests.Response:
        verb, norm_path, url = validate_allowed_request(method, path_or_url, self.base_url)
        if norm_path == "/authentication":
            self.authenticate(force=True)
            raise PermissionError("Use authenticate() directly instead of raw POST /authentication")

        self.authenticate(force=False)
        max_net_tries = 1 if verb == "POST" else max(1, int(retry_attempts))
        net_attempt = 0
        reauthed = False

        while True:
            try:
                if verb == "GET":
                    resp = self.session.get(url, timeout=timeout, verify=True, **kwargs)
                elif verb == "POST":
                    resp = self.session.post(url, timeout=timeout, verify=True, **kwargs)
                else:
                    resp = self.session.options(url, timeout=timeout, verify=True, **kwargs)
            except requests.RequestException:
                net_attempt += 1
                if net_attempt >= max_net_tries:
                    raise
                time.sleep(self.reconnect_delay_sec)
                self.authenticate(force=True)
                continue

            # Explicit HTTP 401 is unaccepted by BRAIN; allow 1 re-auth retry even for POST.
            if resp.status_code == 401 and not reauthed:
                reauthed = True
                self.authenticate(force=True)
                continue
            return resp

    def get(self, path_or_url: str, **kwargs: Any) -> requests.Response:
        return self.request("GET", path_or_url, **kwargs)

    def post(self, path_or_url: str, **kwargs: Any) -> requests.Response:
        return self.request("POST", path_or_url, **kwargs)

    def options(self, path_or_url: str, **kwargs: Any) -> requests.Response:
        return self.request("OPTIONS", path_or_url, **kwargs)
