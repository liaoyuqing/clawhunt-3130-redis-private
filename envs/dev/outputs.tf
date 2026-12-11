output "redis_private_hostname" {
  value = module.redis.private_hostname
}

output "redis_private_port" {
  value = module.redis.private_port
}

output "redis_credential_name" {
  value = module.redis.credential_name
}

output "redis_readonly_credential_name" {
  value = module.redis.readonly_credential_name
}
