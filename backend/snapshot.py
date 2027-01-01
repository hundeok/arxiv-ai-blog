"""Create or restore a validated ArXiv Desk snapshot. Never run downloaded code."""
import argparse
import fcntl
import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from archive_integrity import read_archive, verify_snapshot

REMOTE = "https://github.com/hundeok/arxiv-ai-blog.git"
SITE = "https://arxiv-ai-blog.vercel.app"
LIMIT = 2_000_000_000
DEFAULT = Path.home() / "Backups" / "ArXivDesk"


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def unpack(source, root):
    size = 0
    with zipfile.ZipFile(source) as archive:
        for entry in archive.infolist():
            parts = entry.filename.rstrip("/").split("/")
            mode = entry.external_attr >> 16
            size += entry.file_size
            if (any(part.casefold() in {"", ".", "..", ".git"} for part in parts)
                    or "\\" in entry.filename or stat.S_ISLNK(mode) or size > LIMIT):
                raise ValueError("unsafe or oversized archive entry")
            path = root.joinpath(*parts)
            if entry.is_dir():
                path.mkdir(parents=True, exist_ok=True)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as src, path.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            if mode & 0o111:
                path.chmod(0o700)


def check(root):
    stats = verify_snapshot(root, SITE)
    state = root / "backend" / "state"
    ledger = read_archive(state / "cost-ledger.json")
    if ledger["version"] != 1 or not ledger["days"]:
        raise ValueError("missing cost history")
    for path in (root / "frontend/public/content").glob("*.json"):
        read_archive(path)
    for path in state.glob("*.json"):
        read_archive(path)
    for name in ("backend/pipeline.py", "backend/requirements.txt", "frontend/package-lock.json",
                 "frontend/src/App.jsx", "frontend/public/content/pipeline-status.json"):
        if not (root / name).is_file():
            raise ValueError("missing required source file")
    return stats


def restore(snapshot, destination):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("restore requires a new destination")
    manifest = read_archive(snapshot / "manifest.json")
    archive = snapshot / "source.zip"
    if manifest["version"] != 1 or digest(archive) != manifest["sha256"]:
        raise ValueError("snapshot checksum mismatch")
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        root = Path(temp) / "restore"
        root.mkdir()
        unpack(archive, root)
        if check(root) != manifest["counts"]:
            raise ValueError("archive counts mismatch")
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("restore destination appeared")
        root.rename(destination)
    return manifest


def git(repo, *args):
    return subprocess.check_output(["git", "-c", "core.fsmonitor=false", *args], cwd=repo,
                                   text=True, timeout=180, env={**os.environ, "GIT_TERMINAL_PROMPT": "0",
                                   "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}).strip()


def backup(folder, remote):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink():
        raise ValueError("backup directory must not be a symlink")
    with (folder / ".lock").open("a") as lock, tempfile.TemporaryDirectory(dir=folder) as temp:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        scratch = Path(temp)
        if remote:
            git(scratch, "clone", "--quiet", "--depth=1", "--single-branch", "--branch=main",
                "--bare", REMOTE, "source.git")
            repo = scratch / "source.git"
        else:
            repo = Path(__file__).resolve().parents[1]
        commit = git(repo, "rev-parse", "--verify", "HEAD^{commit}")
        final = folder / commit
        if final.exists():
            manifest = restore(final, scratch / "verify")
            if manifest["commit"] != commit:
                raise ValueError("snapshot identity mismatch")
            return manifest
        stage = scratch / "snapshot"
        stage.mkdir()
        zip_path = stage / "source.zip"
        git(repo, "archive", "--format=zip", "--output=" + str(zip_path), commit)
        if sum(f.stat().st_size for f in folder.glob("*/source.zip")) + zip_path.stat().st_size > LIMIT:
            raise RuntimeError("snapshot storage limit reached; preserve existing copies")
        root = scratch / "check"
        root.mkdir()
        unpack(zip_path, root)
        manifest = dict(version=1, commit=commit, sha256=digest(zip_path), counts=check(root),
                        created_at=datetime.now(timezone.utc).isoformat(), bytes=zip_path.stat().st_size)
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        stage.rename(final)
        return manifest


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    create = sub.add_parser("backup")
    create.add_argument("--remote", action="store_true", help="read public main instead of local HEAD")
    create.add_argument("--folder", type=Path, default=DEFAULT)
    recover = sub.add_parser("restore")
    recover.add_argument("snapshot", type=Path)
    recover.add_argument("destination", type=Path)
    args = parser.parse_args()
    result = backup(args.folder.absolute(), args.remote) if args.action == "backup" else restore(
        args.snapshot, args.destination)
    print(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(), **result}))
