# Dynatrace Workflow Integration Guide

This guide explains how to automatically trigger the Terraform restart from Dynatrace workflows when problems are detected.

## Architecture Overview

```
Dynatrace Problem Detection
         ↓
Dynatrace Workflow (Davis AI triggered)
         ↓
HTTP Request to API Server
         ↓
API Server executes Terraform
         ↓
Terraform restarts process on EC2
         ↓
Notification sent back to Dynatrace/Slack
```

## Setup Methods

There are several ways to integrate Dynatrace with Terraform:

### Method 1: API Server (Recommended)

Deploy a simple API server that receives webhooks from Dynatrace and executes Terraform.

**Advantages:**
- Clean separation of concerns
- Easy to secure with authentication tokens
- Can add additional logic and validation
- Centralized execution and logging

**Setup Steps:**

1. **Deploy the API Server**

   Copy `scripts/terraform-api.py` to your server:
   ```bash
   sudo mkdir -p /opt/terraform-restart
   sudo cp scripts/terraform-api.py /opt/terraform-restart/
   sudo chmod +x /opt/terraform-restart/terraform-api.py
   ```

2. **Configure Environment**

   Edit the service file or create an environment file:
   ```bash
   export TERRAFORM_DIR="/path/to/your/terraform"
   export AUTH_TOKEN="generate-a-secure-random-token"
   export PORT="8080"
   ```

3. **Install as System Service**

   ```bash
   sudo cp scripts/terraform-api.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable terraform-api.service
   sudo systemctl start terraform-api.service
   ```

4. **Verify Service**

   ```bash
   curl http://localhost:8080/health
   # Should return: {"status": "healthy", "service": "terraform-restart-api"}
   ```

5. **Configure Firewall/Security**

   - Ensure the API server is accessible from Dynatrace (or use a reverse proxy)
   - Use HTTPS in production (add nginx/Apache reverse proxy with SSL)
   - Restrict access by IP if possible

### Method 2: Shell Script via SSH

Use the simpler shell script approach if you prefer not to run a persistent API server.

1. **Copy the script to your server**:
   ```bash
   scp scripts/trigger-restart.sh user@your-server:/opt/scripts/
   ssh user@your-server "chmod +x /opt/scripts/trigger-restart.sh"
   ```

2. **From Dynatrace workflow**, use SSH execution or a webhook to a jump host

### Method 3: AWS Systems Manager (SSM)

For AWS environments, use SSM to execute commands without exposing SSH/API.

1. **Ensure EC2 instance has SSM agent installed**
2. **Use Dynatrace workflow to call AWS API** to trigger SSM Run Command
3. **SSM executes Terraform** on the designated instance

## Dynatrace Workflow Configuration

### Step 1: Create Workflow

1. Go to **Dynatrace → Workflows**
2. Click **Create Workflow**
3. Import the template from `dynatrace/workflow-example.json` or create manually

### Step 2: Configure Trigger

**Option A: Davis Problem Trigger**
- Trigger on specific problem types
- Use entity tags to filter (e.g., `restart:terraform`)
- Example query: `status("OPEN") AND entityTags("restart:terraform")`

**Option B: Metric Threshold Trigger**
- Trigger when specific metrics exceed thresholds
- Example: Process availability < 100%

**Option C: Manual Trigger**
- Use for testing or manual restarts

### Step 3: Add Workflow Tasks

#### Task 1: Check Problem Details
```javascript
import { execution } from '@dynatrace-sdk/automation-utils';

export default async function ({ execution_id }) {
  const ex = await execution(execution_id);
  const problem = ex.params.event;
  
  console.log('Problem:', problem.title);
  console.log('Affected:', problem.affectedEntities);
  
  return {
    problemId: problem.id,
    problemTitle: problem.title,
    affectedEntities: problem.affectedEntities
  };
}
```

#### Task 2: Call Terraform API
- **Action**: HTTP Function
- **Method**: POST
- **URL**: `https://your-server.com:8080/restart-process`
- **Headers**:
  ```json
  {
    "Authorization": "Bearer your-secret-token-here",
    "Content-Type": "application/json"
  }
  ```
- **Body**:
  ```json
  {
    "problem_id": "{{ result('check_problem').problemId }}",
    "triggered_by": "dynatrace_workflow"
  }
  ```

#### Task 3: Send Notification (Optional)
- **Action**: Slack/Email/Teams notification
- **Message**: Include problem details and restart status

