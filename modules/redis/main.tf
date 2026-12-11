# 托管 Redis 实例：只在数据子网，不开公网连接，白名单只含应用子网与堡垒机网段。
#
# 三层账号语义（实现见 accounts.tf）：
#   1) 内置 default 账号：由本文件 password 承接（random_password.default.result），
#      仅用于运维/应急，口令写入 KMS 凭据 <name>-redis-default；
#   2) app_rw：ReadWrite，应用读写用；
#   3) cache_ro：ReadOnly，缓存读用。
# 本模块不创建任何未命名的 alicloud_kvstore_account：账号资源恒为 app_rw / cache_ro 两条，
# 内置 default 账号只由 password 承接，不额外声明，避免出现第二个无人管理的默认账号。
resource "alicloud_kvstore_instance" "main" {
  db_instance_name            = var.instance_name
  instance_class              = var.instance_class
  engine_version              = var.engine_version
  instance_type               = "Redis"
  vswitch_id                  = var.vswitch_id
  zone_id                     = var.zone_id
  payment_type                = var.payment_type
  instance_release_protection = true
  security_ips                = var.security_ips
  backup_period               = var.backup_period
  backup_time                 = var.backup_time
  ssl_enable                  = var.ssl_enabled ? "Enable" : "Disable"
  maintain_start_time         = var.maintain_start_time
  maintain_end_time           = var.maintain_end_time
  tags                        = var.tags

  # 内置 default 账号口令：显式来自 random_password，不用 provider 默认行为，
  # 也不写任何字面量；plan 阶段该值为未知（null）且 sensitive_values.password=true。
  password = tostring(random_password.default.result)

  # 显式关闭公网连接。alicloud_kvstore_connection（1.101.0+）是公网连接资源，本模块不创建它；
  # 在不建连接资源的前提下，enable_public = false 是唯一能显式声明「不开公网」的字段。
  # 该字段自 1.101.0 起标记 deprecated，terraform validate 会输出一条警告，属预期。
  enable_public = false

  # 参数：只淘汰带 TTL 的键（volatile-lru），并开启 AOF 持久化。
  config = {
    "maxmemory-policy" = "volatile-lru"
    "appendonly"       = "yes"
  }
}