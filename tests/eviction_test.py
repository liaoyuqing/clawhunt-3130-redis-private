#!/usr/bin/env python3
"""Eviction behaviour test for the volatile-lru policy (AC3 supporting evidence).

Boots a throw-away local redis-server with maxmemory 8mb and
maxmemory-policy volatile-lru, fills it with:

    50    queue: keys, no TTL      -> must survive eviction
    20000 cache: keys, 60s TTL     -> must be evicted once memory is full

Then asserts queue: == 50/50 and cache: < 20000, and records the real
counters in out/eviction.log.

Environment:
    REDIS_SERVER  path to redis-server (optional)
    EVICTION_PORT default 6390
Requires: pip install redis
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

try:
    import redis
except ImportError:
    raise SystemExit("pip install redis")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(REPO, "out", "eviction.log")

PORT = int(os.environ.get("EVICTION_PORT", "6390"))
QUEUE_KEYS = 50
CACHE_KEYS = 20000
VALUE = "x" * 600


def redis_server_binary():
    explicit = os.environ.get("REDIS_SERVER")
    if explicit and os.path.exists(explicit):
        return explicit
    found = shutil.which("redis-server")
    if found:
        return found
    for cand in (
        r"C:\Program Files\Redis\redis-server.exe",
        "/usr/bin/redis-server",
        "/usr/local/bin/redis-server",
    ):
        if os.path.exists(cand):
            return cand
    raise SystemExit("redis-server not found; set REDIS_SERVER")


def wait_ready(client, seconds=15):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            client.ping()
            return True
        except Exception:
            time.sleep(0.3)
    return False


def count_prefix(client, prefix):
    n = 0
    for _key in client.scan_iter(match=prefix + "*", count=1000):
        n += 1
    return n


def main():
    binary = redis_server_binary()
    workdir = tempfile.mkdtemp(prefix="redis-evict-")
    conf = os.path.join(workdir, "redis-evict.conf")
    with open(conf, "w", encoding="ascii") as fh:
        fh.write("port %d\n" % PORT)
        fh.write("maxmemory 8mb\n")
        fh.write("maxmemory-policy volatile-lru\n")
        fh.write("save \"\"\n")
        fh.write("appendonly no\n")
        fh.write("logfile \"\"\n")

    proc = subprocess.Popen([binary, conf], cwd=workdir,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    client = redis.Redis(port=PORT, socket_connect_timeout=5, decode_responses=True)

    lines = []
    passed = 0
    total = 0
    try:
        if not wait_ready(client):
            raise SystemExit("redis-server did not become ready on port %d" % PORT)

        client.flushall()
        # 1) queue: keys carry no TTL and therefore are not eviction candidates.
        for i in range(QUEUE_KEYS):
            client.set("queue:job:%d" % i, VALUE)

        # 2) cache: keys carry a 60s TTL and fill memory past the 8mb limit.
        pipe = client.pipeline(transaction=False)
        for i in range(CACHE_KEYS):
            pipe.set("cache:item:%d" % i, VALUE, ex=60)
            if i % 500 == 499:
                pipe.execute()
        pipe.execute()

        info_mem = client.info("memory")
        info_stats = client.info("stats")
        cfg_maxmemory = client.config_get("maxmemory").get("maxmemory", "n/a")
        cfg_policy = client.config_get("maxmemory-policy").get("maxmemory-policy", "n/a")
        queue_left = count_prefix(client, "queue:")
        cache_left = count_prefix(client, "cache:")
        dbsize = client.dbsize()

        lines.append("# volatile-lru eviction test (real run, local throw-away instance)")
        lines.append("maxmemory          = %s bytes (CONFIG GET)" % cfg_maxmemory)
        lines.append("maxmemory-policy   = %s (CONFIG GET)" % cfg_policy)
        lines.append("used_memory        = %s" % info_mem.get("used_memory_human", "n/a"))
        lines.append("evicted_keys       = %d" % info_stats["evicted_keys"])
        lines.append("dbsize             = %d" % dbsize)
        lines.append("queue: keys written= %d, still present = %d" % (QUEUE_KEYS, queue_left))
        lines.append("cache: keys written= %d, still present = %d" % (CACHE_KEYS, cache_left))
        lines.append("")

        total += 1
        ok = queue_left == QUEUE_KEYS
        passed += 1 if ok else 0
        lines.append("[%s] queue: keys all survive (no TTL => not volatile)" % ("PASS" if ok else "FAIL"))

        total += 1
        ok = cache_left < CACHE_KEYS
        passed += 1 if ok else 0
        lines.append("[%s] cache: keys partially evicted (%d < %d)" % (
            "PASS" if ok else "FAIL", cache_left, CACHE_KEYS))

        total += 1
        ok = info_stats["evicted_keys"] > 0
        passed += 1 if ok else 0
        lines.append("[%s] evicted_keys > 0 (%d)" % ("PASS" if ok else "FAIL", info_stats["evicted_keys"]))

        total += 1
        ok = cfg_policy == "volatile-lru"
        passed += 1 if ok else 0
        lines.append("[%s] policy in effect is volatile-lru" % ("PASS" if ok else "FAIL"))
    finally:
        try:
            client.shutdown(nosave=True)
        except Exception:
            pass
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        shutil.rmtree(workdir, ignore_errors=True)

    lines.append("")
    lines.append("summary: %d passed, %d failed, %d total" % (passed, total - passed, total))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
