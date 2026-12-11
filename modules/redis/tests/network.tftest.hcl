# AC1：实例无公网连接，security_ips 只含应用子网与堡垒机网段。
mock_provider "alicloud" {}
mock_provider "random" {}

variables {
  instance_class  = "redis.master.small.default"
  vswitch_id      = "vsw-doc-data-subnet"
  app_subnet_cidr = "10.20.1.0/24"
  bastion_cidr    = "10.20.2.0/24"
  security_ips    = ["10.20.1.0/24", "10.20.2.0/24"]
}

run "private_only_instance" {
  command = plan

  # 公网关闭不靠 deprecated 的 enable_public（已从实例删掉），而由「模块不创建
  # alicloud_kvstore_connection」这一事实保证；该事实由 tests/verify.py --network 对
  # plan.json 断言（无连接资源 / 实例属性无 enable_public / 无公网开关为 true）。
  assert {
    condition     = alicloud_kvstore_instance.main.vswitch_id == var.vswitch_id
    error_message = "实例必须只落在数据子网交换机上。"
  }

  assert {
    condition     = !contains(alicloud_kvstore_instance.main.security_ips, "0.0.0.0/0")
    error_message = "白名单不允许出现全放通网段。"
  }

  assert {
    condition     = length(alicloud_kvstore_instance.main.security_ips) == 2
    error_message = "白名单必须正好两条：应用子网与堡垒机网段。"
  }

  assert {
    condition = length(setsubtract(
      alicloud_kvstore_instance.main.security_ips,
      toset([var.app_subnet_cidr, var.bastion_cidr])
    )) == 0
    error_message = "白名单多出了应用子网与堡垒机网段之外的网段。"
  }

  assert {
    condition = length(setsubtract(
      toset([var.app_subnet_cidr, var.bastion_cidr]),
      alicloud_kvstore_instance.main.security_ips
    )) == 0
    error_message = "白名单缺少应用子网或堡垒机网段。"
  }
}
