variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "vpc_name" {
  type    = string
  default = "example-main-vpc"
}

variable "desired_count" {
  type    = number
  default = 1
}
