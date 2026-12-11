# 只输出定位信息与凭据名，不输出任何口令；口令只存在于 KMS 凭据与 state（sensitive）。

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
  description = "账号 → {account_name, privilege, credential_name} 映射（不含口令）。"
  value = {
    default = {
      account_name    = "default"
      privilege       = "ReadWrite"
      credential_name = alicloud_kms_secret.default.secret_name
    }
    app_rw = {
      account_name    = alicloud_kvstore_account.app_rw.account_name
      privilege       = alicloud_kvstore_account.app_rw.account_privilege
      credential_name = alicloud_kms_secret.app_rw.secret_name
    }
    cache_ro = {
      account_name    = alicloud_kvstore_account.cache_ro.account_name
      privilege       = alicloud_kvstore_account.cache_ro.account_privilege
      credential_name = alicloud_kms_secret.cache_ro.secret_name
    }
  }
}
