# 会员空间平台 · 托管 Redis 模块（modules/redis）

阿里云托管 Redis（`alicloud_kvstore_instance`，标准主备版，Redis 7.0 兼容）的 Terraform 模块：
只在数据子网、不开公网连接、白名单只放应用子网与堡垒机网段；三层账号（内置 `default` 仅运维应急 / `app_rw` 读写 / `cache_ro` 只读），
三条口令都由 `random_password` 生成后写入 KMS 凭据，`terraform output` 只暴露私网主机名、端口与凭据名。

本仓库只做 Redis 模块本身，不创建 VPC、子网、安全组、堡垒机，也不做集群版、读写分离、连接池与监控告警（见文末「范围边界」）。

## 1. 版本与环境

| 组件 | 版本 | 说明 |
| --- | --- | --- |
| Terraform | >= 1.6.0（本仓库用 1.9.8 实测） | `terraform test` 的 `mock_provider` 需要 1.7+ |
| alicloud provider | 1.295.0（`.terraform.lock.hcl` 锁定；`versions.tf` 约束 `~> 1.226`） | 1.226 与 1.295 两版 schema 均验证；`init -backend=false` 可从 registry 直接拉取 |
| random provider | 3.9.1 | 仅用于生成账号口令 |
| Redis 引擎 | 7.0（`engine_version = "7.0"`） | 连接验证用等价的 7.2.x 托管测试实例完成 |

无云凭据也能完整跑通 `fmt` / `validate` / `test`：`terraform test` 用 `mock_provider` 在本地生成计划值与状态，不调用阿里云 API。

## 2. 目录结构

```text
modules/redis/            # 模块本体
  versions.tf             # Terraform 与 provider 版本约束
  variables.tf            # instance_class / engine_version / backup_period / backup_time / ssl_enabled 等
  main.tf                 # 实例：数据子网、白名单、备份窗口、volatile-lru + AOF、释放保护（无公网连接资源）
  accounts.tf             # 三条 random_password（default/app_rw/cache_ro）+ 两条受管账号 + 三条 KMS 凭据
  outputs.tf              # 私网主机名、端口、凭据名（不含口令）
  tests/                  # terraform test：network / params / accounts / outputs / validation
envs/dev/                 # 调用示例
  main.tf                 # provider + module 调用
  variables.tf            # 环境级变量
  outputs.tf              # 透传模块输出
  terraform.tfvars.example
docs/key-prefixes.md      # 四类 key 前缀与淘汰说明（正文本体）
docs/plan.txt             # 真实 terraform plan 输出存档
docs/evidence/            # fmt / validate / test / verify / conn / eviction 的真实命令输出
tests/verify.py           # 对 plan JSON 的 35 条断言（网络 9、参数 7、口令 4、账号 10、卫生 1、输出 4）
tests/conn_test.py        # redis-cli 三例连接验证（需真实实例）
tests/eviction_test.py    # volatile-lru 淘汰实测（本地临时实例）
tests/render_auth_proof.py# 把脱敏日志渲染成 screenshots/redis-auth.png
screenshots/redis-auth.png
```

## 3. 快速开始

```bash
# 1) 初始化（不需要云凭据，不需要 backend）
cd modules/redis && terraform init -backend=false

# 2) 格式与语法
terraform fmt -check -recursive ../..
terraform validate

# 3) 单元测试：mock_provider + command=plan，9 个 run 全部离线
terraform test

# 4) 环境层：真实 plan（provider 不调 API，可用占位凭据）
cd ../../envs/dev
cp terraform.tfvars.example terraform.tfvars
terraform init -backend=false
terraform plan -out=../../out/dev.tfplan
terraform show -json ../../out/dev.tfplan > ../../out/plan.json
cd ../.. && python tests/verify.py --all
```

`tests/verify.sh`、`tests/conn_test.sh` 是上面两个 Python 脚本的 bash 包装，供 CI 使用。

## 4. 输入变量

