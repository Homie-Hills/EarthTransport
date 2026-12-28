"""Validate a stopped SQLite save while staging a private copy on a second disk."""

import hashlib
import os
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path


def quick_check(source):
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        if db.execute("pragma quick_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite quick check failed")


def fingerprint(source):
    s = source.stat()
    for suffix in ("-wal", "-journal"):
        if Path(str(source) + suffix).exists():
            raise ValueError("Save has a pending journal")
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


def stage(source, dest):
    if dest.suffix != ".partial" or dest.is_symlink():
        raise ValueError("Use a fresh path ending in .partial")
    source = source.resolve(strict=True)
    original = fingerprint(source)
    with ThreadPoolExecutor(max_workers=1) as pool:
        check = pool.submit(quick_check, source)
        digest = hashlib.sha256()
        with source.open("rb") as reader, dest.open("xb") as writer:
            while data := reader.read(4 * 1024 * 1024):
                writer.write(data)
                digest.update(data)
            writer.flush()
            os.fsync(writer.fileno())
        print("Copy complete, verifying staged save", file=sys.stderr, flush=True)
        with dest.open("rb") as reader:
            copied = hashlib.file_digest(reader, "sha256")
        check.result()
    if fingerprint(source) != original or copied.digest() != digest.digest():
        raise ValueError("Save changed during copy or did not match SHA256")
    return copied.hexdigest().upper()


if __name__ == "__main__":
    print(stage(Path(sys.argv[1]), Path(sys.argv[2])))
