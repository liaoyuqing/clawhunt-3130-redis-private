# AC4：输出里只有定位信息与凭据名，不含任何明文口令。
mock_provider "alicloud" {}
mock_provider "random" {}

variables {
  instance_class  = "redis.master.small.default"
  vswitch_id      = "vsw-doc-data-subnet"
  app_subnet_cidr = "10.20.1.0/24"
  bastion_cidr    = "10.20.2.0/24"
  security_ips    = ["10.20.1.0/24", "10.20.2.0/24"]
}

run "outputs_carry_no_password" {
  command = plan

  assert {
    condition     = output.credential_name == "app-redis-app-rw"
    error_message = "凭据名必须是 KMS 凭据的名字，而不是口令本身。"
  }

  assert {
    condition     = output.readonly_credential_name == "app-redis-cache-ro"
    error_message = "只读账号凭据名不正确。"
  }

  assert {
    condition     = !strcontains(jsonencode([output.credential_name, output.readonly_credential_name, output.accounts]), "password")
    error_message = "输出里出现了 password 字样。"
  }

  assert {
    condition     = output.accounts.app_rw.account_name == "app_rw" && output.accounts.cache_ro.account_name == "cache_ro"
    error_message = "两个受管账号名必须分别是 app_rw 与 cache_ro。"
  }

  assert {
    condition     = output.accounts.default.account_name == "default" && output.accounts.default.privilege == "ReadWrite"
    error_message = "accounts 输出必须包含内置 default 账号（ReadWrite，仅运维）。"
  }

  assert {
    condition     = output.accounts.default.credential_name == "app-redis-default" && output.accounts.app_rw.credential_name == "app-redis-app-rw" && output.accounts.cache_ro.credential_name == "app-redis-cache-ro"
    error_message = "accounts 输出的凭据名必须指向三条 KMS 凭据。"
  }
}