### Step 4: Tag Your Entities

Add tags to EC2 hosts or services you want to monitor:

1. Go to your **Host/Service** in Dynatrace
2. Add tag: `restart:terraform`
3. Problems on tagged entities will trigger the workflow

## Testing

### Test the API Server

```bash
# Test health endpoint
curl http://your-server:8080/health

# Test restart endpoint (with authentication)
curl -X POST \
  -H "Authorization: Bearer your-secret-token-here" \
  -H "Content-Type: application/json" \
  -d '{"problem_id": "test-123", "triggered_by": "manual"}' \
  http://your-server:8080/restart-process
```

### Test the Workflow

1. **Manual Trigger**: Run the workflow manually from Dynatrace UI
2. **Simulate Problem**: Temporarily stop the process to trigger a Davis problem
3. **Check Logs**: 
   - Dynatrace workflow execution logs
   - API server logs: `tail -f /var/log/terraform-api.log`
   - Terraform logs: `tail -f /var/log/terraform-restart.log`

## Security Best Practices

1. **Use HTTPS**: Never expose the API over HTTP in production
2. **Strong Authentication**: Use long, random tokens (32+ characters)
3. **Network Restrictions**: 
   - Firewall rules to allow only Dynatrace IP ranges
   - Use VPN or private networking if possible
4. **Least Privilege**: Run API server as dedicated user with minimal permissions
5. **Audit Logging**: Log all restart attempts with timestamps and sources
6. **Secret Management**: Use environment variables or secret managers (AWS Secrets Manager, HashiCorp Vault)
7. **Rate Limiting**: Add rate limiting to prevent abuse

## Monitoring & Logging

### API Server Logs
```bash
tail -f /var/log/terraform-api.log
```

### Terraform Execution Logs
```bash
tail -f /var/log/terraform-restart.log
```

### Dynatrace Workflow Logs
- View in Dynatrace UI under Workflow Executions
- Each task shows input/output and any errors

## Troubleshooting

### API Server Issues

**Service not starting:**
```bash
sudo systemctl status terraform-api.service
sudo journalctl -u terraform-api.service -n 50
```

**Connection refused:**
- Check if service is running: `netstat -tlnp | grep 8080`
- Verify firewall rules: `sudo iptables -L`
- Check server logs

**Authentication failures:**
- Verify token matches in both places
- Check for extra whitespace in token
- Ensure header format: `Authorization: Bearer <token>`

### Terraform Issues

**Terraform apply fails:**
- Check Terraform directory exists and is accessible
- Verify SSH keys and permissions
- Test Terraform manually: `cd /path/to/terraform && terraform apply`
- Check EC2 security groups allow SSH from API server

**Process doesn't restart:**
- Verify service name: `systemctl list-units | grep <service>`
- Check service status: `systemctl status <service>`
- Review service logs: `journalctl -u <service> -n 50`

### Workflow Issues

**Workflow not triggering:**
- Verify entity tags are correct
- Check problem query matches your conditions
- Ensure workflow is active (not paused)

**HTTP request fails:**
- Test API endpoint manually with curl
- Verify URL is correct and accessible from Dynatrace
- Check authentication token

## Advanced Configurations

### Multiple Processes/Instances

Modify the API server to accept process name as parameter:

```python
# In terraform-api.py
def execute_terraform(self, process_name):
    result = subprocess.run(
        ['terraform', 'apply', '-auto-approve', 
         f'-var=process_name={process_name}'],
        cwd=TERRAFORM_DIR,
        # ... rest of configuration
    )
```

### Conditional Restarts

Add logic to check problem type or severity before restarting:

```javascript
// In Dynatrace workflow
if (problem.severity === "AVAILABILITY" && problem.status === "OPEN") {
  // Only restart for availability issues
  return { shouldRestart: true };
}
```

### Approval Gates

Add a manual approval step before restarting critical systems:

1. Add "Approve/Reject" task in workflow
2. Send notification to on-call engineer
3. Wait for manual approval before proceeding

### Multi-Region Support

Configure different API servers or Terraform workspaces per region:

```json
{
  "us-east-1": "https://api-us-east-1.example.com:8080",
  "eu-west-1": "https://api-eu-west-1.example.com:8080"
}
```

## HashiCorp Cloud Platform (HCP) Terraform Integration

### What is HCP Terraform?

