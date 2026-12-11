variable "name" {
  type        = string
  default     = "app"
  description = "资源名前缀，用于实例名、账号描述与 KMS 凭据名。"
}

variable "instance_class" {
  type        = string
  description = "实例规格，标准主备版（如 redis.master.small.default）。"
}

variable "engine_version" {
  type        = string
  default     = "7.0"
  description = "Redis 引擎版本，默认 7.0（Redis 7.0 兼容）。"

  validation {
    condition     = contains(["5.0", "6.0", "7.0"], var.engine_version)
    error_message = "engine_version 只允许 5.0 / 6.0 / 7.0。"
  }
}

variable "backup_period" {
  type        = set(string)
  default     = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
  description = "备份周期，默认每天（七个工作日全选）。"
}

variable "backup_time" {
  type        = string
  default     = "02:00Z-03:00Z"
  description = "备份窗口（UTC），默认 02:00Z-03:00Z 低峰时段。"
}

variable "ssl_enabled" {
  type        = bool
  default     = true
  description = "是否开启 SSL 加密连接；模板映射为 provider 的 ssl_enable 字符串。"
}

variable "security_ips" {
  type        = set(string)
  description = "白名单网段：只允许应用子网与堡垒机网段，不拼接、不追加任何默认值。"

  validation {
    condition     = length(var.security_ips) == 2 && length(setsubtract(var.security_ips, toset([var.app_subnet_cidr, var.bastion_cidr]))) == 0
    error_message = "security_ips 必须且只能等于 {app_subnet_cidr, bastion_cidr} 两个网段。"
  }
}

variable "app_subnet_cidr" {
  type        = string
  description = "应用子网网段（由网络工单传入，本单不创建 VPC/子网）。"
}

variable "bastion_cidr" {
  type        = string
  description = "堡垒机网段（由网络工单传入，本单不创建堡垒机）。"
}

variable "vswitch_id" {
  type        = string
  description = "数据子网交换机 ID：实例只落在数据子网，没有公网交换机参数。"
}

variable "zone_id" {
  type        = string
  default     = null
  description = "可用区 ID；为空时由 provider 按交换机所在可用区选择。"
}

variable "instance_name" {
  type        = string
  default     = "app-redis"
  description = "实例显示名。"
}

variable "payment_type" {
  type        = string
  default     = "PostPaid"
  description = "付费类型，dev 环境默认按量付费。"
}

variable "maintain_start_time" {
  type        = string
  default     = "18:00Z"
  description = "可维护窗口开始（UTC），默认落在业务低峰。"
}

variable "maintain_end_time" {
  type        = string
  default     = "22:00Z"
  description = "可维护窗口结束（UTC）。"
}

variable "tags" {
  type        = map(string)
  default     = {}
  description = "资源标签。"
}
