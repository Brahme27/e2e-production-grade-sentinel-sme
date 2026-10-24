# Sentinel-SME on AWS (dev). Review with `terraform plan`; apply only when you choose to pay.
#
#   Internet -> ALB (HTTPS) -> console (Next.js, ECS Fargate) ── /v1/* ──> API (ECS Fargate)
#   API + worker share /data on EFS (serving.duckdb, model bundle, reports, document cache)
#   RDS Postgres: portfolios and scoring runs · Secrets Manager · ECR · S3 data-lake archive
#   EventBridge Scheduler runs the worker image with a different command per job:
#     monthly ingest -> monthly serving refresh -> weekly portfolio rescoring -> monthly monitoring
#   Training stays a deliberate, on-demand run (ECS RunTask with `python -m sentinel.flows train`).

locals {
  name = "sentinel-${var.environment}"
  tags = {
    project     = "sentinel-sme"
    environment = var.environment
    owner       = "Brahme27"
    managed_by  = "terraform"
  }
  api_image      = "${module.ecr.repository_urls["sentinel-api"]}:${var.image_tag}"
  frontend_image = "${module.ecr.repository_urls["sentinel-frontend"]}:${var.image_tag}"
  worker_image   = "${module.ecr.repository_urls["sentinel-worker"]}:${var.image_tag}"
  app_environment = {
    SENTINEL_ENV           = var.environment
    SENTINEL_LOG_JSON      = "true"
    SENTINEL_DATA_DIR      = "/data/lake"
    SENTINEL_ARTIFACTS_DIR = "/data/artifacts"
    SENTINEL_REPORTS_DIR   = "/data/reports"
    SENTINEL_DB_HOST       = module.rds.endpoint
    SENTINEL_CORS_ORIGINS  = jsonencode(["https://${var.domain_name}"])
  }
  app_secrets = {
    SENTINEL_API_KEY           = module.secrets.arn_by_name["api_key"]
    SENTINEL_GROQ_API_KEY      = module.secrets.arn_by_name["groq_api_key"]
    SENTINEL_ALERT_WEBHOOK_URL = module.secrets.arn_by_name["alert_webhook_url"]
    # RDS-managed secret (JSON); Settings builds the database URL from it plus DB_HOST
    SENTINEL_DB_CREDENTIALS = module.rds.master_user_secret_arn
  }
  # the worker runs one job per scheduled task: monthly data refresh, weekly rescoring
  schedules = {
    ingest  = { cron = var.ingest_schedule, command = ["python", "-m", "sentinel.flows", "ingest"] }
    serving = { cron = var.serving_schedule, command = ["python", "-m", "sentinel.flows", "serving"] }
    batch   = { cron = var.batch_schedule, command = ["python", "-m", "sentinel.flows", "batch"] }
    monitor = { cron = var.monitor_schedule, command = ["python", "-m", "sentinel.flows", "monitor"] }
  }
}

data "aws_availability_zones" "available" {
  state = "available"
}

data "aws_caller_identity" "current" {}

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.13"

  name            = local.name
  cidr            = "10.40.0.0/16"
  azs             = slice(data.aws_availability_zones.available.names, 0, 2)
  private_subnets = ["10.40.1.0/24", "10.40.2.0/24"]
  public_subnets  = ["10.40.101.0/24", "10.40.102.0/24"]

  enable_nat_gateway = true
  single_nat_gateway = true # one NAT keeps dev cheap; one per AZ in production
}