**HCP Terraform** (formerly Terraform Cloud) is HashiCorp's managed service that provides:

- **Remote Execution**: Run Terraform in a consistent, secure cloud environment
- **State Management**: Centralized, encrypted state storage with locking
- **API-Driven Workflow**: Trigger Terraform runs via REST API (no self-hosted server needed!)
- **VCS Integration**: Connect to GitHub, GitLab, Bitbucket for GitOps workflows
- **Team Collaboration**: Role-based access, approval workflows, and audit logs
- **Cost Estimation**: Preview infrastructure costs before applying changes
- **Policy as Code**: Enforce compliance with Sentinel policies

### Why Use HCP Terraform for This Scenario?

**Traditional Approach (Self-hosted API)**:
- Requires maintaining an API server
- Need to manage Terraform state files
- Security concerns (SSH keys, server access)
- Manual updates and patches
- Single point of failure

**HCP Terraform Approach**:
- ✅ **No Infrastructure to Maintain**: HashiCorp manages everything
- ✅ **Built-in API**: Direct REST API for triggering runs
- ✅ **Secure State Management**: Encrypted, versioned, automatically backed up
- ✅ **Better Security**: No SSH keys on servers, API tokens with granular permissions
- ✅ **Audit Trail**: Complete history of who triggered what and when
- ✅ **High Availability**: HashiCorp's enterprise-grade infrastructure
- ✅ **Free Tier Available**: Up to 500 resources for free

### HCP Terraform Setup for This Scenario

#### Step 1: Create HCP Terraform Account

