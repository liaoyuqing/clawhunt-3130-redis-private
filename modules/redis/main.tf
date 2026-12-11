# 托管 Redis 实例：只在数据子网，不开公网连接，白名单只含应用子网与堡垒机网段。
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

  # 显式关闭公网连接。provider 1.226.0 尚未提供 alicloud_kvstore_connection 资源，
  # enable_public 是当前版本唯一能显式声明「不开公网」的字段（provider 标记 deprecated）。
  enable_public = false

  # 参数：只淘汰带 TTL 的键（volatile-lru），并开启 AOF 持久化。
  config = {
    "maxmemory-policy" = "volatile-lru"
    "appendonly"       = "yes"
  }
}