# ---------------------------------------------------------------- security groups
resource "aws_security_group" "alb" {
  name        = "${local.name}-alb"
  description = "HTTPS from the internet to the load balancer"
  vpc_id      = module.vpc.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "alb_https" {
  security_group_id = aws_security_group.alb.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_vpc_security_group_ingress_rule" "alb_http" {
  security_group_id = aws_security_group.alb.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
}

resource "aws_vpc_security_group_egress_rule" "alb_out" {
  security_group_id = aws_security_group.alb.id
  cidr_ipv4         = module.vpc.vpc_cidr_block
  ip_protocol       = "-1"
}

resource "aws_security_group" "tasks" {
  name        = "${local.name}-tasks"
  description = "ECS tasks: reachable from the ALB and from each other"
  vpc_id      = module.vpc.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "tasks_from_alb" {
  security_group_id            = aws_security_group.tasks.id
  referenced_security_group_id = aws_security_group.alb.id
  ip_protocol                  = "tcp"
  from_port                    = 3000
  to_port                      = 8000
}

resource "aws_vpc_security_group_ingress_rule" "tasks_from_tasks" {
  security_group_id            = aws_security_group.tasks.id
  referenced_security_group_id = aws_security_group.tasks.id
  ip_protocol                  = "-1"
}

resource "aws_vpc_security_group_egress_rule" "tasks_out" {
  security_group_id = aws_security_group.tasks.id
  cidr_ipv4         = "0.0.0.0/0" # Companies House, the Gazette, Groq via the NAT gateway
  ip_protocol       = "-1"
}

# ---------------------------------------------------------------- data stores
module "rds" {
  source                     = "../../modules/rds"
  name                       = local.name
  vpc_id                     = module.vpc.vpc_id
  subnet_ids                 = module.vpc.private_subnets
  allowed_security_group_ids = [aws_security_group.tasks.id]
  tags                       = local.tags
}

# Shared working storage: the worker writes the lake, serving store, model and reports;
# the API reads them (and caches fetched accounts documents).
resource "aws_efs_file_system" "data" {
  creation_token   = "${local.name}-data"
  encrypted        = true
  performance_mode = "generalPurpose"
  throughput_mode  = "elastic"
  lifecycle_policy {
    transition_to_ia = "AFTER_30_DAYS"
  }
}

# daily AWS Backup of the model, serving store and document cache (35-day retention)
resource "aws_efs_backup_policy" "data" {
  file_system_id = aws_efs_file_system.data.id
  backup_policy {
    status = "ENABLED"
  }
}

resource "aws_efs_mount_target" "data" {
  count           = length(module.vpc.private_subnets)
  file_system_id  = aws_efs_file_system.data.id
  subnet_id       = module.vpc.private_subnets[count.index]
  security_groups = [aws_security_group.tasks.id]
}

resource "aws_efs_access_point" "data" {
  file_system_id = aws_efs_file_system.data.id
  posix_user {
    uid = 10001 # the non-root user in the Sentinel images
    gid = 10001
  }
  root_directory {
    path = "/sentinel"
    creation_info {
      owner_uid   = 10001
      owner_gid   = 10001
      permissions = "750"
    }
  }
}

# Versioned archive of the data lake (bronze/silver/gold) and model bundles. The worker
# keeps working copies on EFS; syncing snapshots here is on the roadmap.
module "lake_archive" {
  source      = "../../modules/s3"
  bucket_name = "${local.name}-lake-${data.aws_caller_identity.current.account_id}"
  tags        = local.tags
}

module "secrets" {
  source = "../../modules/secrets"
  prefix = local.name
  tags   = local.tags
}

module "ecr" {
  source = "../../modules/ecr"
  names  = ["sentinel-api", "sentinel-frontend", "sentinel-worker"]
  tags   = local.tags
}

# ---------------------------------------------------------------- IAM for tasks
data "aws_iam_policy_document" "ecs_tasks_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "execution" {
  name               = "${local.name}-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_trust.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

data "aws_iam_policy_document" "read_secrets" {
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = concat(module.secrets.secret_arns, [module.rds.master_user_secret_arn])
  }
}

resource "aws_iam_role_policy" "execution_secrets" {
  name   = "read-app-secrets"
  role   = aws_iam_role.execution.id
  policy = data.aws_iam_policy_document.read_secrets.json
}

resource "aws_iam_role" "task" {
  name               = "${local.name}-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_trust.json
}

data "aws_iam_policy_document" "task" {
  statement {
    sid       = "LakeArchive"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:ListBucket"]
    resources = [module.lake_archive.bucket_arn, "${module.lake_archive.bucket_arn}/*"]
  }
  statement {
    sid       = "SharedData"
    actions   = ["elasticfilesystem:ClientMount", "elasticfilesystem:ClientWrite"]
    resources = [aws_efs_file_system.data.arn]
  }
}

resource "aws_iam_role_policy" "task" {
  name   = "sentinel-task"
  role   = aws_iam_role.task.id
  policy = data.aws_iam_policy_document.task.json
}

# ---------------------------------------------------------------- ECS
resource "aws_ecs_cluster" "this" {
  name = local.name
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_ecs_cluster_capacity_providers" "this" {
  cluster_name       = aws_ecs_cluster.this.name
  capacity_providers = ["FARGATE", "FARGATE_SPOT"]
  default_capacity_provider_strategy {
    capacity_provider = "FARGATE"
    weight            = 1
  }
}

resource "aws_service_discovery_private_dns_namespace" "internal" {
  name = "${local.name}.local"
  vpc  = module.vpc.vpc_id
}

locals {
  shared_data = {
    file_system_id  = aws_efs_file_system.data.id
    access_point_id = aws_efs_access_point.data.id
    container_path  = "/data"
  }
}

module "api" {
  source             = "../../modules/ecs_service"
  name               = "api"
  cluster_arn        = aws_ecs_cluster.this.arn
  image              = local.api_image
  cpu                = 1024
  memory             = 2048
  port               = 8000
  environment        = local.app_environment
  secrets            = local.app_secrets
  desired_count      = var.api_desired_count
  subnet_ids         = module.vpc.private_subnets
  security_group_ids = [aws_security_group.tasks.id]
  execution_role_arn = aws_iam_role.execution.arn
  task_role_arn      = aws_iam_role.task.arn
  target_group_arn   = aws_lb_target_group.api.arn
  efs                = local.shared_data
  # Cloud Map name api.<name>.local: how the console reaches the API privately
  service_discovery_namespace_id = aws_service_discovery_private_dns_namespace.internal.id
  health_check_command           = ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)\""]
  tags                           = local.tags
}

