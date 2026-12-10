"""Device pairing for browsers on the home network.

A browser that is not running on the Brewie itself must be paired before it
may change anything. Pairing works like Bluetooth pairing:

1. The browser asks to pair (``start``) and receives a request id.
2. The Brewie touchscreen shows a six-digit code for that request.
3. The user types the code in the browser (``complete``); the browser
   receives a long random token and sends it with every change.

Only SHA-256 hashes of tokens are stored, so the pairing file does not
contain usable secrets. Tokens can be revoked one by one or all at once.
"""

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import uuid
from pathlib import Path

CODE_TTL_S = 120
MAX_CODE_ATTEMPTS = 5
MAX_PAIRED_DEVICES = 20


class PairingError(RuntimeError):
    """A pairing request was refused."""


def default_pairing_file():
    configured = os.environ.get("BREWIE_PAIRING_FILE")
    if configured:
        return Path(configured)
    appliance_dir = Path("/var/lib/brewie")
    if appliance_dir.is_dir():
        return appliance_dir / "pairings.json"
    return Path.home() / ".brewie" / "pairings.json"


def _hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class PairingManager:
    def __init__(self, state_file=None, clock=time.time):
        self.state_file = Path(state_file) if state_file else default_pairing_file()
        self._clock = clock
        self._lock = threading.Lock()
        self._pending = None
        self._devices = {}
        self._load()

    # ─── Persistence ───────────────────────────────────────────────────────
    def _load(self):
        try:
            stored = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        devices = stored.get("devices", []) if isinstance(stored, dict) else []
        for device in devices:
            if isinstance(device, dict) and isinstance(device.get("token_sha256"), str):
                self._devices[device["token_sha256"]] = device

    def _save(self):
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_file.with_suffix(self.state_file.suffix + ".tmp")
        payload = json.dumps({"devices": list(self._devices.values())}, indent=2)
        temporary.write_text(payload, encoding="utf-8")
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass  # Windows development hosts do not support POSIX modes.
        os.replace(str(temporary), str(self.state_file))

    # ─── Pairing flow ──────────────────────────────────────────────────────
    def start(self, label):
        """Begin pairing; replaces any earlier unfinished request."""
        label = str(label or "Browser").strip()[:60] or "Browser"
        with self._lock:
            self._pending = {
                "id": uuid.uuid4().hex,
                "label": label,
                "code": "%06d" % secrets.randbelow(1_000_000),
                "expires_at": self._clock() + CODE_TTL_S,
                "attempts": 0,
            }
            return {"request_id": self._pending["id"], "expires_at": self._pending["expires_at"]}

    def pending(self):
        """Return the code to show on the touchscreen, or None."""
        with self._lock:
            pending = self._active_pending()
            if not pending:
                return None
            return {
                "request_id": pending["id"],
                "label": pending["label"],
                "code": pending["code"],
                "expires_at": pending["expires_at"],
            }

    def cancel(self):
        with self._lock:
            self._pending = None

    def complete(self, request_id, code):
        """Exchange the touchscreen code for a device token."""
        with self._lock:
            pending = self._active_pending()
            if not pending or not isinstance(request_id, str) or request_id != pending["id"]:
                raise PairingError("No active pairing request; start pairing again")
            pending["attempts"] += 1
            supplied = str(code or "").strip()
            if not hmac.compare_digest(supplied.encode("utf-8"), pending["code"].encode("utf-8")):
                if pending["attempts"] >= MAX_CODE_ATTEMPTS:
                    self._pending = None
                    raise PairingError("Too many wrong codes; start pairing again")
                raise PairingError("Wrong pairing code")
            self._pending = None
            if len(self._devices) >= MAX_PAIRED_DEVICES:
                raise PairingError("Too many paired devices; remove one on the touchscreen first")
            token = secrets.token_urlsafe(32)
            device = {
                "id": uuid.uuid4().hex[:12],
                "label": pending["label"],
                "token_sha256": _hash_token(token),
                "paired_at": self._clock(),
                "last_used_at": None,
            }
            self._devices[device["token_sha256"]] = device
            self._save()
            return {"token": token, "device": self._public(device)}

    def _active_pending(self):
        if self._pending and self._pending["expires_at"] <= self._clock():
            self._pending = None
        return self._pending

    # ─── Tokens ────────────────────────────────────────────────────────────
    def verify(self, token):
        """Return the paired device for a token, or None."""
        if not isinstance(token, str) or not token:
            return None
        digest = _hash_token(token)
        with self._lock:
            device = self._devices.get(digest)
            if not device:
                return None
            device["last_used_at"] = self._clock()
            return self._public(device)

    def devices(self):
        with self._lock:
            return [self._public(device) for device in self._devices.values()]

    def revoke(self, device_id):
        with self._lock:
            for digest, device in list(self._devices.items()):
                if device["id"] == device_id:
                    del self._devices[digest]
                    self._save()
                    return True
            return False

    def revoke_token(self, token):
        """Let a paired browser forget itself."""
        digest = _hash_token(token) if isinstance(token, str) else ""
        with self._lock:
            if self._devices.pop(digest, None) is None:
                return False
            self._save()
            return True

    def revoke_all(self):
        with self._lock:
            self._devices = {}
            self._pending = None
            self._save()

    @staticmethod
    def _public(device):
        return {key: device[key] for key in ("id", "label", "paired_at", "last_used_at")}
