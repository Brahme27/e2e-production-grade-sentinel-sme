variable "region" {
  type    = string
  default = "eu-west-2" # London: the data and its users are in the UK
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "image_tag" {
  type        = string
  description = "Image tag to deploy (CI passes the git SHA; ECR tags are immutable)"
  default     = "latest"
}

variable "domain_name" {
  type        = string
  description = "Public hostname of the console, e.g. sentinel.example.com"
}

variable "certificate_arn" {
  type        = string
  description = "ACM certificate for domain_name, in the same region"
}

variable "api_desired_count" {
  type    = number
  default = 1
}

# EventBridge Scheduler expressions (Europe/London). Companies House publishes the monthly
# register snapshot early in the month; the jobs run in dependency order after it.
variable "ingest_schedule" {
  type    = string
  default = "cron(0 2 3 * ? *)" # 3rd of the month, 02:00
}

variable "serving_schedule" {
  type    = string
  default = "cron(0 6 4 * ? *)" # 4th, 06:00: rebuild the serving store from the new data
}

variable "batch_schedule" {
  type    = string
  default = "cron(0 7 ? * MON *)" # Mondays 07:00: rescore every portfolio, post alerts
}

variable "monitor_schedule" {
  type    = string
  default = "cron(0 8 5 * ? *)" # 5th, 08:00: drift and realised-performance backtest
}

variable "github_repository" {
  type        = string
  description = "owner/repo allowed to deploy via GitHub Actions OIDC"
}

variable "budget_email" {
  type        = string
  description = "Where AWS Budgets sends cost alerts"
}
