# AC4：输出里只有定位信息，不含任何明文口令。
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
  command = apply

  assert {
    condition     = output.credential_name == "app-redis-app-rw"
    error_message = "凭据名必须是 KMS 凭据的名字，而不是口令本身。"
  }

  assert {
    condition     = output.readonly_credential_name == "app-redis-cache-ro"
    error_message = "只读账号凭据名不正确。"
  }

  assert {
    condition = !strcontains(jsonencode([
      output.private_hostname,
      output.private_port,
      output.credential_name,
      output.readonly_credential_name,
      output.instance_id,
      output.accounts,
    ]), nonsensitive(random_password.app_rw.result))
    error_message = "输出里出现了 app_rw 的明文口令。"
  }

  assert {
    condition = !strcontains(jsonencode([
      output.private_hostname,
      output.private_port,
      output.credential_name,
      output.readonly_credential_name,
      output.instance_id,
      output.accounts,
    ]), nonsensitive(random_password.cache_ro.result))
    error_message = "输出里出现了 cache_ro 的明文口令。"
  }

  assert {
    condition     = output.accounts.app_rw == "app_rw" && output.accounts.cache_ro == "cache_ro"
    error_message = "两个账号名必须分别是 app_rw 与 cache_ro。"
  }
}
