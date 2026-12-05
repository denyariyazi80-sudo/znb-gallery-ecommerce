"""Create a consistent SQLite backup using SQLite's online backup API."""
import argparse
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup the ZNB Gallery SQLite database.")
    parser.add_argument("--database", default="znb_gallery.db", help="Path to source SQLite database")
    parser.add_argument("--output", default=None, help="Destination .db file")
    args = parser.parse_args()

    source = Path(args.database).expanduser().resolve()
    if not source.is_file():
        raise SystemExit(f"Database file not found: {source}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = Path(args.output).expanduser().resolve() if args.output else source.with_name(f"{source.stem}-backup-{stamp}.db")
    if destination.exists():
        raise SystemExit(f"Refusing to overwrite existing backup: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)

    try:
        with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as source_conn:
            with sqlite3.connect(destination) as backup_conn:
                source_conn.backup(backup_conn)
                result = backup_conn.execute("PRAGMA integrity_check").fetchone()
                if not result or result[0] != "ok":
                    raise RuntimeError(f"Backup integrity check failed: {result}")
    except Exception:
        if destination.exists():
            destination.unlink()
        raise

    print(f"Backup created and verified: {destination}")


if __name__ == "__main__":
    main()
