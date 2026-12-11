# 白名单守卫：多一个网段或版本不在允许列表，必须在 plan 阶段就失败。
mock_provider "alicloud" {}
mock_provider "random" {}

variables {
  instance_class  = "redis.master.small.default"
  vswitch_id      = "vsw-doc-data-subnet"
  app_subnet_cidr = "10.20.1.0/24"
  bastion_cidr    = "10.20.2.0/24"
  security_ips    = ["10.20.1.0/24", "10.20.2.0/24"]
}

run "reject_extra_security_ip" {
  command = plan

  variables {
    security_ips = ["10.20.1.0/24", "10.20.2.0/24", "10.20.3.0/24"]
  }

  expect_failures = [var.security_ips]
}

run "reject_unsupported_engine_version" {
  command = plan

  variables {
    engine_version = "4.0"
  }

  expect_failures = [var.engine_version]
}
