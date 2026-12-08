"""Create deployment credentials outside the checkout; Python standard library only."""

import argparse
import base64
import os
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit

BLACKHOLE_CONFIG = """# Alerts are received but not delivered. Re-run infra/configure.py with
# --telegram-chat-id to deliver them to Telegram.
route:
  receiver: blackhole
receivers:
  - name: blackhole
"""

TELEGRAM_CONFIG = """route:
  receiver: telegram
  group_by: [alertname]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
receivers:
  - name: telegram
    telegram_configs:
      - bot_token_file: /etc/alertmanager/telegram.token
        chat_id: {chat_id}
        send_resolved: true
"""


def read_telegram_token(token_file: Path | None) -> str:
    token = (
        token_file.expanduser().read_text().strip()
        if token_file
        else os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    )
    if not re.fullmatch(r"\d+:[A-Za-z0-9_-]+", token):
        raise ValueError(
            "Telegram token missing or malformed: use --telegram-token-file or TELEGRAM_BOT_TOKEN"
        )
    return token


def write_alerting(directory: Path, chat_id: str | None, token: str | None) -> None:
    """Write Alertmanager config; only the alerting files are ever replaced."""
    alerting = directory / "alertmanager"
    alerting.mkdir(mode=0o755, exist_ok=True)
    config = TELEGRAM_CONFIG.format(chat_id=int(chat_id)) if chat_id else BLACKHOLE_CONFIG
    (alerting / "alertmanager.yml").write_text(config)
    if token:
        # Bind-mounted into a non-root container; the private parent directory protects it.
        with (alerting / "telegram.token").open("w") as file:
            os.chmod(file.name, 0o644)
            file.write(token + "\n")
    # Node exporter reads backup metrics from here; the backup script writes into it.
    (directory / "textfile").mkdir(mode=0o755, exist_ok=True)


def update_existing(directory: Path, chat_id: str | None, token: str | None) -> None:
    """Add alerting to an existing runtime directory without touching any secret."""
    env_file = directory / "compose.env"
    if not env_file.is_file():
        raise ValueError(f"{directory} exists but has no compose.env")
    if chat_id or not (directory / "alertmanager" / "alertmanager.yml").exists():
        write_alerting(directory, chat_id, token)
    else:
        # Keep an existing (possibly Telegram) config; just make sure the metrics dir exists.
        (directory / "textfile").mkdir(mode=0o755, exist_ok=True)
    present = {line.split("=", 1)[0] for line in env_file.read_text().splitlines()}
    additions = {
        "ALERTMANAGER_CONFIG_DIR": str(directory / "alertmanager"),
        "METRICS_TEXTFILE_DIR": str(directory / "textfile"),
    }
    with env_file.open("a") as file:
        file.write("".join(f"{k}='{v}'\n" for k, v in additions.items() if k not in present))
    print(f"Updated alerting in {directory} (existing credentials untouched)")


def configure(
    directory: Path,
    origin: str,
    telegram_chat_id: str | None = None,
    telegram_token: str | None = None,
    update_alerting: bool = False,
) -> None:
    directory = directory.expanduser().resolve()
    repository = Path(__file__).resolve().parents[1]
    if directory.is_relative_to(repository):
        raise ValueError("Runtime configuration must be outside the repository")
    if telegram_chat_id and not re.fullmatch(r"-?\d+", telegram_chat_id):
        raise ValueError("Telegram chat id must be an integer")
    if bool(telegram_chat_id) != bool(telegram_token):
        raise ValueError("Telegram needs both a chat id and a bot token")
    if directory.exists() and (telegram_chat_id or update_alerting):
        update_existing(directory, telegram_chat_id, telegram_token)
        return
    address = urlsplit(origin)
    local = address.hostname in {"localhost", "127.0.0.1"}
    if (
        address.scheme not in {"http", "https"}
        or not address.hostname
        or address.path
        or address.query
        or address.fragment
        or address.username
        or address.password
        or not re.fullmatch(r"[A-Za-z0-9.-]+", address.hostname)
        or (not local and (address.scheme != "https" or address.port is not None))
        or any(c in str(directory) for c in "\n\r'$#")
    ):
        raise ValueError("Use http://localhost:8080 locally or https://your-domain on a server")
    # Never overwrite credentials: rotating these keys invalidates existing sessions/invites.
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    password = secrets.token_hex(24)
    token = secrets.token_urlsafe(48)
    values = {
        "ENVIRONMENT": "development" if local else "production",
        "APP_ORIGIN": origin,
        "APP_HOST": address.hostname,
        "HTTP_PORT": str(address.port or (443 if address.scheme == "https" else 80)),
        "POSTGRES_USER": "unison",
        "POSTGRES_DB": "unison",
        "POSTGRES_PASSWORD": password,
        "DATABASE_URL": f"postgresql+asyncpg://unison:{password}@localhost:5432/unison",
        "REDIS_URL": "redis://localhost:6379/0",
        "SESSION_SECRET": secrets.token_urlsafe(48),
        "INVITE_ENCRYPTION_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        "S3_ENDPOINT": "http://localhost:9000",
        "S3_PUBLIC_ENDPOINT": origin,
        "S3_BUCKET": "unison-audio",
        "S3_REGION": "us-east-1",
        "S3_ACCESS_KEY": secrets.token_hex(12),
        "S3_SECRET_KEY": secrets.token_urlsafe(48),
        "METRICS_TOKEN": token,
        "METRICS_TOKEN_FILE": str(directory / "metrics.token"),
        "GRAFANA_PASSWORD_FILE": str(directory / "grafana.password"),
        "TLS_CERT_DIR": str(directory / "tls"),
        "GROQ_API_KEY": "",
        "GROQ_LLM_MODEL": "",
        "GROQ_TIMEOUT_SECONDS": "",
        "ALERTMANAGER_CONFIG_DIR": str(directory / "alertmanager"),
        "METRICS_TEXTFILE_DIR": str(directory / "textfile"),
    }
    with (directory / "compose.env").open("x") as file:
        os.chmod(file.name, 0o600)
        file.write("".join(f"{key}='{value}'\n" for key, value in values.items()))
    for name, value in [("metrics.token", token), ("grafana.password", secrets.token_urlsafe(32))]:
        with (directory / name).open("x") as file:
            # File secrets are bind-mounted, so container UIDs need read permission.
            # The host's parent directory is private (0700).
            os.chmod(file.name, 0o644)
            file.write(value + "\n")
    (directory / "tls").mkdir(mode=0o700)
    write_alerting(directory, telegram_chat_id, telegram_token)
    print(f"Created {directory / 'compose.env'} (credentials are not displayed)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--origin", default="http://localhost:8080")
    parser.add_argument("--telegram-chat-id", help="Deliver alerts to this Telegram chat")
    parser.add_argument(
        "--telegram-token-file",
        type=Path,
        help="File with the bot token (or TELEGRAM_BOT_TOKEN); never pass a token as an argument",
    )
    parser.add_argument(
        "--update-alerting",
        action="store_true",
        help="Existing runtime directory: add alerting/backup-metric settings, keep all secrets",
    )
    args = parser.parse_args()
    try:
        token = read_telegram_token(args.telegram_token_file) if args.telegram_chat_id else None
        configure(args.output, args.origin, args.telegram_chat_id, token, args.update_alerting)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Configuration failed: {error}\n")