1. Go to [https://app.terraform.io/signup/account](https://app.terraform.io/signup/account)
2. Create a free account
3. Create an organization (e.g., "my-company")

#### Step 2: Configure Your Workspace

1. **Create a new workspace**:
   - Name: `ec2-process-restart`
   - Execution Mode: **API-driven workflow**
   - Auto-apply: **Enabled** (for automatic restarts)

2. **Add workspace variables**:
   ```
   ec2_instance_ip        = "1.2.3.4"          (Terraform variable)
   ssh_user               = "ec2-user"         (Terraform variable)
   ssh_private_key_path   = "~/.ssh/key.pem"  (Terraform variable, sensitive)
   process_name           = "myapp"            (Terraform variable)
   AWS_ACCESS_KEY_ID      = "AKIA..."          (Environment variable, sensitive)
   AWS_SECRET_ACCESS_KEY  = "..."             (Environment variable, sensitive)
   ```

3. **Upload SSH private key**:
   - Store as a **sensitive variable** or use **HCP Vault** integration
   - Alternative: Store key content in a variable instead of file path

#### Step 3: Configure Backend in Terraform

Update your `main.tf` to use HCP Terraform backend:

```hcl
terraform {
  cloud {
    organization = "my-company"
    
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

# Rest of your configuration...
```

#### Step 4: Generate API Token

1. Go to **User Settings → Tokens**
2. Create a new token: "Dynatrace Workflow Token"
3. Copy the token (you'll need it for Dynatrace workflow)
4. Alternatively, create a **Team Token** or **Organization Token** for better access control

#### Step 5: Get Workspace ID

```bash
# Using Terraform CLI
terraform login
terraform workspace show

# Or via API
curl \
  --header "Authorization: Bearer $TOKEN" \
  https://app.terraform.io/api/v2/organizations/my-company/workspaces/ec2-process-restart
```

The response contains your `workspace_id` (format: `ws-xxxxxxxxxxxxx`)

### Dynatrace Workflow with HCP Terraform

#### Option A: Direct API Call (Recommended)

Configure the Dynatrace workflow to call HCP Terraform API directly:

**Workflow Task Configuration:**

```json
{
  "name": "trigger_terraform_via_hcp",
  "description": "Trigger Terraform run via HCP Terraform API",
  "action": "dynatrace.automations:http-function",
  "input": {
    "url": "https://app.terraform.io/api/v2/runs",
    "method": "POST",
    "headers": {
      "Authorization": "Bearer <YOUR_HCP_TERRAFORM_TOKEN>",
      "Content-Type": "application/vnd.api+json"
    },
    "body": "{\"data\": {\"attributes\": {\"message\": \"Restart triggered by Dynatrace problem {{ result('check_problem').problemId }}\", \"auto-apply\": true}, \"type\": \"runs\", \"relationships\": {\"workspace\": {\"data\": {\"type\": \"workspaces\", \"id\": \"ws-xxxxxxxxxxxxx\"}}}}}"
  }
}
```

**Complete Workflow Example:**

```javascript
// Task 1: Check Problem
import { execution } from '@dynatrace-sdk/automation-utils';

export default async function ({ execution_id }) {
  const ex = await execution(execution_id);
  const problem = ex.params.event;
  
  return {
    problemId: problem.id,
    problemTitle: problem.title,
    severity: problem.severity
  };
}

// Task 2: Trigger HCP Terraform Run
// Action: HTTP Function
// Method: POST
// URL: https://app.terraform.io/api/v2/runs
// Headers:
{
  "Authorization": "Bearer <token>",
  "Content-Type": "application/vnd.api+json"
}

// Body:
{
  "data": {
    "attributes": {
      "message": "Dynatrace Problem: {{ result('check_problem').problemTitle }}",
      "auto-apply": true
    },
    "type": "runs",
    "relationships": {
      "workspace": {
        "data": {
          "type": "workspaces",
          "id": "ws-xxxxxxxxxxxxx"
        }
      }
    }
  }
}

// Task 3: Monitor Run Status (Optional)
// Poll the run status until completion
// GET https://app.terraform.io/api/v2/runs/{run_id}

// Task 4: Send Notification
// Include run URL and status
```

#### Option B: Using HCP Terraform Notifications

Configure HCP Terraform to send notifications back to Dynatrace:

1. **Workspace Settings → Notifications**
2. Add a **Generic Webhook** notification
3. Trigger on: **Completed runs**
4. Send to Dynatrace event ingestion API
5. Dynatrace can then correlate the restart with problem resolution

### HCP Terraform API Reference

#### Trigger a Run

```bash
curl \
  --header "Authorization: Bearer $TOKEN" \
  --header "Content-Type: application/vnd.api+json" \
  --request POST \
  --data @payload.json \
  https://app.terraform.io/api/v2/runs
```

**Payload (`payload.json`):**
```json
{
  "data": {
    "attributes": {
      "message": "Restart triggered by Dynatrace",
      "auto-apply": true
    },
    "type": "runs",
    "relationships": {
      "workspace": {
        "data": {
          "type": "workspaces",
          "id": "ws-xxxxxxxxxxxxx"
        }
      }
    }
  }
}
```

#### Get Run Status

```bash
curl \
  --header "Authorization: Bearer $TOKEN" \
  --header "Content-Type: application/vnd.api+json" \
  https://app.terraform.io/api/v2/runs/{run_id}
```

#### Cancel a Run

```bash
curl \
  --header "Authorization: Bearer $TOKEN" \
  --header "Content-Type: application/vnd.api+json" \
  --request POST \
  https://app.terraform.io/api/v2/runs/{run_id}/actions/cancel
```

### Comparison: Self-Hosted vs HCP Terraform

| Feature | Self-Hosted API | HCP Terraform |
|---------|----------------|---------------|
| **Setup Complexity** | Medium (API server + service) | Low (just configure workspace) |
| **Infrastructure** | Required (maintain server) | None (fully managed) |
| **State Management** | Manual (local/S3) | Automatic (encrypted, versioned) |
| **Security** | DIY (tokens, SSH keys) | Enterprise-grade built-in |
| **Scalability** | Limited (single server) | Unlimited (HashiCorp infrastructure) |
| **Cost** | Server costs + maintenance | Free tier, then $20/user/month |
| **Audit Logs** | Manual implementation | Built-in comprehensive logging |
| **Team Collaboration** | Not available | Built-in RBAC, approvals |
| **API Access** | Custom implementation | Official REST API |
| **High Availability** | Single point of failure | Multi-region redundancy |
| **Notifications** | Manual (add to code) | Built-in webhook support |
| **Policy Enforcement** | Manual | Sentinel policies |
| **VCS Integration** | Manual | Native GitHub/GitLab/Bitbucket |

### Advanced HCP Terraform Features for This Scenario

#### 1. Run Triggers

Set up automatic runs when dependencies change:
- Monitor configuration changes in VCS
- Chain workspaces (e.g., infrastructure → application → restart)

#### 2. Sentinel Policies

Enforce safety policies before restarts:

```python
# sentinel.hcl
import "tfrun"
import "time"

# Only allow restarts during business hours
main = rule {
  time.now.hour >= 9 and time.now.hour <= 17
}

# Require approval for production restarts
production_approval = rule when tfrun.workspace.name is "prod-restart" {
  tfrun.is_confirmed is true
}
```

#### 3. Cost Estimation

Preview infrastructure changes before applying (useful if modifying EC2 instances)

#### 4. Private Registry

Store and share custom Terraform modules across your organization

#### 5. Agent Pools

Run Terraform in your own infrastructure for sensitive environments:
- Keep SSH keys in your network
- Access private resources without VPN
- Comply with data residency requirements

### Security Best Practices with HCP Terraform

1. **API Token Management**:
   - Use **Team Tokens** instead of user tokens for automation
   - Set token expiration dates
   - Rotate tokens regularly
   - Store tokens in Dynatrace Credential Vault

2. **Variable Security**:
   - Mark sensitive variables (SSH keys, AWS credentials)
   - Use **HCP Vault** integration for dynamic credentials
   - Never commit sensitive data to VCS

3. **Workspace Permissions**:
   - Limit who can trigger runs
   - Require manual approval for production workspaces
   - Use separate workspaces for dev/staging/prod

4. **Network Security**:
   - Use **Agent Pools** for private network access
   - Configure IP allowlists if needed
   - Enable 2FA for all users

5. **Audit and Monitoring**:
   - Review run history regularly
   - Set up notifications for failed runs
   - Monitor API usage and anomalies

### Troubleshooting HCP Terraform Integration

**Run fails immediately:**
- Check workspace variables are set correctly
- Verify sensitive variables are marked as sensitive
- Review Terraform configuration syntax

**Authentication errors:**
- Confirm API token is valid and not expired
- Check token has permissions for the workspace
- Verify token is in correct format in Authorization header

**State lock errors:**
- Another run may be in progress
- Wait for current run to complete or cancel it
- Check for stuck runs in the UI

**SSH connection fails:**
- Verify SSH private key is stored correctly
- Check EC2 security group allows SSH from HCP Terraform IPs
- Review HCP Terraform's [IP ranges](https://www.terraform.io/cloud-docs/architectural-details/ip-ranges)

### Cost Considerations

**HCP Terraform Pricing (as of 2025):**

- **Free Tier**: Up to 500 resources managed, suitable for small deployments
- **Standard**: $20/user/month - includes team management, Sentinel policies
- **Plus**: $70/user/month - adds SSO, audit logs, private networking
- **Enterprise**: Custom pricing - includes air-gapped installations, premium support

**Cost Savings vs Self-Hosted:**
- No server costs ($50-200/month for EC2/VM)
- No maintenance time (2-5 hours/month)
- Built-in backup and HA (would cost extra to implement)
- **ROI**: Usually positive even on paid tiers for teams

### Migration Path

If you've already set up the self-hosted API server, you can migrate to HCP Terraform:

1. **Keep existing setup** running during transition
2. **Configure HCP Terraform workspace** with same variables
3. **Test** HCP Terraform runs manually
4. **Update Dynatrace workflow** to use HCP Terraform API
5. **Run in parallel** for a few days to validate
6. **Switch over** and decommission self-hosted server
7. **Celebrate** reduced maintenance burden! 🎉

### When to Use Each Approach

**Use Self-Hosted API Server when:**
- You have strict data residency requirements
- Need complete control over execution environment
- Already have infrastructure automation in place
- Air-gapped or highly restricted network
- Very cost-sensitive (small scale)

**Use HCP Terraform when:**
- Want to minimize operational overhead
- Need enterprise features (RBAC, audit logs, policies)
- Require high availability and disaster recovery
- Team collaboration is important
- Prefer managed services over self-hosting
- Want official API support and SLA

### Additional Resources

- [HCP Terraform Documentation](https://www.terraform.io/cloud-docs)
- [HCP Terraform API Reference](https://www.terraform.io/cloud-docs/api-docs)
- [Run API Documentation](https://www.terraform.io/cloud-docs/api-docs/run)
- [Workspace Variables API](https://www.terraform.io/cloud-docs/api-docs/workspace-variables)
- [HCP Terraform Pricing](https://www.hashicorp.com/products/terraform/pricing)

## Support & Resources

- [Dynatrace Workflows Documentation](https://docs.dynatrace.com/docs/platform-modules/automations/workflows)
- [Terraform Documentation](https://www.terraform.io/docs)
- [AWS EC2 Documentation](https://docs.aws.amazon.com/ec2/)
