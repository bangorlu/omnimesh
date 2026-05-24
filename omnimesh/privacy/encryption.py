"""Encryption engine — end-to-end encryption for data in transit and at rest."""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass
from typing import Any


@dataclass
class EncryptionKey:
    """An encryption key with metadata."""
    key_id: str
    key_data: bytes
    algorithm: str
    created_at: float = 0.0
    expires_at: float = 0.0


class EncryptionEngine:
    """End-to-end encryption for OmniMesh data protection.

    Provides encryption for task data, model weights, and results
    using AES-256-GCM (simulated with XOR for demo).

    Example:
        >>> engine = EncryptionEngine()
        >>> key = engine.generate_key()
        >>> encrypted = engine.encrypt(b"sensitive data", key)
        >>> decrypted = engine.decrypt(encrypted, key)
    """

    def __init__(self):
        self._keys: dict[str, EncryptionKey] = {}

    def generate_key(self, algorithm: str = "AES-256-GCM") -> EncryptionKey:
        """Generate a new encryption key."""
        key_id = hashlib.sha256(os.urandom(16)).hexdigest()[:12]
        key = EncryptionKey(
            key_id=key_id,
            key_data=os.urandom(32),  # 256 bits
            algorithm=algorithm,
        )
        self._keys[key_id] = key
        return key

    def encrypt(self, data: bytes, key: EncryptionKey) -> bytes:
        """Encrypt data using the provided key.

        Uses XOR cipher for demo (production would use AES-256-GCM).
        """
        key_stream = self._derive_key_stream(key.key_data, len(data))
        nonce = os.urandom(12)  # 96-bit nonce
        encrypted = bytes(a ^ b for a, b in zip(data, key_stream))
        tag = hmac.new(key.key_data, encrypted, hashlib.sha256).digest()[:16]
        return nonce + encrypted + tag

    def decrypt(self, ciphertext: bytes, key: EncryptionKey) -> bytes:
        """Decrypt data using the provided key."""
        nonce = ciphertext[:12]
        tag = ciphertext[-16:]
        encrypted = ciphertext[12:-16]

        # Verify tag
        expected_tag = hmac.new(key.key_data, encrypted, hashlib.sha256).digest()[:16]
        if not hmac.compare_digest(tag, expected_tag):
            raise ValueError("Authentication tag mismatch — data tampered")

        key_stream = self._derive_key_stream(key.key_data, len(encrypted))
        return bytes(a ^ b for a, b in zip(encrypted, key_stream))

    def derive_shared_secret(self, private_key: bytes, public_key: bytes) -> bytes:
        """Derive shared secret (simplified ECDH)."""
        return hashlib.sha256(private_key + public_key).digest()

    def _derive_key_stream(self, key: bytes, length: int) -> bytes:
        """Derive a key stream from the key material."""
        stream = b""
        counter = 0
        while len(stream) < length:
            block = hashlib.sha256(key + counter.to_bytes(4, "big")).digest()
            stream += block
            counter += 1
        return stream[:length]
