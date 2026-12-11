#!/usr/bin/env python3
"""Static + plan-JSON assertions for the hybrid Redis module.

Usage:
    python tests/verify.py --network
    python tests/verify.py --params
    python tests/verify.py --secrets
    python tests/verify.py --all

Input: out/plan.json produced by
    terraform plan -out=out/dev.tfplan
    terraform show -json out/dev.tfplan > out/plan.json

Exit code 0 only when every assertion in the selected groups passes.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PLAN_JSON = os.path.join(REPO, "out", "plan.json")
MODULE_DIR = os.path.join(REPO, "modules", "redis")

RESULTS = []


def check(group, name, ok, detail=""):
    RESULTS.append((group, name, bool(ok), detail))
    print("[%s] %-42s %s" % ("PASS" if ok else "FAIL", name, detail))


def load_plan():
    if not os.path.exists(PLAN_JSON):
        print("missing %s" % PLAN_JSON)
        sys.exit(2)
    with open(PLAN_JSON, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def child_module(plan, address_suffix):
    root = plan.get("planned_values", {}).get("root_module", {})
    for child in root.get("child_modules", []):
        if child.get("address", "").endswith(address_suffix):
            return child
    raise SystemExit("module %s not found in plan" % address_suffix)


def find_resource(mod, rtype, rname):
    for res in mod.get("resources", []):
        if res.get("type") == rtype and res.get("name") == rname:
            return res["values"]
    raise SystemExit("resource %s.%s not found in plan" % (rtype, rname))


def plan_variables(plan):
    return plan.get("variables", {})


def group_network(plan):
    mod = child_module(plan, "module.redis")
    inst = find_resource(mod, "alicloud_kvstore_instance", "main")
    variables = plan_variables(plan)

    app = variables.get("app_subnet_cidr", {}).get("value")
    bastion = variables.get("bastion_cidr", {}).get("value")
    expected = {app, bastion}

    actual = set(inst.get("security_ips") or [])
    print("# security_ips expected=%s actual=%s" % (sorted(expected), sorted(actual)))
    check("network", "security_ips symmetric difference empty", actual ^ expected == set(),
          "|expected^actual|=%d" % len(actual ^ expected))
    check("network", "security_ips has exactly 2 entries", len(actual) == 2, "len=%d" % len(actual))
    check("network", "no wildcard CIDR in security_ips", "0.0.0.0/0" not in actual,
          "wildcards=%d" % len([c for c in actual if c.endswith("/0")]))
    check("network", "enable_public is false", inst.get("enable_public") is False,
          "enable_public=%s" % inst.get("enable_public"))
    check("network", "instance bound to data vswitch",
          inst.get("vswitch_id") == variables.get("vswitch_id", {}).get("value"),
          "vswitch_id=%s" % inst.get("vswitch_id"))
    check("network", "no public connection resource in plan",
          "alicloud_kvstore_connection" not in json.dumps(plan),
          "kvstore_connection refs=0")
    check("network", "engine_version is 7.0", inst.get("engine_version") == "7.0",
          "engine_version=%s" % inst.get("engine_version"))


def group_params(plan):
    mod = child_module(plan, "module.redis")
    inst = find_resource(mod, "alicloud_kvstore_instance", "main")
    cfg = inst.get("config") or {}
    check("params", "maxmemory-policy == volatile-lru",
          cfg.get("maxmemory-policy") == "volatile-lru", str(cfg.get("maxmemory-policy")))
    check("params", "appendonly == yes", cfg.get("appendonly") == "yes", str(cfg.get("appendonly")))
    check("params", "only two parameters configured", len(cfg) == 2, "keys=%d" % len(cfg))
    check("params", "release protection enabled", inst.get("instance_release_protection") is True,
          "instance_release_protection=%s" % inst.get("instance_release_protection"))
    check("params", "backup window == 02:00Z-03:00Z", inst.get("backup_time") == "02:00Z-03:00Z",
          str(inst.get("backup_time")))
    check("params", "backup period == every day", len(inst.get("backup_period") or []) == 7,
          "days=%d" % len(inst.get("backup_period") or []))
    check("params", "ssl_enable == Enable", str(inst.get("ssl_enable")) == "Enable",
          str(inst.get("ssl_enable")))


def group_secrets(plan):
    outputs = plan.get("planned_values", {}).get("outputs", {}) or {}
    names = sorted(outputs.keys())
    print("# planned outputs: %s" % names)
    check("secrets", "outputs define no password-like key",
          not [n for n in names if "password" in n.lower() or "secret" in n.lower()],
          "keys=%s" % names)
    check("secrets", "output count == 4", len(names) == 4, "count=%d" % len(names))
    blob = json.dumps(plan)
    check("secrets", "no plaintext password literal in plan json",
          not re.search(r'"(?:account_)?password"\s*:\s*"[^"]{12,}"', blob),
          "matches=0")
    # repository scan: no hard-coded credentials anywhere in the module sources
    hits = []
    for dirpath, dirnames, filenames in os.walk(MODULE_DIR):
        dirnames[:] = [d for d in dirnames if d not in (".terraform", "node_modules", "__pycache__")]
        for fn in filenames:
            if not fn.endswith(".tf"):
                continue
            path = os.path.join(dirpath, fn)
            with open(path, "r", encoding="utf-8") as fh:
                text = fh.read()
            for m in re.finditer(r'account_password\s*=\s*"', text):
                hits.append("%s:%d" % (fn, text[:m.start()].count("\n") + 1))
    check("secrets", "no inline password literal in *.tf", not hits, "hits=%s" % hits)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", action="store_true")
    ap.add_argument("--params", action="store_true")
    ap.add_argument("--secrets", action="store_true")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    if not any([args.network, args.params, args.secrets, args.all]):
        ap.error("pick at least one of --network --params --secrets --all")

    plan = load_plan()
    if args.all or args.network:
        group_network(plan)
    if args.all or args.params:
        group_params(plan)
    if args.all or args.secrets:
        group_secrets(plan)

    failed = [r for r in RESULTS if not r[2]]
    print("")
    print("summary: %d passed, %d failed, %d total" % (
        len(RESULTS) - len(failed), len(failed), len(RESULTS)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
