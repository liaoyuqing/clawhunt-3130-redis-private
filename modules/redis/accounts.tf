# 三层账号职责分离：
#   1) default —— 实例内置账号，由 main.tf 的 password 承接 random_password.default.result；
#      仅给运维/应急使用，不通过 alicloud_kvstore_account 声明（避免出现未命名的第二个账号）。
#   2) app_rw —— ReadWrite，应用读写账号；
#   3) cache_ro —— ReadOnly，缓存只读账号。
# 三条口令都由 random_password 生成（32 位，含大小写/数字/特殊字符），生成立即写入 KMS 凭据；
# 实例与账号只引用生成值，仓库、tfvars、输出里都不落任何明文。

resource "random_password" "default" {
  length           = 32
  special          = true
  override_special = "_-+="
  min_lower        = 2
  min_upper        = 2
  min_numeric      = 2
  min_special      = 2

  lifecycle {
    prevent_destroy = true
  }
}

resource "random_password" "app_rw" {
  length           = 32
  special          = true
  override_special = "_-+="
  min_lower        = 2
  min_upper        = 2
  min_numeric      = 2
  min_special      = 2

  lifecycle {
    prevent_destroy = true
  }
}

resource "random_password" "cache_ro" {
  length           = 32
  special          = true
  override_special = "_-+="
  min_lower        = 2
  min_upper        = 2
  min_numeric      = 2
  min_special      = 2

  lifecycle {
    prevent_destroy = true
  }
}

# 恰好两条受管账号资源，名字固定；没有第三条，也没有未命名的默认账号资源。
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

# KMS 凭据：三条（default / app_rw / cache_ro），只保存口令本身；
# 凭据名由 outputs 暴露给应用与运维侧，运行时按名取密。
resource "alicloud_kms_secret" "default" {
  secret_name      = "${var.name}-redis-default"
  secret_data      = random_password.default.result
  version_id       = "v1"
  secret_data_type = "text"
  description      = "${var.name} Redis 内置 default 账号口令（仅运维/应急）"
}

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
