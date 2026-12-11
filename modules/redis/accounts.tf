# 两个账号职责分离：app_rw 读写、cache_ro 只读。
# 密码由 random_password 生成，立即写入 KMS 凭据；实例与账号只引用凭据名/生成值，
# 不落任何明文配置文件。

resource "random_password" "app_rw" {
  length           = 32
  special          = true
  override_special = "_-+="
  min_lower        = 2
  min_upper        = 2
  min_numeric      = 2
  min_special      = 2
}

resource "random_password" "cache_ro" {
  length           = 32
  special          = true
  override_special = "_-+="
  min_lower        = 2
  min_upper        = 2
  min_numeric      = 2
  min_special      = 2
}

resource "alicloud_kvstore_account" "app_rw" {
  instance_id       = alicloud_kvstore_instance.main.id
  account_name      = "app_rw"
  account_password  = random_password.app_rw.result
  account_type      = "Normal"
  account_privilege = "RoleReadWrite"
  description       = "${var.name} 应用读写账号"
}

resource "alicloud_kvstore_account" "cache_ro" {
  instance_id       = alicloud_kvstore_instance.main.id
  account_name      = "cache_ro"
  account_password  = random_password.cache_ro.result
  account_type      = "Normal"
  account_privilege = "RoleReadOnly"
  description       = "${var.name} 只读缓存账号"
}

# KMS 凭据：只保存密码本身，凭据名由 outputs 暴露给应用侧运行时解析。
resource "alicloud_kms_secret" "app_rw" {
  secret_name      = "${var.name}-redis-app-rw"
  secret_data      = random_password.app_rw.result
  version_id       = "v1"
  secret_data_type = "text"
  description      = "${var.name} Redis 应用读写账号口令"
}

resource "alicloud_kms_secret" "cache_ro" {
  secret_name      = "${var.name}-redis-cache-ro"
  secret_data      = random_password.cache_ro.result
  version_id       = "v1"
  secret_data_type = "text"
  description      = "${var.name} Redis 只读缓存账号口令"
}
