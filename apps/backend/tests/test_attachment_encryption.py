"""Attachment bytes are encrypted at rest, and a wrong key fails rather than misreads."""
import base64

import pytest

from app.services import attachment_crypto
from app.services.attachment_crypto import MAGIC, EncryptionError, decrypt, encrypt
from app.services.storage_service import AttachmentError, StorageService

PLAINTEXT = b"%PDF-1.4 the quarterly numbers are 41,000 and 39,500"
DATA_URL = "data:application/pdf;base64," + base64.b64encode(PLAINTEXT).decode()


@pytest.fixture()
def storage(monkeypatch, tmp_path):
    monkeypatch.setattr("app.services.storage_service.STORAGE_DIR", tmp_path)
    monkeypatch.setenv("TEAMOS_STORAGE_KEY", "a-real-storage-key-for-this-test")
    return StorageService()


def test_the_file_on_disk_does_not_contain_the_plaintext(storage):
    attachment = storage.store_data_url("ws-1", "ctx-1", "user-1", DATA_URL)
    on_disk = attachment.path.read_bytes()

    assert on_disk.startswith(MAGIC)
    assert PLAINTEXT not in on_disk
    assert b"quarterly" not in on_disk
    # The record still reports the real size, because that is what the limit is about.
    assert attachment.byte_size == len(PLAINTEXT)


def test_the_bytes_come_back_intact(storage):
    attachment = storage.store_data_url("ws-1", "ctx-1", "user-1", DATA_URL)
    raw, mime = storage.read(attachment.attachment_id, "ws-1")
    assert raw == PLAINTEXT
    assert mime == "application/pdf"


def test_each_file_gets_its_own_nonce(storage):
    first = storage.store_data_url("ws-1", "ctx-1", "user-1", DATA_URL)
    second = storage.store_data_url("ws-1", "ctx-1", "user-1", DATA_URL)
    assert first.path.read_bytes() != second.path.read_bytes()
    assert storage.read(first.attachment_id, "ws-1")[0] == storage.read(second.attachment_id, "ws-1")[0]


def test_a_different_key_cannot_read_the_file(storage, monkeypatch):
    attachment = storage.store_data_url("ws-1", "ctx-1", "user-1", DATA_URL)
    monkeypatch.setenv("TEAMOS_STORAGE_KEY", "a-different-key")
    with pytest.raises(AttachmentError) as raised:
        storage.read(attachment.attachment_id, "ws-1")
    assert "different key" in str(raised.value)


def test_a_tampered_file_fails_instead_of_returning_other_bytes():
    blob = bytearray(encrypt(b"original"))
    blob[-1] ^= 0x01
    with pytest.raises(EncryptionError):
        decrypt(bytes(blob))


def test_a_plaintext_file_from_before_encryption_is_refused(storage, tmp_path):
    # This is the shape the old code wrote: raw bytes, no header.
    attachment = storage.store_data_url("ws-1", "ctx-1", "user-1", DATA_URL)
    attachment.path.write_bytes(PLAINTEXT)
    with pytest.raises(AttachmentError) as raised:
        storage.read(attachment.attachment_id, "ws-1")
    assert "unencrypted" in str(raised.value)


def test_the_key_is_not_the_token_secret_itself(monkeypatch):
    monkeypatch.setenv("TEAMOS_JWT_SECRET", "token-secret")
    monkeypatch.delenv("TEAMOS_STORAGE_KEY", raising=False)
    derived = attachment_crypto.storage_key()
    assert len(derived) == 32
    assert derived != b"token-secret"

    monkeypatch.setenv("TEAMOS_STORAGE_KEY", "a-real-storage-key")
    assert attachment_crypto.storage_key() != derived
