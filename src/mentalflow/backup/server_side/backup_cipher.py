"""Chiffrement des sauvegardes : AES-256-GCM, avec une clé tirée de ta phrase de passe par scrypt.

Format du fichier : en-tête lisible et version, coût de scrypt (1 octet), sel (16 octets), nonce (12 octets), puis la
base SQLite compressée (gzip) et chiffrée. L'en-tête entier est authentifié : un fichier modifié est refusé, et une
mauvaise phrase de passe aussi. Sans la phrase de passe, rien n'est récupérable : garde-la dans un gestionnaire de
mots de passe.
"""

from __future__ import annotations

import gzip
import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from mentalflow.backup.domain.models.backup_model import BackupError

MAGIC = b"MENTALFLOW-SAUVEGARDE-v1\n"
MIN_PASSPHRASE_LENGTH = 12
_SALT, _NONCE = 16, 12
_HEADER = len(MAGIC) + 1 + _SALT + _NONCE


def check_passphrase(passphrase: str) -> None:
    if len(passphrase) < MIN_PASSPHRASE_LENGTH:
        raise BackupError(
            f"Phrase de passe trop courte : au moins {MIN_PASSPHRASE_LENGTH} caractères "
            "(par exemple quatre mots au hasard)."
        )


def encrypt(data: bytes, passphrase: str, log2_n: int = 15) -> bytes:
    check_passphrase(passphrase)
    salt, nonce = os.urandom(_SALT), os.urandom(_NONCE)
    header = MAGIC + bytes([log2_n]) + salt + nonce
    return header + AESGCM(_key(passphrase, salt, log2_n)).encrypt(nonce, gzip.compress(data), header)


def decrypt(blob: bytes, passphrase: str) -> bytes:
    if not blob.startswith(MAGIC) or len(blob) <= _HEADER:
        raise BackupError("Ce fichier n'est pas une sauvegarde chiffrée de Mental Flow.")
    header = blob[:_HEADER]
    log2_n = header[len(MAGIC)]
    salt = header[len(MAGIC) + 1 : len(MAGIC) + 1 + _SALT]
    nonce = header[-_NONCE:]
    if not 10 <= log2_n <= 22:
        raise BackupError("Sauvegarde abîmée : en-tête illisible.")
    try:
        compressed = AESGCM(_key(passphrase, salt, log2_n)).decrypt(nonce, blob[_HEADER:], header)
    except InvalidTag:
        raise BackupError("Phrase de passe incorrecte, ou fichier abîmé.") from None
    return gzip.decompress(compressed)


def is_encrypted(path: Path) -> bool:
    with open(path, "rb") as handle:
        return handle.read(len(MAGIC)) == MAGIC


def _key(passphrase: str, salt: bytes, log2_n: int) -> bytes:
    return Scrypt(salt=salt, length=32, n=2**log2_n, r=8, p=1).derive(passphrase.encode("utf-8"))