| 变量 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `instance_class` | string | 无（必填） | 规格，标准主备版，如 `redis.master.small.default` |
| `engine_version` | string | `7.0` | 只允许 `5.0` / `6.0` / `7.0` |
| `backup_period` | set(string) | 周一至周日（每天） | 备份周期 |
| `backup_time` | string | `02:00Z-03:00Z` | 备份窗口，UTC 低峰 |
| `ssl_enabled` | bool | `true` | 映射为 provider 的 `ssl_enable = "Enable"` |
| `security_ips` | set(string) | 无（必填） | 白名单，校验必须**正好等于** `{app_subnet_cidr, bastion_cidr}` |
| `app_subnet_cidr` / `bastion_cidr` | string | 无（必填） | 由网络工单传入，本模块不创建子网 |
| `vswitch_id` | string | 无（必填） | 数据子网交换机 |
| `name` | string | `app` | 资源名前缀（账号描述、KMS 凭据名） |
| `instance_name` | string | `app-redis` | 实例显示名 |
| `zone_id` | string | `null` | 留空由 provider 按交换机所在可用区选择 |
| `payment_type` | string | `PostPaid` | dev 按量付费 |
| `maintain_start_time` / `maintain_end_time` | string | `18:00Z` / `22:00Z` | 可维护窗口 |

`security_ips` 有一条 `validation`：多一个网段、少一个网段、或条数不等于 2，`plan` 阶段直接失败。
这条守卫是 AC1 的机器化表达——不靠评审肉眼比对，靠 `terraform plan` 拦住。

## 5. 输出

| 输出 | 内容 |
| --- | --- |
| `private_hostname` | 私网连接域名（实例未开公网连接） |
| `private_port` | 私网端口 |
| `credential_name` | `app_rw` 口令所在的 KMS 凭据名 |
| `readonly_credential_name` | `cache_ro` 口令所在的 KMS 凭据名 |
| `instance_id` | 实例 ID |
| `accounts` | `{ default = {...}, app_rw = {...}, cache_ro = {...} }`，每项含 `account_name` / `privilege` / `credential_name`，不含口令 |

没有任何输出携带口令：口令只存在于 `random_password` 与 KMS 凭据的 `secret_data` 中，均为 sensitive。
`terraform output -json` 的全量扫描命中明文口令 0 次（实测见 `docs/evidence/verify.log`）。

## 6. 账号与口令

- `default`：实例内置账号，口令由 `main.tf` 的 `password` 取自 `random_password.default.result` 承接，写入 KMS 凭据 `<name>-redis-default`；仅运维/应急使用，**不**通过 `alicloud_kvstore_account` 声明，避免出现第二个无人管理的默认账号。
- `app_rw`：`account_type = Normal`、`account_privilege = RoleReadWrite`，应用读写。
- `cache_ro`：`Normal` + `RoleReadOnly`，只读缓存与报表。
- 口令：三条 `random_password`（`default` / `app_rw` / `cache_ro`）生成，长度 32，含大小写、数字与 `_-+=` 符号，均带 `lifecycle.prevent_destroy`；立即写入三条 `alicloud_kms_secret`（`version_id = "v1"`）。
- 受管账号资源恒为两条（`app_rw` / `cache_ro`），没有未命名的 `alicloud_kvstore_account`；`default` 只由实例 `password` 承接。
- 应用侧只拿凭据名，运行时用 KMS API 解析口令；环境变量与代码里都不出现明文。
- 应用连接示例（占位符形式，真实值由 KMS 解析后注入运行时）：

```bash
redis-cli -h <redis-host> -p <redis-port> -a <password> PING
```

## 7. key 前缀约定（AC3）

实例参数固定 `maxmemory-policy = volatile-lru`、`appendonly = yes`。`volatile-lru` 只在**带 TTL**的键里淘汰，
所以四类前缀的 TTL 设计与淘汰行为是一一对应的：

| 前缀 | 用途 | TTL | 可否被淘汰 | 淘汰后果与兜底 |
| --- | --- | --- | --- | --- |
| `cache:` | 页面与接口缓存 | 有，建议 300s–3600s | 可 | 只影响性能，未命中回源重建 |
| `session:` | 会话吊销表（登出/改密黑名单） | 有，等于会话有效期（建议 86400s） | 可 | 吊销记录丢失后靠重新登录兜底 |
| `ratelimit:` | 限流计数 | 有，等于限流窗口（建议 60s） | 可 | 丢一次计数等于放宽一个窗口，下一窗口恢复 |
| `queue:` | 任务队列 | **不设 TTL** | **不可** | 无 TTL 不进淘汰候选，任务不会被静默丢弃 |

