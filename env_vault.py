"""Password-protected .env vault for InstaCheck (PBKDF2-HMAC-SHA256 + Fernet).

Lets you safely store an encrypted .env.enc in GitHub so teammates can unzip,
run start.bat / start.ps1, enter the shared password once, and run the app.
"""
from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import json
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

ROOT = Path(__file__).resolve().parent
ITERATIONS = 600_000


def _derive_key(password: str, salt: bytes, iterations: int = ITERATIONS) -> bytes:
    raw = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, dklen=32)
    return base64.urlsafe_b64encode(raw)


def encrypt_file(src: Path, dst: Path, password: str) -> None:
    if not password:
        raise ValueError("Password cannot be empty.")
    salt = os.urandom(16)
    key = _derive_key(password, salt, ITERATIONS)
    token = Fernet(key).encrypt(src.read_bytes())
    payload = {"v": 1, "kdf": "pbkdf2-sha256", "iterations": ITERATIONS, "salt": base64.b64encode(salt).decode("ascii"), "token": token.decode("ascii")}
    dst.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def decrypt_file(src: Path, dst: Path, password: str) -> None:
    data = json.loads(src.read_text(encoding="utf-8"))
    salt = base64.b64decode(data["salt"])
    iterations = int(data.get("iterations", ITERATIONS))
    key = _derive_key(password, salt, iterations)
    plaintext = Fernet(key).decrypt(data["token"].encode("ascii"))
    dst.write_bytes(plaintext)


def main() -> int:
    parser = argparse.ArgumentParser(description="Encrypt or decrypt InstaCheck .env file.")
    parser.add_argument("action", choices=["encrypt", "decrypt"])
    parser.add_argument("--env", default=str(ROOT / ".env"))
    parser.add_argument("--vault", default=str(ROOT / ".env.enc"))
    parser.add_argument("--password", default=None)
    args = parser.parse_args()

    env_path = Path(args.env)
    vault_path = Path(args.vault)

    if args.action == "encrypt":
        if not env_path.exists():
            print(f"Error: {env_path} not found.")
            return 1
        pw = args.password if args.password is not None else getpass.getpass("Choose a password to lock .env.enc: ")
        if args.password is None:
            confirm = getpass.getpass("Confirm password: ")
            if pw != confirm:
                print("Passwords do not match.")
                return 1
        try:
            encrypt_file(env_path, vault_path, pw)
            print(f"Encrypted -> {vault_path}")
            return 0
        except Exception as exc:
            print(f"Encryption failed: {exc}")
            return 1

    if not vault_path.exists():
        print(f"Error: {vault_path} not found.")
        return 1
    for attempt in range(3):
        pw = args.password if args.password is not None else getpass.getpass("Enter InstaCheck password to unlock API keys: ")
        try:
            decrypt_file(vault_path, env_path, pw)
            print(f"Unlocked -> {env_path}")
            return 0
        except InvalidToken:
            print("Wrong password. Please try again.")
            if args.password is not None:
                return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
