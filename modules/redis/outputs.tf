# 只输出定位信息，不输出任何口令；口令只存在于 KMS 凭据中。

output "private_hostname" {
  description = "私网连接域名（实例未开公网连接）。"
  value       = alicloud_kvstore_instance.main.connection_domain
}

output "private_port" {
  description = "私网连接端口。"
  value       = alicloud_kvstore_instance.main.port
}

output "credential_name" {
  description = "应用读写账号口令所在的 KMS 凭据名。"
  value       = alicloud_kms_secret.app_rw.secret_name
}

output "readonly_credential_name" {
  description = "只读账号口令所在的 KMS 凭据名。"
  value       = alicloud_kms_secret.cache_ro.secret_name
}

output "instance_id" {
  description = "实例 ID。"
  value       = alicloud_kvstore_instance.main.id
}

output "accounts" {
  description = "账号与权限映射（不含口令）。"
  value = {
    app_rw   = alicloud_kvstore_account.app_rw.account_name
    cache_ro = alicloud_kvstore_account.cache_ro.account_name
  }
}
