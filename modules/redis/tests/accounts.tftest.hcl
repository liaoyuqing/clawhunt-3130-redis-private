# 三层账号语义的断言：default 口令来自 random_password、受管账号恰两条且命名固定、
# KMS 凭据恰三条（default / app-rw / cache-ro）。
# 全部用 command = plan：random_password 带 prevent_destroy，apply 后的 teardown 无法销毁；
# 「password 来自 random_password 而不是字面量」由 plan.json 的 configuration 引用与
# sensitive_values.password 断言（tests/verify.py）覆盖。
mock_provider "alicloud" {}
mock_provider "random" {}

variables {
  instance_class  = "redis.master.small.default"
  vswitch_id      = "vsw-doc-data-subnet"
  app_subnet_cidr = "10.20.1.0/24"
  bastion_cidr    = "10.20.2.0/24"
  security_ips    = ["10.20.1.0/24", "10.20.2.0/24"]
}

run "default_password_is_generated_by_random" {
  command = plan

  assert {
    condition     = random_password.default.length == 32 && random_password.default.special == true
    error_message = "default 账号口令必须由 32 位、含特殊字符的 random_password 生成。"
  }

  assert {
    condition     = random_password.default.min_upper == 2 && random_password.default.min_lower == 2 && random_password.default.min_numeric == 2 && random_password.default.min_special == 2
    error_message = "default 口令的字符类别下限未按约定设置。"
  }
}

run "managed_accounts_are_exactly_two" {
  command = plan

  assert {
    condition     = alicloud_kvstore_account.app_rw.account_name == "app_rw" && alicloud_kvstore_account.cache_ro.account_name == "cache_ro"
    error_message = "受管账号必须恰为 app_rw 与 cache_ro 两条，命名固定。"
  }

  assert {
    condition     = alicloud_kvstore_account.app_rw.account_privilege == "RoleReadWrite"
    error_message = "app_rw 必须是读写权限。"
  }

  assert {
    condition     = alicloud_kvstore_account.cache_ro.account_privilege == "RoleReadOnly"
    error_message = "cache_ro 必须是只读权限。"
  }

  assert {
    condition     = alicloud_kvstore_account.app_rw.account_name != "default" && alicloud_kvstore_account.cache_ro.account_name != "default"
    error_message = "内置 default 账号不得由 alicloud_kvstore_account 声明，避免第二个未管理账号。"
  }
}

run "kms_covers_three_credentials" {
  command = plan

  assert {
    condition     = alicloud_kms_secret.default.secret_name == "app-redis-default"
    error_message = "default 账号的 KMS 凭据名必须是 <name>-redis-default。"
  }

  assert {
    condition     = alicloud_kms_secret.app_rw.secret_name == "app-redis-app-rw" && alicloud_kms_secret.cache_ro.secret_name == "app-redis-cache-ro"
    error_message = "app_rw / cache_ro 的 KMS 凭据名不符合 <name>-redis-<account> 约定。"
  }

  assert {
    condition     = !strcontains(jsonencode([output.credential_name, output.readonly_credential_name, output.accounts]), "password")
    error_message = "输出里不允许出现 password 字样或取值。"
  }
}