module "frontend" {
  source             = "../../modules/ecs_service"
  name               = "frontend"
  cluster_arn        = aws_ecs_cluster.this.arn
  image              = local.frontend_image
  cpu                = 256
  memory             = 512
  port               = 3000
  environment        = { API_URL = "http://api.${local.name}.local:8000" }
  secrets            = { API_KEY = module.secrets.arn_by_name["api_key"] }
  subnet_ids         = module.vpc.private_subnets
  security_group_ids = [aws_security_group.tasks.id]
  execution_role_arn = aws_iam_role.execution.arn
  task_role_arn      = aws_iam_role.task.arn
  target_group_arn   = aws_lb_target_group.frontend.arn
  tags               = local.tags
}

# Task definition only: EventBridge Scheduler (below) or a person runs it, each time with a
# command override naming the job (ingest, serving, batch, monitor, dataset, train).
module "worker" {
  source             = "../../modules/ecs_service"
  name               = "worker"
  create_service     = false
  cluster_arn        = aws_ecs_cluster.this.arn
  image              = local.worker_image
  cpu                = 2048
  memory             = 8192 # dataset builds and training; scheduled jobs need far less
  command            = ["python", "-m", "sentinel.flows", "batch"]
  environment        = local.app_environment
  secrets            = local.app_secrets
  subnet_ids         = module.vpc.private_subnets
  security_group_ids = [aws_security_group.tasks.id]
  execution_role_arn = aws_iam_role.execution.arn
  task_role_arn      = aws_iam_role.task.arn
  efs                = local.shared_data
  tags               = local.tags
}

# ---------------------------------------------------------------- schedules
data "aws_iam_policy_document" "scheduler_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "${local.name}-scheduler"
  assume_role_policy = data.aws_iam_policy_document.scheduler_trust.json
}

data "aws_iam_policy_document" "scheduler" {
  statement {
    actions   = ["ecs:RunTask"]
    resources = [module.worker.task_definition_arn]
  }
  statement {
    actions   = ["iam:PassRole"]
    resources = [aws_iam_role.execution.arn, aws_iam_role.task.arn]
  }
}

resource "aws_iam_role_policy" "scheduler" {
  name   = "run-worker"
  role   = aws_iam_role.scheduler.id
  policy = data.aws_iam_policy_document.scheduler.json
}

resource "aws_scheduler_schedule" "jobs" {
  for_each                     = local.schedules
  name                         = "${local.name}-${each.key}"
  schedule_expression          = each.value.cron
  schedule_expression_timezone = "Europe/London"
  flexible_time_window {
    mode                      = "FLEXIBLE"
    maximum_window_in_minutes = 60
  }
  target {
    arn      = aws_ecs_cluster.this.arn
    role_arn = aws_iam_role.scheduler.arn
    # RunTask overrides: same image, a different job
    input = jsonencode({
      containerOverrides = [{ name = "worker", command = each.value.command }]
    })
    ecs_parameters {
      task_definition_arn = module.worker.task_definition_arn
      launch_type         = "FARGATE"
      network_configuration {
        subnets          = module.vpc.private_subnets
        security_groups  = [aws_security_group.tasks.id]
        assign_public_ip = false
      }
    }
    retry_policy {
      maximum_retry_attempts = 2
    }
  }
}

# ---------------------------------------------------------------- CI and cost guard-rails
module "github_oidc" {
  source              = "../../modules/github_oidc"
  github_repository   = var.github_repository
  ecr_repository_arns = module.ecr.repository_arns
  ecs_cluster_arn     = aws_ecs_cluster.this.arn
  pass_role_arns      = [aws_iam_role.execution.arn, aws_iam_role.task.arn]
  tags                = local.tags
}

module "budget" {
  source = "../../modules/budget"
  email  = var.budget_email
}
