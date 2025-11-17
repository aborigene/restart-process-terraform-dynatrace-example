variable "aws_region" {
  description = "AWS region where the EC2 instance is located"
  type        = string
  default     = "us-east-1"
}

variable "ec2_instance_ip" {
  description = "Public IP address or hostname of the EC2 instance"
  type        = string
}

variable "ssh_user" {
  description = "SSH user for connecting to the EC2 instance"
  type        = string
  default     = "ec2-user"
}

variable "ssh_private_key_path" {
  description = "Path to the SSH private key file"
  type        = string
}

variable "process_name" {
  description = "Name of the systemd service to restart"
  type        = string
}
