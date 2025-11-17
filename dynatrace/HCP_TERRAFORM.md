# HCP Terraform Configuration for EC2 Process Restart

This directory contains configurations for using HCP Terraform (formerly Terraform Cloud) with Dynatrace workflows.

## Quick Start with HCP Terraform

### 1. Update Backend Configuration

Replace the `terraform` block in `main.tf`:

```hcl
terraform {
  cloud {
    organization = "YOUR_ORGANIZATION_NAME"
    
    workspaces {
      name = "ec2-process-restart"
    }
  }
  
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

### 2. Login to HCP Terraform

```bash
cd ..
terraform login
```

Follow the prompts to authenticate with HCP Terraform.

### 3. Initialize with HCP Backend

```bash
terraform init
```

This will migrate your state to HCP Terraform.

### 4. Configure Workspace Variables

In HCP Terraform UI (https://app.terraform.io):

1. Navigate to your workspace: **Workspaces → ec2-process-restart → Variables**
2. Add the following Terraform variables:
   - `aws_region` = `us-east-1` (or your region)
   - `ec2_instance_ip` = `1.2.3.4` (your EC2 IP)
   - `ssh_user` = `ec2-user` (or appropriate user)
   - `ssh_private_key_path` = `/tmp/ssh-key` (will store key content)
   - `process_name` = `your-service-name`

3. Add environment variables:
   - `AWS_ACCESS_KEY_ID` = `AKIA...` (mark as sensitive)
   - `AWS_SECRET_ACCESS_KEY` = `...` (mark as sensitive)

4. Add SSH key as file content:
   - Create a variable named `TF_VAR_ssh_private_key_content` (sensitive)
   - Paste the entire SSH private key content
   - Update main.tf to write this to a file (see below)

### 5. Handle SSH Key in HCP Terraform

Since HCP Terraform runs remotely, you need to inject the SSH key. Update your `main.tf`:

```hcl
variable "ssh_private_key_content" {
  description = "Content of the SSH private key"
  type        = string
  sensitive   = true
}

resource "local_file" "ssh_key" {
  content         = var.ssh_private_key_content
  filename        = "/tmp/terraform-ssh-key"
  file_permission = "0600"
}

