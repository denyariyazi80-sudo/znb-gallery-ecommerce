"""Generate an Argon2 password hash for the ZNB Gallery admin account.

Run from the backend directory after installing requirements:
    python scripts/generate_admin_hash.py

Copy the printed hash into the server's ADMIN_PASSWORD_HASH secret.
Do not commit the generated hash or your real credentials.
"""
from getpass import getpass

from pwdlib import PasswordHash


def main() -> None:
    password = getpass("New admin password: ")
    confirmation = getpass("Confirm admin password: ")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters.")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")
    print("\nADMIN_PASSWORD_HASH=" + PasswordHash.recommended().hash(password))


if __name__ == "__main__":
    main()
