variable "region" {
  type    = string
  default = "cn-hangzhou"
}

variable "name" {
  type    = string
  default = "memberspace-dev"
}

variable "instance_class" {
  type = string
}

variable "engine_version" {
  type    = string
  default = "7.0"
}

variable "backup_period" {
  type    = set(string)
  default = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
}

variable "backup_time" {
  type    = string
  default = "02:00Z-03:00Z"
}

variable "ssl_enabled" {
  type    = bool
  default = true
}

variable "security_ips" {
  type = set(string)
}

variable "app_subnet_cidr" {
  type = string
}

variable "bastion_cidr" {
  type = string
}

variable "vswitch_id" {
  type = string
}

variable "zone_id" {
  type    = string
  default = null
}

variable "payment_type" {
  type    = string
  default = "PostPaid"
}

variable "tags" {
  type = map(string)
  default = {
    workload = "member-space-platform"
    module   = "redis"
  }
}
