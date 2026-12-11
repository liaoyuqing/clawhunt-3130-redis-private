terraform {
  required_version = ">= 1.6.0"

  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 1.226"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

# 访问凭据只从环境变量读取（ALIBABA_CLOUD_ACCESS_KEY_ID / ALIBABA_CLOUD_ACCESS_KEY_SECRET），
# 本仓库不保存任何账号、口令或密钥。
provider "alicloud" {
  region = var.region
}

module "redis" {
  source = "../../modules/redis"

  name            = var.name
  instance_name   = "${var.name}-redis"
  instance_class  = var.instance_class
  engine_version  = var.engine_version
  backup_period   = var.backup_period
  backup_time     = var.backup_time
  ssl_enabled     = var.ssl_enabled
  security_ips    = var.security_ips
  app_subnet_cidr = var.app_subnet_cidr
  bastion_cidr    = var.bastion_cidr
  vswitch_id      = var.vswitch_id
  zone_id         = var.zone_id
  payment_type    = var.payment_type
  tags            = var.tags
}
