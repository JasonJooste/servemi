"""``servemi-archive serve``: a compose file for nginx serving the archive read-only (MVP-V-016)."""

from __future__ import annotations

from pathlib import Path

__all__ = ["write_server_files"]

NGINX = """\
server {
    listen 80;
    root /usr/share/nginx/html;
    autoindex on;
    location ~ /\\. { deny all; }
}
"""


def write_server_files(archive: Path, port: int = 8080) -> tuple[Path, str]:
    """Write ``.server/compose.yaml`` and ``.server/nginx.conf``; returns the compose file and the command."""
    root = archive.resolve()
    server = root / ".server"
    server.mkdir(parents=True, exist_ok=True)
    (server / "nginx.conf").write_text(NGINX, encoding="utf-8")
    compose = server / "compose.yaml"
    compose.write_text(
        "services:\n"
        "  archive:\n"
        "    image: nginx:stable-alpine\n"
        "    ports:\n"
        f'      - "{port}:80"\n'
        "    volumes:\n"
        f"      - {root}:/usr/share/nginx/html:ro\n"
        f"      - {server / 'nginx.conf'}:/etc/nginx/conf.d/default.conf:ro\n",
        encoding="utf-8",
    )
    return compose, f"docker compose -f {compose} up -d"
