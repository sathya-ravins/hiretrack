variable "project" {
  type    = string
  default = "hiretrack"
}

variable "environment" {
  type    = string
  default = "dev"
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging or prod."
  }
}

variable "region" {
  type    = string
  default = "eu-west-2"
}

variable "domain_name" {
  type        = string
  description = "Public host name for the web app, e.g. hiretrack.example.com."
}

variable "certificate_arn" {
  type        = string
  description = "ACM certificate for domain_name in the same region, already validated."
}

variable "image_tag" {
  type        = string
  description = "Tag of the api and web images in ECR, normally the git commit SHA."
}

variable "alert_email" {
  type        = string
  description = "Receives the budget alerts."
}

variable "monthly_budget_usd" {
  type    = number
  default = 40
}

variable "vpc_cidr" {
  type    = string
  default = "10.30.0.0/16"
}
