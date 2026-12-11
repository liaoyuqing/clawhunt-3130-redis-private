# 参数、备份窗口与释放保护：策略与 AOF 写死，备份两个变量要真的透传。
mock_provider "alicloud" {}
mock_provider "random" {}

variables {
  instance_class  = "redis.master.small.default"
  vswitch_id      = "vsw-doc-data-subnet"
  app_subnet_cidr = "10.20.1.0/24"
  bastion_cidr    = "10.20.2.0/24"
  security_ips    = ["10.20.1.0/24", "10.20.2.0/24"]
}

run "parameters_and_protection" {
  command = plan

  assert {
    condition     = alicloud_kvstore_instance.main.config["maxmemory-policy"] == "volatile-lru"
    error_message = "maxmemory-policy 必须是 volatile-lru。"
  }

  assert {
    condition     = alicloud_kvstore_instance.main.config["appendonly"] == "yes"
    error_message = "appendonly 必须是 yes。"
  }

  assert {
    condition     = length(keys(alicloud_kvstore_instance.main.config)) == 2
    error_message = "参数只能配置 maxmemory-policy 与 appendonly 两条。"
  }

  assert {
    condition     = alicloud_kvstore_instance.main.instance_release_protection == true
    error_message = "实例必须开启释放保护。"
  }

  assert {
    condition     = alicloud_kvstore_instance.main.engine_version == "7.0"
    error_message = "默认引擎版本必须是 7.0。"
  }

  assert {
    condition     = alicloud_kvstore_instance.main.backup_time == "02:00Z-03:00Z"
    error_message = "默认备份窗口必须是 02:00Z-03:00Z。"
  }

  assert {
    condition     = length(alicloud_kvstore_instance.main.backup_period) == 7
    error_message = "默认备份周期必须是每天，即七天全选。"
  }

  assert {
    condition     = alicloud_kvstore_instance.main.ssl_enable == "Enable"
    error_message = "ssl_enabled=true 时必须映射为 Enable。"
  }
}

run "backup_variables_are_wired" {
  command = plan

  variables {
    backup_period = ["Monday", "Thursday"]
    backup_time   = "03:00Z-04:00Z"
    ssl_enabled   = false
  }

  assert {
    condition     = alicloud_kvstore_instance.main.backup_period == toset(["Monday", "Thursday"])
    error_message = "backup_period 变量没有透传到实例。"
  }

  assert {
    condition     = alicloud_kvstore_instance.main.backup_time == "03:00Z-04:00Z"
    error_message = "backup_time 变量没有透传到实例。"
  }

  assert {
    condition     = alicloud_kvstore_instance.main.ssl_enable == "Disable"
    error_message = "ssl_enabled=false 时必须映射为 Disable。"
  }
}
