"""SQLite offline backup and restore. Always use a new destination."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path


def copy(source, target, restore=False):
    source, target = Path(source), Path(target)
    if not source.is_file():
        raise FileNotFoundError
    os.close(os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    try:
        with (
            closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src,
            closing(sqlite3.connect(target)) as dst,
        ):
            src.backup(dst)
            if dst.execute("pragma integrity_check").fetchone() != ("ok",):
                raise ValueError("Integrity failure")
            if restore:
                with dst:
                    dst.execute("delete from sessions")
                    dst.execute("delete from connections where id='business'")
                    dst.execute(
                        "update owners set settings=json_set(settings,'$.stop',json('true'),'$.platforms',json('[]'))"
                    )
                    dst.execute(
                        "update events set state='cancelled',body='{}' where state in ('received','queued','draft','awaiting_review')"
                    )
                    dst.execute(
                        "update outbox set state='cancelled' where state in ('pending','dispatching')"
                    )
    except Exception:
        target.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("target")
    parser.add_argument("--restore", action="store_true")
    args = parser.parse_args()
    copy(args.source.resolve(), args.target, args.restore)
