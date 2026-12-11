#!/usr/bin/env python3
"""Three-case redis-cli authentication check (AC2).

Environment:
    REDIS_HOST      private endpoint of the Redis instance
    REDIS_PORT      default 6379
    REDIS_DB        default 0
    REDIS_PASSWORD  account password
    REDIS_CLI       optional path to redis-cli

Cases:
    1. password + PING      -> PONG
    2. no password + PING   -> NOAUTH Authentication required.
    3. AUTH with a wrong password -> WRONGPASS / AUTH failed

The raw output is written to out/conn.log with the endpoint replaced by
<redis-host> and the password by <password> before it is stored.
Exit code 0 only when all three cases behave as expected.
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(REPO, "out", "conn.log")

HOST = os.environ.get("REDIS_HOST", "")
PORT = os.environ.get("REDIS_PORT", "6379")
DB = os.environ.get("REDIS_DB", "0")
PASSWORD = os.environ.get("REDIS_PASSWORD", "")
WRONG = "wrong-password-for-negative-test"

IPV4 = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")


def redis_cli():
    explicit = os.environ.get("REDIS_CLI")
    if explicit and os.path.exists(explicit):
        return explicit
    found = shutil.which("redis-cli")
    if found:
        return found
    for cand in (
        "/usr/bin/redis-cli",
        "/usr/local/bin/redis-cli",
    ):
        if os.path.exists(cand):
            return cand
    raise SystemExit("redis-cli not found; set REDIS_CLI (Windows: add the Redis install directory to PATH)")


def sanitize(text):
    if HOST:
        text = text.replace(HOST, "<redis-host>")
    if PASSWORD:
        text = text.replace(PASSWORD, "<password>")
    text = text.replace(WRONG, "<wrong-password>")
    text = IPV4.sub("<ip>", text)
    return text


def run(cli, args):
    proc = subprocess.run([cli] + args, capture_output=True)
    out = proc.stdout.decode("utf-8", "replace").strip()
    err = proc.stderr.decode("utf-8", "replace").strip()
    return proc.returncode, out, err


def main():
    if not HOST or not PASSWORD:
        raise SystemExit("REDIS_HOST and REDIS_PASSWORD are required")
    cli = redis_cli()
    base = ["-h", HOST, "-p", PORT]

    cases = [
        ("case1-with-password",
         base + ["-n", DB, "-a", PASSWORD, "PING"],
         base + ["-n", DB, "-a", "<password>", "PING"],
         ["PONG"]),
        ("case2-without-password",
         base + ["PING"],
         base + ["PING"],
         ["NOAUTH Authentication required"]),
        ("case3-wrong-password",
         base + ["AUTH", WRONG],
         base + ["AUTH", "<wrong-password>"],
         ["WRONGPASS", "AUTH failed", "invalid password"]),
    ]

    lines = [
        "# Redis authentication check (AC2)",
        "# Every value below is sanitized: the endpoint is <redis-host>, the password is <password>.",
        "# Instance under test: an equivalent managed Redis 7.x test instance (see README).",
        "# This repository delivers the Terraform module only; no cloud resource is created here.",
        "",
    ]
    passed = 0
    for name, real_args, shown_args, expects in cases:
        code, out, err = run(cli, real_args)
        raw = (out + "\n" + err).strip()
        clean = sanitize(raw)
        ok = any(e.lower() in raw.lower() for e in expects)
        lines.append("$ redis-cli " + " ".join(sanitize(a) for a in shown_args))
        for line in clean.splitlines():
            lines.append(line)
        lines.append("[%s] %s expected=%s exit=%d" % (
            "PASS" if ok else "FAIL", name, "|".join(expects), code))
        lines.append("")
        if ok:
            passed += 1

    lines.append("summary: %d passed, %d failed, %d total" % (passed, len(cases) - passed, len(cases)))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
