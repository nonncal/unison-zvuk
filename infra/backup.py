"""Consistent PostgreSQL + private audio backup; restore only into an empty project."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRITERS = ["frontend", "api", "worker", "catalog-init", "transcoder", "storage"]
ARCHIVE = (
    "import sys,tarfile; t=tarfile.open(fileobj=sys.stdout.buffer,mode='w|'); "
    "t.add('/data',arcname='data'); t.close()"
)
EXTRACT = (
    "import sys,tarfile; t=tarfile.open(fileobj=sys.stdin.buffer,mode='r|'); "
    "t.extractall('/',filter='data')"
)


def digest(path: Path) -> str:
    checksum = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def read_env_value(env_file: Path, key: str) -> str | None:
    for line in env_file.read_text().splitlines():
        name, _, value = line.partition("=")
        if name == key:
            return value.strip().strip("'\"")
    return None


def write_metric(metrics_dir: Path, seconds: float) -> None:
    """Publish the node-exporter textfile metric atomically (readers never see a partial file)."""
    now = time.time()
    body = (
        "# HELP unison_backup_last_success_timestamp_seconds "
        "Unix time of the last successful backup.\n"
        "# TYPE unison_backup_last_success_timestamp_seconds gauge\n"
        f"unison_backup_last_success_timestamp_seconds {now:.0f}\n"
        "# HELP unison_backup_last_duration_seconds Duration of the last successful backup.\n"
        "# TYPE unison_backup_last_duration_seconds gauge\n"
        f"unison_backup_last_duration_seconds {seconds:.1f}\n"
    )
    metrics_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=metrics_dir, suffix=".tmp", delete=False) as file:
        file.write(body)
    os.chmod(file.name, 0o644)
    os.replace(file.name, metrics_dir / "unison_backup.prom")


def prune(directory: Path, keep: int) -> list[Path]:
    """Delete the oldest backup sets next to `directory`, keeping the newest `keep`.

    Only direct, non-symlink children of the same parent that hold a format-1 manifest.json
    are considered, and the set just written is never removed.
    """
    parent = directory.parent
    if parent == parent.parent or parent == Path.home():
        return []
    sets = []
    for child in parent.iterdir():
        if child.is_symlink() or not child.is_dir() or child.parent != parent:
            continue
        try:
            manifest = json.loads((child / "manifest.json").read_text())
            if manifest.get("format") == 1:
                sets.append((manifest["created_at"], child))
        except (OSError, ValueError, KeyError):
            continue
    sets.sort()
    removed = [child for _, child in sets[: max(len(sets) - keep, 0)] if child != directory]
    for child in removed:
        shutil.rmtree(child)
    return removed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--production", action="store_true")
    parser.add_argument(
        "--extra-file", type=Path, action="append", default=[], help="additional compose file"
    )
    parser.add_argument(
        "--keep",
        type=int,
        default=7,
        help="after a backup keep this many newest sets in the parent directory (0 keeps all)",
    )
    parser.add_argument(
        "--metrics-dir",
        type=Path,
        help="node-exporter textfile directory (default: METRICS_TEXTFILE_DIR from --env-file)",
    )
    parser.add_argument("action", choices=["backup", "restore"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    directory = args.directory.expanduser().resolve()
    if directory.is_relative_to(ROOT):
        parser.error("Backups must be outside the repository")
    command = [
        "docker",
        "compose",
        "--env-file",
        str(args.env_file.resolve()),
        "-p",
        args.project,
        "-f",
        str(ROOT / "compose.yaml"),
        "-f",
        str(ROOT / "compose.app.yaml"),
    ]
    if args.production:
        command += ["-f", str(ROOT / "compose.production.yaml")]
    for extra in args.extra_file:
        command += ["-f", str(extra.resolve())]
    if args.keep < 0:
        parser.error("--keep must not be negative")

    def run(*arguments: str, **kwargs: object) -> subprocess.CompletedProcess:
        return subprocess.run([*command, *arguments], cwd=ROOT, check=True, **kwargs)

    running = run(
        "ps", "--status", "running", "--services", capture_output=True, text=True
    ).stdout.split()
    if args.action == "backup":
        if "postgres" not in running or "storage" not in running:
            parser.error("Backup requires a running PostgreSQL and storage")
        directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        os.umask(0o077)
        started = time.monotonic()
        paused = [service for service in WRITERS if service in running]
        try:
            if paused:
                run("stop", "-t", "60", *paused)
            with (directory / "postgres.dump").open("xb") as file:
                run(
                    "exec",
                    "-T",
                    "postgres",
                    "sh",
                    "-c",
                    'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc',
                    stdout=file,
                )
            with (directory / "audio.tar").open("xb") as file:
                run("run", "--rm", "--no-deps", "-T", "audio-archive", "-c", ARCHIVE, stdout=file)
            metadata = {
                "format": 1,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "sha256": {
                    name: digest(directory / name) for name in ["postgres.dump", "audio.tar"]
                },
            }
            (directory / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
        finally:
            if paused:
                run("start", *paused)
        print(f"Backup completed: {directory}. Store the original runtime credentials separately.")
        metrics = args.metrics_dir or read_env_value(args.env_file, "METRICS_TEXTFILE_DIR")
        if metrics:
            write_metric(Path(metrics), time.monotonic() - started)
        else:
            print("No METRICS_TEXTFILE_DIR or --metrics-dir: backup metric not written")
        if args.keep:
            for old in prune(directory, args.keep):
                print(f"Removed old backup set: {old}")
    else:
        if any(service in running for service in WRITERS):
            parser.error(
                "Restore requires an empty, stopped target project; use a new project name"
            )
        manifest = json.loads((directory / "manifest.json").read_text())
        if manifest.get("format") != 1:
            parser.error("Unsupported backup format")
        for name in ["postgres.dump", "audio.tar"]:
            if digest(directory / name) != manifest["sha256"][name]:
                parser.error(f"Checksum mismatch: {name}")
        run("up", "-d", "--wait", "postgres")
        tables = run(
            "exec",
            "-T",
            "postgres",
            "sh",
            "-c",
            'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc '
            "\"SELECT count(*) FROM information_schema.tables WHERE table_schema='public'\"",
            capture_output=True,
            text=True,
        ).stdout.strip()
        if tables != "0":
            parser.error("Target PostgreSQL is not empty; refusing to overwrite data")
        run(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "audio-archive",
            "-c",
            "from pathlib import Path; assert not any(Path('/data').iterdir()), "
            "'Target audio volume is not empty'",
        )
        with (directory / "audio.tar").open("rb") as file:
            run("run", "--rm", "--no-deps", "-T", "audio-archive", "-c", EXTRACT, stdin=file)
        with (directory / "postgres.dump").open("rb") as file:
            run(
                "exec",
                "-T",
                "postgres",
                "sh",
                "-c",
                'exec pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --exit-on-error',
                stdin=file,
            )
        print("Restore completed. Start the target stack with the original runtime credentials.")


if __name__ == "__main__":
    main()
