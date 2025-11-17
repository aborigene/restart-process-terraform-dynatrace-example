# EC2 Process Restart with Terraform

This Terraform configuration allows you to restart a process running on an EC2 instance using SSH remote execution.

## Prerequisites

1. **AWS Credentials**: Configure AWS credentials via environment variables or AWS CLI
2. **SSH Access**: Ensure you have SSH access to the EC2 instance
3. **Security Group**: The EC2 instance's security group must allow SSH (port 22) from your IP
4. **Private Key**: Have the SSH private key file available locally
5. **Systemd Service**: The process should be managed by systemd on the EC2 instance

## Configuration

1. Copy the example variables file:
   ```bash
   cp terraform.tfvars.example terraform.tfvars
   ```

2. Edit `terraform.tfvars` with your values:
   - `ec2_instance_ip`: Public IP or hostname of your EC2 instance
   - `ssh_user`: SSH user (e.g., `ec2-user` for Amazon Linux, `ubuntu` for Ubuntu)
   - `ssh_private_key_path`: Path to your SSH private key (.pem file)
   - `process_name`: Name of the systemd service to restart
   - `aws_region`: AWS region (optional, defaults to us-east-1)

## Usage

1. **Initialize Terraform**:
   ```bash
   terraform init
   ```

2. **Review the plan**:
   ```bash
   terraform plan
   ```

3. **Apply to restart the process**:
   ```bash
   terraform apply
   ```

4. **Confirm** by typing `yes` when prompted

The process will be restarted on the EC2 instance and the status will be displayed.

## How It Works

- Uses a `null_resource` with a `remote-exec` provisioner
- Connects to the EC2 instance via SSH
- Executes `systemctl restart <process_name>` command
- The `timestamp()` trigger ensures the restart runs every time you apply
- Displays the service status after restart

## Alternative: Restart Without Timestamp Trigger

If you want to restart only when variables change (not every apply), remove the `triggers` block from the `null_resource` in `main.tf`:

```hcl
resource "null_resource" "restart_process" {
  # No triggers - will only run when variables change
  
  connection {
    # ... connection details
  }
  
  provisioner "remote-exec" {
    # ... restart commands
  }
}
```

## Troubleshooting

- **Connection timeout**: Check security group rules and instance public IP
- **Permission denied**: Verify SSH key permissions (`chmod 400 your-key.pem`)
- **Service not found**: Confirm the service name with `systemctl list-units | grep <name>`
- **Restart fails**: Check service logs with `journalctl -u <service_name> -n 50`

## Triggering from Dynatrace Workflows

You can automatically trigger this Terraform configuration from Dynatrace workflows when problems are detected. See the [Dynatrace Integration Guide](./dynatrace/INTEGRATION.md) for detailed setup instructions.

### Quick Overview

1. **Setup API Server**: Deploy the Python API server (`scripts/terraform-api.py`) on a machine that has access to Terraform
2. **Configure Workflow**: Import the workflow template from `dynatrace/workflow-example.json`
3. **Tag Entities**: Add the `restart:terraform` tag to entities you want to monitor
4. **Automatic Response**: When Dynatrace detects a problem, the workflow triggers Terraform to restart the process

See detailed documentation in the `dynatrace/` directory.

## Notes

- This configuration assumes the process is managed by systemd
- If using a different init system (e.g., upstart, SysV), modify the restart command accordingly
- For Docker containers, you could use `docker restart <container_name>` instead
