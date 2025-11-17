terraform {
  required_version = ">= 1.0"
  
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# Null resource to restart the process on EC2
resource "null_resource" "restart_process" {
  # This will trigger the restart every time you apply
  # Remove or modify the timestamp trigger if you want different behavior
  triggers = {
    always_run = timestamp()
  }

  connection {
    type        = "ssh"
    host        = var.ec2_instance_ip
    user        = var.ssh_user
    private_key = file(var.ssh_private_key_path)
    timeout     = "2m"
  }

  provisioner "remote-exec" {
    inline = [
      "echo 'Restarting process: ${var.process_name}'",
      "sudo systemctl restart ${var.process_name}",
      "echo 'Process restarted successfully'",
      "sudo systemctl status ${var.process_name} --no-pager"
    ]
  }
}

output "restart_timestamp" {
  value       = null_resource.restart_process.triggers.always_run
  description = "Timestamp when the process restart was triggered"
}
