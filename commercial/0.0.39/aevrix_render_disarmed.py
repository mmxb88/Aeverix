"""Disarmed Render preflight; deliberately no payment or credential adapter."""
import argparse
import json
import os
import secrets
import stat
import sys
from pathlib import Path

SERVICE = "srv-dc69lbh5efls73avjf50"
DISK = Path("/var/data")
DIRNAME = "aevrix-live-v1"
RESULT = b'{"ready":true,"checkout_enabled":false,"webhook_enabled":false}\n'


def check_environment(env):
    if (env.get("RENDER") != "true" or env.get("RENDER_SERVICE_ID") != SERVICE
            or env.get("RENDER_SERVICE_TYPE") != "pserv"):
        raise ValueError("Render target")
    if any(v and ("STRIPE" in k.upper() or k.upper().startswith(
            ("AEVRIX_SANDBOX_", "AEVRIX_LIVE_"))) for k,v in env.items()):
        raise ValueError("commercial environment present")


def check_disk(disk=DISK, *, mounted=Path.is_mount):
    # Probe only the newly reserved directory, not any Sandbox or existing DB.
    root = disk / DIRNAME
    if not mounted(disk) or root.resolve(strict=True) != root:
        raise ValueError("incorrect persistent volume")
    dirfd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    name = "preflight-" + secrets.token_hex(16)
    created = False
    try:
        st = os.fstat(dirfd)
        if (st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != 0o700
                or st.st_dev != disk.stat().st_dev):
            raise ValueError("incorrect directory policy")
        val = secrets.token_bytes(32)
        fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=dirfd)
        created = True
        with os.fdopen(fd, "r+b") as f:
            f.write(val)
            f.flush()
            os.fsync(f.fileno())
            f.seek(0)
            if f.read() != val:
                raise OSError("persistent probe readback")
    finally:
        try:
            if created:
                os.unlink(name, dir_fd=dirfd)
                os.fsync(dirfd)
        finally:
            os.close(dirfd)


def application(environ, start_response):
    allowed = (environ.get("REQUEST_METHOD") == "GET"
               and environ.get("PATH_INFO") == "/healthz"
               and not environ.get("QUERY_STRING"))
    body = RESULT if allowed else b""
    start_response("200 OK" if allowed else "404 Not Found",
                   [("Content-Type","application/json"),
                    ("Cache-Control","no-store"), ("Content-Length",str(len(body)))])
    return [body]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", required=True)
    parser.parse_args()
    try:
        check_environment(os.environ)
        check_disk()
    except (OSError, ValueError):
        print("AEVRIX_DISARMED_CHECK denied", file=sys.stderr)
        return 3
    print("AEVRIX_DISARMED_CHECK " + RESULT.decode().strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
