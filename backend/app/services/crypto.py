"""Authenticated AES-256-GCM encryption for sensitive persisted payloads.

The encryption key is stored outside the SQLite database and repository
(configured via ENCRYPTION_KEY_PATH or defaulting to LOCALAPPDATA).
"""

from __future__ import annotations

import base64
import os
import secrets
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings


def _resolve_writable_key_path(preferred_path: Path) -> Path:
    """Use configured key path outside DB/repo, falling back to OS temp dir if sandboxed."""
    candidates = [
        preferred_path,
        Path(tempfile.gettempdir()) / "business-twin-ai" / "demo.key",
    ]
    for candidate in candidates:
        try:
            candidate.parent.mkdir(parents=True, exist_ok=True)
            if candidate.exists():
                _ = candidate.read_text(encoding="utf-8")
                return candidate
            probe = candidate.parent / ".probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return candidate
        except OSError:
            continue
    raise PermissionError(f"No writable directory found for encryption key (tried {preferred_path}).")


def _load_or_create_key(key_path: Path) -> bytes:
    resolved = _resolve_writable_key_path(key_path)
    if resolved.exists():
        raw = base64.b64decode(resolved.read_text(encoding="utf-8").strip())
        if len(raw) != 32:
            raise ValueError("Encryption key must decode to 32 bytes (AES-256).")
        return raw
    key = secrets.token_bytes(32)
    resolved.write_text(base64.b64encode(key).decode("ascii"), encoding="utf-8")
    try:
        os.chmod(resolved, 0o600)
    except OSError:
        pass
    return key


def encrypt_payload(plaintext: str, aad_context: str) -> str:
    """Encrypt UTF-8 plaintext with AES-256-GCM, unique 96-bit nonce, and AAD."""
    settings = get_settings()
    key = _load_or_create_key(Path(settings.encryption_key_path))
    nonce = secrets.token_bytes(12)
    aes = AESGCM(key)
    ct = aes.encrypt(nonce, plaintext.encode("utf-8"), aad_context.encode("utf-8"))
    return "aesgcm:v1:" + base64.b64encode(nonce + ct).decode("ascii")


def decrypt_payload(ciphertext: str, aad_context: str) -> str:
    """Decrypt AES-256-GCM payload verifying AAD context."""
    if not ciphertext.startswith("aesgcm:v1:"):
        raise ValueError("Unsupported ciphertext envelope format.")
    settings = get_settings()
    key = _load_or_create_key(Path(settings.encryption_key_path))
    raw = base64.b64decode(ciphertext[len("aesgcm:v1:") :])
    nonce, ct = raw[:12], raw[12:]
    aes = AESGCM(key)
    pt = aes.decrypt(nonce, ct, aad_context.encode("utf-8"))
    return pt.decode("utf-8")
