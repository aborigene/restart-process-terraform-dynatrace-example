#!/bin/bash
#
# Script to execute Terraform apply via API call
# This script can be hosted on a server and called by Dynatrace workflows
#

set -e

# Configuration
TERRAFORM_DIR="${TERRAFORM_DIR:-/path/to/terraform}"
LOG_FILE="${LOG_FILE:-/var/log/terraform-restart.log}"

# Function to log messages
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# Validate request (optional - add authentication token check)
AUTH_TOKEN="${AUTH_TOKEN:-}"
if [ -n "$AUTH_TOKEN" ]; then
    EXPECTED_TOKEN="${EXPECTED_TOKEN:-your-secret-token}"
    if [ "$AUTH_TOKEN" != "$EXPECTED_TOKEN" ]; then
        log "ERROR: Invalid authentication token"
        exit 1
    fi
fi

log "Starting Terraform process restart"

# Change to Terraform directory
cd "$TERRAFORM_DIR" || {
    log "ERROR: Failed to change to Terraform directory: $TERRAFORM_DIR"
    exit 1
}

# Run Terraform apply
log "Executing terraform apply..."
terraform apply -auto-approve 2>&1 | tee -a "$LOG_FILE"

if [ ${PIPESTATUS[0]} -eq 0 ]; then
    log "SUCCESS: Terraform apply completed successfully"
    echo '{"status": "success", "message": "Process restarted successfully"}'
    exit 0
else
    log "ERROR: Terraform apply failed"
    echo '{"status": "error", "message": "Failed to restart process"}'
    exit 1
fi