命名规则、写入约束（`cache:`/`session:`/`ratelimit:` 必须带 TTL，`queue:` 禁带 TTL）与实测数据见 `docs/key-prefixes.md`。

## 8. 持久化与淘汰

- `appendonly = yes`：AOF 保证进程重启不丢已确认写入。
- `maxmemory-policy = volatile-lru`：内存打满时只淘汰带 TTL 的键，`queue:` 不受影响。
- 实测（`docs/evidence/eviction.log`，8MB 上限、`volatile-lru`）：写入 50 个无 TTL 的 `queue:` 与 20000 个 60s TTL 的 `cache:` 后，
  `queue:` 保留 **50/50**，`cache:` 只剩 **9838**，`evicted_keys = 10162`，`dbsize = 9888`（= 50 + 9838）。
  两个数同时成立才说明「队列确实没被淘汰、缓存确实被淘汰」，只测一边都可能只是内存没满。

## 9. 私网与白名单（AC1）

- 实例 `vswitch_id` 只指向数据子网交换机；模块里没有公网连接资源（`alicloud_kvstore_connection` 引用 0 处）。
- **不开公网不靠 `enable_public`**：该字段自 provider 1.101.0 起 deprecated，且是 Optional+Computed（默认值可能随版本翻转），
  已从模块中删除。真正的保证是模块不创建 `alicloud_kvstore_connection`（公网连接资源，引用 0 处）——
  没有该资源就没有公网 endpoint。因此 `terraform validate` 现在**零警告**。
  注意 provider schema 仍保留该 computed 属性，`docs/plan.txt` 里会看到 `enable_public = (known after apply)`，
  但 plan JSON 的 `change.after` 不含该键，模块也从未设置它。
- `security_ips` 由调用方整表传入，模块不拼接、不追加默认值；`validation` 强制集合等于 `{app_subnet_cidr, bastion_cidr}`。
- `docs/plan.txt` 是真实 plan：`Plan: 9 to add, 0 to change, 0 to destroy`，其中 `password = (sensitive value)`、
  `security_ips` 恰为两条网段。`tests/verify.py --network` 做 9 条断言：集合对称差 0、恰 2 条、无通配、
  实例属性无 `enable_public`、绑定数据 vswitch、plan 无连接资源、`change.after` 无 `enable_public`、
  全 plan 无公网开关为 true、engine 7.0。

## 10. 变更窗口、闪断与回退

- **规格变更（`instance_class`）会有短时闪断**：只在业务低峰窗口执行，提前通知业务方与值班，窗口内不做其他发布。
- 变更窗口默认与可维护窗口一致：`maintain_start_time = 18:00Z`、`maintain_end_time = 22:00Z`（UTC），对应本地凌晨低峰。
- **参数回退**：`config` 里两条参数（`maxmemory-policy`、`appendonly`）的任何改动都要先在 CHANGELOG 记一行「旧值 → 新值 + 原因」，
  回退时按 CHANGELOG 逐条还原，不凭记忆改。
- **实例保护**：`instance_release_protection = true`，误删要先手工关闭保护，避免 `terraform destroy` 一把删库。
- **数据回退**：备份周期默认每天、窗口 `02:00Z-03:00Z`，恢复走备份集恢复到新实例，再把白名单与账号指向新实例；不在原实例上原地回滚。
- **口令轮换**：改 `random_password` 的 `keepers` 触发重建 → 同步更新 KMS 新版本 → 应用滚动重启；旧版本保留一个窗口再删。

## 11. 部署前置