resource "null_resource" "restart_process" {
  triggers = {
    always_run = timestamp()
  }

  connection {
    type        = "ssh"
    host        = var.ec2_instance_ip
    user        = var.ssh_user
    private_key = var.ssh_private_key_content  # Use content directly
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
```

### 6. Get Your Workspace ID

```bash
# Option 1: Via Terraform CLI
terraform workspace show

# Option 2: Via API
curl \
  --header "Authorization: Bearer $TERRAFORM_TOKEN" \
  https://app.terraform.io/api/v2/organizations/YOUR_ORG/workspaces/ec2-process-restart \
  | jq -r '.data.id'

# Option 3: From HCP Terraform UI
# Settings → General → Workspace ID (format: ws-xxxxxxxxxxxxx)
```

### 7. Generate API Token

1. Go to https://app.terraform.io/app/settings/tokens
2. Create a new token: "Dynatrace Workflow"
3. Copy the token (starts with `TFE_` or similar)
4. Store securely - you'll need it for the Dynatrace workflow

### 8. Import Dynatrace Workflow

1. Open `workflow-hcp-terraform.json`
2. Replace placeholders:
   - `YOUR_HCP_TERRAFORM_TOKEN_HERE` → your API token
   - `ws-xxxxxxxxxxxxx` → your workspace ID
   - `YOUR_ORG` → your organization name
   - `C0XXXXXXXXX` → your Slack channel ID (if using Slack)
3. Import into Dynatrace: **Workflows → Import**

### 9. Test the Integration

#### Test Terraform Run Manually

In HCP Terraform UI:
1. Go to **Workspaces → ec2-process-restart**
2. Click **Actions → Start new run**
3. Add message: "Manual test"
4. Click **Start run**
5. Verify the process restarts on EC2

#### Test via API

```bash
# Set your token and workspace ID
export TF_TOKEN="your-token-here"
export WORKSPACE_ID="ws-xxxxxxxxxxxxx"

# Trigger a run
curl \
  --header "Authorization: Bearer $TF_TOKEN" \
  --header "Content-Type: application/vnd.api+json" \
  --request POST \
  --data '{
    "data": {
      "attributes": {
        "message": "Test from API",
        "auto-apply": true
      },
      "type": "runs",
      "relationships": {
        "workspace": {
          "data": {
            "type": "workspaces",
            "id": "'"$WORKSPACE_ID"'"
          }
        }
      }
    }
  }' \
  https://app.terraform.io/api/v2/runs
```

#### Test Dynatrace Workflow

1. Go to **Dynatrace → Workflows**
2. Find your imported workflow
3. Click **Run** (manual trigger)
4. Check execution logs

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Dynatrace                            │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Davis AI Problem Detection                           │  │
│  │   • Process down                                     │  │
│  │   • Entity tagged: restart:terraform                 │  │
│  └────────────────────┬─────────────────────────────────┘  │
│                       │                                     │
│  ┌────────────────────▼─────────────────────────────────┐  │
│  │ Workflow Execution                                   │  │
│  │   1. Check problem details                           │  │
│  │   2. Call HCP Terraform API                          │  │
│  │   3. Monitor run status                              │  │
│  │   4. Send notification                               │  │
│  └────────────────────┬─────────────────────────────────┘  │
└────────────────────────┼─────────────────────────────────────┘
                         │ HTTPS (REST API)
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              HCP Terraform (Cloud)                          │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Workspace: ec2-process-restart                       │  │
│  │   • State: Encrypted & Versioned                     │  │
│  │   • Variables: SSH keys, AWS creds                   │  │
│  │   • Execution: Managed runners                       │  │
│  └────────────────────┬─────────────────────────────────┘  │
└────────────────────────┼─────────────────────────────────────┘
                         │ SSH Connection
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                    EC2 Instance                             │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Terraform Provisioner                                │  │
│  │   • Connects via SSH                                 │  │
│  │   • Executes: systemctl restart <service>            │  │
│  │   • Returns status                                   │  │
│  └────────────────────┬─────────────────────────────────┘  │
│                       │                                     │
│  ┌────────────────────▼─────────────────────────────────┐  │
│  │ Process Restarted                                    │  │
│  │   ✓ Service back online                              │  │
│  │   ✓ Dynatrace detects recovery                       │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Benefits of HCP Terraform

✅ **No Infrastructure**: No need to maintain API servers
✅ **Built-in API**: Direct REST API for triggering runs
✅ **Secure State**: Encrypted, versioned state management
✅ **Audit Logs**: Complete history of all runs
✅ **Team Access**: Role-based access control
✅ **High Availability**: Enterprise-grade reliability
✅ **Cost Effective**: Free tier available

## Workspace Settings Recommendations

### General Settings
- **Execution Mode**: Remote (default)
- **Apply Method**: Auto apply (for automatic restarts)
- **Terraform Version**: Latest stable
- **Working Directory**: Leave empty (root)

### Notifications
Configure notifications to send updates back to Dynatrace:

1. **Workspace Settings → Notifications**
2. **Add notification**:
   - **Type**: Generic
   - **Name**: "Dynatrace Events"
   - **URL**: `https://YOUR_ENV.live.dynatrace.com/api/v2/events/ingest`
   - **Token**: Dynatrace API token with `events.ingest` permission
   - **Triggers**: Run completed, Run errored
   - **Payload**:
   ```json
   {
     "eventType": "CUSTOM_INFO",
     "title": "Terraform Run {{ notification_configuration.name }}",
     "properties": {
       "run_id": "{{ run.id }}",
       "status": "{{ run.status }}",
       "workspace": "{{ workspace.name }}"
     }
   }
   ```

### Run Triggers (Optional)
Set up automatic runs when VCS changes:

1. **Workspace Settings → Version Control**
2. **Connect to VCS**: GitHub/GitLab/Bitbucket
3. **Select repository**: Your Terraform repo
4. **VCS branch**: main
5. **Automatic speculative plans**: Enabled

## Security Considerations

### API Token Security
- Store tokens in Dynatrace Credential Vault
- Use Team Tokens instead of personal tokens
- Set token descriptions: "Dynatrace Workflow - EC2 Restart"
- Rotate tokens quarterly

### Workspace Permissions
- Limit who can manually trigger runs
- Consider requiring manual approval for production
- Use separate workspaces for dev/staging/prod

### Network Security
HCP Terraform outbound IPs: Check [IP ranges](https://www.terraform.io/cloud-docs/architectural-details/ip-ranges)

Update EC2 security group to allow SSH from HCP Terraform:
```hcl
resource "aws_security_group_rule" "hcp_terraform_ssh" {
  type              = "ingress"
  from_port         = 22
  to_port           = 22
  protocol          = "tcp"
  cidr_blocks       = ["75.2.98.97/32", "99.83.150.238/32"]  # HCP Terraform IPs
  security_group_id = "sg-xxxxx"
}
```

### Sensitive Data
- Mark all sensitive variables in workspace
- Use HCP Vault integration for dynamic credentials
- Enable audit logs (Plus/Enterprise tier)

## Troubleshooting

### Run fails with "Variables not set"
- Check all required variables are defined in workspace
- Verify variable names match exactly (case-sensitive)
- Ensure sensitive variables are marked correctly

### SSH connection timeout
- Verify EC2 security group allows SSH from HCP Terraform IPs
- Check EC2 instance is running and accessible
- Verify SSH key is correct and permissions are 0600

### Dynatrace workflow fails to trigger run
- Verify API token is valid and not expired
- Check workspace ID is correct (starts with `ws-`)
- Ensure Content-Type header is `application/vnd.api+json`
- Review Dynatrace workflow execution logs

### State lock errors
- Another run may be in progress
- Wait for current run to complete
- Force unlock if needed (use with caution):
  ```bash
  terraform force-unlock LOCK_ID
  ```

## Cost

**HCP Terraform Pricing:**
- **Free**: Up to 500 resources
- **Standard**: $20/user/month
- **Plus**: $70/user/month (SSO, audit logs)
- **Enterprise**: Custom pricing

For this use case (single workspace, 1-2 resources), **Free tier is sufficient**.

## Support

- [HCP Terraform Documentation](https://www.terraform.io/cloud-docs)
- [API Documentation](https://www.terraform.io/cloud-docs/api-docs)
- [Community Forum](https://discuss.hashicorp.com/c/terraform-cloud)
- [Support Portal](https://support.hashicorp.com) (paid plans)
