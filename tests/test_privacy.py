"""Tests for privacy and encryption."""

import pytest
from omnimesh.privacy.tee import TEEManager, TEEMode
from omnimesh.privacy.encryption import EncryptionEngine


class TestTEE:
    def test_create_enclave(self):
        tee = TEEManager(TEEMode.SIMULATION)
        eid = tee.create_enclave(model_path="model.bin")
        assert eid in [e["id"] for e in tee.list_enclaves()]

    def test_attestation(self):
        tee = TEEManager(TEEMode.SIMULATION)
        eid = tee.create_enclave()
        att = tee.attest(eid)
        assert att.verify()

    def test_destroy_enclave(self):
        tee = TEEManager(TEEMode.SIMULATION)
        eid = tee.create_enclave()
        assert tee.destroy_enclave(eid)
        assert len(tee.list_enclaves()) == 0


class TestEncryption:
    def test_encrypt_decrypt(self):
        engine = EncryptionEngine()
        key = engine.generate_key()
        data = b"Hello, OmniMesh!"
        encrypted = engine.encrypt(data, key)
        decrypted = engine.decrypt(encrypted, key)
        assert decrypted == data

    def test_tamper_detection(self):
        engine = EncryptionEngine()
        key = engine.generate_key()
        encrypted = engine.encrypt(b"secret", key)
        tampered = bytearray(encrypted)
        tampered[15] ^= 0xFF
        with pytest.raises(ValueError, match="tampered"):
            engine.decrypt(bytes(tampered), key)
