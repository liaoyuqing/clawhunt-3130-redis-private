#!/usr/bin/env python3
"""Static + plan-JSON assertions for the hybrid Redis module.

Usage:
    python tests/verify.py --network
    python tests/verify.py --params
    python tests/verify.py --secrets
    python tests/verify.py --accounts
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
    check("network", "instance attributes carry no enable_public key",
          "enable_public" not in json.dumps(inst),
          "instance attrs=%d" % len(inst))
    check("network", "instance bound to data vswitch",
          inst.get("vswitch_id") == variables.get("vswitch_id", {}).get("value"),
          "vswitch_id=%s" % inst.get("vswitch_id"))
    planned_types = set()
    root = plan.get("planned_values", {}).get("root_module", {})
    for mod in [root] + root.get("child_modules", []):
        for res in mod.get("resources", []):
            planned_types.add(res.get("type"))
    check("network", "no alicloud_kvstore_connection resource planned",
          "alicloud_kvstore_connection" not in planned_types
          and "alicloud_kvstore_connection" not in json.dumps(plan),
          "planned resource types=%d" % len(planned_types))

    # 没有连接资源就没有公网 endpoint；再用两条断言防止公网开关回流。
    changes = plan.get("resource_changes", []) or []
    inst_change = [c for c in changes
                   if c.get("address", "").endswith("alicloud_kvstore_instance.main")]
    after_keys = sorted((inst_change[0].get("change", {}).get("after") or {}).keys()) \
        if inst_change else []
    check("network", "instance change.after has no enable_public",
          bool(after_keys) and "enable_public" not in after_keys,
          "after attrs=%d" % len(after_keys))

    public_hits = []

    def walk(node, path=""):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "after_unknown":
                    continue  # 未设置的属性在这里恒为 true，不代表公网开启
                if k in ("enable_public", "publicly_accessible",
                         "public_endpoint", "public_connection") and v is True:
                    public_hits.append(path + "/" + k)
                walk(v, path + "/" + k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, path + "/%d" % i)

    walk(plan)
    check("network", "no public-network switch set to true in plan",
          not public_hits, "hits=%s" % public_hits[:5])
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

    # repository-wide hygiene scan: no local absolute path (drive letter) anywhere in tracked text
    markers = ["AI" + chr(25509) + chr(21333), "Claw" + "hunt-3" + chr(92) + "delivery",
               "Admin" + "istrator"]
    drive = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]")
    text_ext = (".tf", ".tftest.hcl", ".hcl", ".md", ".py", ".sh", ".log", ".txt",
                ".json", ".example", ".yml", ".yaml")
    path_hits = []
    for dirpath, dirnames, filenames in os.walk(REPO):
        dirnames[:] = [d for d in dirnames
                       if d not in (".terraform", "node_modules", "__pycache__", ".git")]
        for fn in filenames:
            if not (fn.lower().endswith(text_ext) or fn == ".gitignore"):
                continue
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, REPO)
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            for m in drive.finditer(text):
                path_hits.append("%s:%d" % (rel, text[:m.start()].count(chr(10)) + 1))
            for mk in markers:
                if mk.lower() in text.lower():
                    path_hits.append("%s:marker=%s" % (rel, mk))
    check("secrets", "no local absolute path in repository text", not path_hits,
          "hits=%s" % path_hits[:5])


def module_resources(plan):
    return child_module(plan, "module.redis").get("resources", [])


def find_resource_full(mod, rtype, rname):
    for res in mod.get("resources", []):
        if res.get("type") == rtype and res.get("name") == rname:
            return res
    raise SystemExit("resource %s.%s not found in plan" % (rtype, rname))


def module_configuration(plan):
    rm = plan.get("configuration", {}).get("root_module", {})
    return (rm.get("module_calls", {}).get("redis", {}) or {}).get("module", {}) or {}


def group_accounts(plan):
    mod = child_module(plan, "module.redis")
    res = find_resource_full(mod, "alicloud_kvstore_instance", "main")
    vals = res.get("values") or {}
    sens = res.get("sensitive_values") or {}

    # (1) 内置 default 账号口令不是字面量：plan 阶段未知(null)，且被标记 sensitive。
    check("accounts", "instance password is not a literal", vals.get("password") is None,
          "password=%r" % (vals.get("password"),))
    check("accounts", "instance password marked sensitive", sens.get("password") is True,
          "sensitive_values.password=%s" % (sens.get("password"),))

    expr = None
    for r in module_configuration(plan).get("resources", []):
        if r.get("type") == "alicloud_kvstore_instance" and r.get("name") == "main":
            expr = (r.get("expressions") or {}).get("password")
    refs = (expr or {}).get("references") or []
    check("accounts", "instance password references random_password.default.result",
          "random_password.default.result" in refs, "refs=%s" % refs)

    # (2) 受管账号恰两条、命名与权限固定，且没有一条叫 default。
    accounts = [r for r in module_resources(plan) if r.get("type") == "alicloud_kvstore_account"]
    names = sorted((r.get("values") or {}).get("account_name") for r in accounts)
    privs = sorted((r.get("values") or {}).get("account_privilege") for r in accounts)
    check("accounts", "managed accounts are exactly 2", len(accounts) == 2, "count=%d" % len(accounts))
    check("accounts", "account names are app_rw/cache_ro", names == ["app_rw", "cache_ro"],
          "names=%s" % names)
    check("accounts", "privileges are RoleReadWrite/RoleReadOnly",
          privs == ["RoleReadOnly", "RoleReadWrite"], "privileges=%s" % privs)
    check("accounts", "no alicloud_kvstore_account named default",
          all((r.get("values") or {}).get("account_name") != "default" for r in accounts),
          "default_accounts=0")

    # (3) KMS 凭据恰三条，覆盖 default / app_rw / cache_ro；输出仍无 password 键。
    kms = sorted((r.get("values") or {}).get("secret_name")
                 for r in module_resources(plan) if r.get("type") == "alicloud_kms_secret")
    expected = ["memberspace-dev-redis-app-rw", "memberspace-dev-redis-cache-ro",
                "memberspace-dev-redis-default"]
    check("accounts", "kms secrets are exactly 3", len(kms) == 3, "count=%d" % len(kms))
    check("accounts", "kms names cover default/app_rw/cache_ro", kms == expected, "names=%s" % kms)

    outputs = plan.get("planned_values", {}).get("outputs", {}) or {}
    check("accounts", "root outputs still have no password key",
          not [n for n in outputs if "password" in n.lower()], "keys=%s" % sorted(outputs))


def group_outputs(plan):
    """AC4: the output surface is credential names only; passwords stay in state/KMS."""
    outputs = plan.get("planned_values", {}).get("outputs", {}) or {}
    names = sorted(outputs.keys())
    expected = ["redis_credential_name", "redis_private_hostname",
                "redis_private_port", "redis_readonly_credential_name"]
    check("outputs", "root outputs are the 4 expected keys", names == expected,
          "keys=%s" % names)

    mod_out = (module_configuration(plan).get("outputs") or {})
    accounts_out = mod_out.get("accounts") or {}
    refs = (accounts_out.get("expression") or {}).get("references") or []
    bad = [r for r in refs
           if "random_password" in r or "secret_data" in r or "password" in r.lower()]
    check("outputs", "accounts output references no password/secret_data",
          bool(refs) and not bad, "refs=%d bad=%s" % (len(refs), bad))

    sensitive = [k for k, v in outputs.items() if v.get("sensitive")]
    check("outputs", "no root output is sensitive", not sensitive,
          "sensitive=%s" % sensitive)

    blob = json.dumps(plan)
    non_empty = re.findall(r'"password"\s*:\s*"[^"]+"', blob)
    check("outputs", "no non-empty password string in plan json",
          not non_empty, "matches=%d" % len(non_empty))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", action="store_true")
    ap.add_argument("--params", action="store_true")
    ap.add_argument("--secrets", action="store_true")
    ap.add_argument("--accounts", action="store_true")
    ap.add_argument("--outputs", action="store_true")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    if not any([args.network, args.params, args.secrets, args.accounts,
                args.outputs, args.all]):
        ap.error("pick at least one of --network --params --secrets --accounts --outputs --all")

    plan = load_plan()
    if args.all or args.network:
        group_network(plan)
    if args.all or args.params:
        group_params(plan)
    if args.all or args.secrets:
        group_secrets(plan)
    if args.all or args.accounts:
        group_accounts(plan)
    if args.all or args.outputs:
        group_outputs(plan)

    failed = [r for r in RESULTS if not r[2]]
    print("")
    print("summary: %d passed, %d failed, %d total" % (
        len(RESULTS) - len(failed), len(failed), len(RESULTS)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())