1. 网络工单已交付：数据子网交换机 ID、应用子网网段、堡垒机网段（本模块不创建它们）。
2. 执行账号具备：KVStore、KMS、VPC 只读（校验交换机）权限；凭据只从环境变量读取，不写进仓库。
3. 已确认实例规格与预算：标准主备版，`instance_class` 按容量评估结论填。
4. 已确认 KMS 凭据命名不冲突（`<name>-redis-default` / `<name>-redis-app-rw` / `<name>-redis-cache-ro`）。
5. 首次 apply 建议在低峰窗口，apply 后立刻用 `tests/conn_test.py` 跑三例连接验证。

## 12. 验证与证据（全部为真实命令输出）

| 命令 | 结果 | 日志 |
| --- | --- | --- |
| `terraform fmt -check -recursive` | 退出码 0，无待格式化文件 | `docs/evidence/terraform-fmt-check.log` |
| `terraform validate` | `Success! The configuration is valid.`（零警告） | `docs/evidence/terraform-validate.log` |
| `terraform test`（modules/redis） | `Success! 9 passed, 0 failed` | `docs/evidence/terraform-test.log` |
| `terraform plan`（envs/dev） | `Plan: 9 to add, 0 to change, 0 to destroy` | `docs/plan.txt`、`out/plan.json` |
| `python tests/verify.py --all` | `35 passed, 0 failed` | `docs/evidence/verify.log` |
| `python tests/conn_test.py` | `3 passed, 0 failed`（PONG / NOAUTH / WRONGPASS） | `docs/evidence/conn.log` |
| `python tests/eviction_test.py` | `4 passed, 0 failed`（queue 50/50，cache 9838 < 20000） | `docs/evidence/eviction.log` |

`terraform test` 的五个文件：`network.tftest.hcl`（白名单集合等式、数据子网、无通配）、`params.tftest.hcl`（策略/AOF/备份/SSL/释放保护 + 变量透传）、`accounts.tftest.hcl`（default 口令由 random_password 生成、受管账号恰两条且命名固定、KMS 恰三条）、`outputs.tftest.hcl`（输出不含口令、含 default 凭据名）、`validation.tftest.hcl`（多网段与非法版本必须失败）。

`tests/verify.sh` 是 `verify.py` 的薄封装，供 Linux/macOS CI 调用；Windows 上直接跑 `python tests/verify.py`，不需要 bash。

## 13. 连接验证截图

`screenshots/redis-auth.png` 是 `tests/conn_test.py` 脱敏日志经 `tests/render_auth_proof.py` 原样渲染后的截图（真实输出，非手绘）：

- 带口令 `PING` → `PONG`
- 不带口令 `PING` → `NOAUTH Authentication required.`
- 错误口令 `AUTH` → `WRONGPASS invalid username-password pair or user is disabled.`

实例为等价的托管 Redis 7.2.x 测试实例；本仓库只交付 Terraform 模块，未在云上创建实例。日志里主机与口令在落盘前已替换为 `<redis-host>` / `<password>`。

## 14. 范围边界

- 不做 VPC、子网、安全组本体，只消费网络工单给的值。
- 不做集群版与读写分离，只做标准主备。
- 不做应用侧连接池、重试与熔断。
- 不做监控告警、慢日志与容量巡检（`maxmemory` 告警属可观测性工单）。
- 不做跨可用区容灾演练与数据迁移。

## 15. 已知限制

- 本仓库未在真实阿里云账号上 `apply`（无云凭据）：AC1/AC4 的证据是真实 `terraform plan` 与 `mock_provider` 下的 `terraform test`，不是线上实例截图。
- 公网关闭由「不创建 `alicloud_kvstore_connection`」保证，不依赖 deprecated 的 `enable_public`（已删除，validate 零警告）；
  若将来接入公网连接，必须显式新增该资源并重跑本模块的 network 断言。
- 三条 `random_password` 带 `lifecycle.prevent_destroy`，因此 `terraform test` 只跑 `command = plan`（apply 会被 teardown 的 destroy 拦住）；口令来源由 `verify.py` 对 plan.json 的 `configuration` 引用与 `sensitive_values.password` 断言覆盖。
- `random_password` 的 `override_special = "_-+="` 是为了兼容 `redis-cli -a` 与 URL 传参；如企业口令策略要求更多特殊字符，改这一处即可。