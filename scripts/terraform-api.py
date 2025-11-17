from http.server import HTTPServer, BaseHTTPRequestHandler
import subprocess
import json
import os
import logging
from datetime import datetime

# Configuration
TERRAFORM_DIR = os.getenv('TERRAFORM_DIR', '/path/to/terraform')
AUTH_TOKEN = os.getenv('AUTH_TOKEN', 'your-secret-token-here')
PORT = int(os.getenv('PORT', '8080'))

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/terraform-api.log'),
        logging.StreamHandler()
    ]
)

class TerraformAPIHandler(BaseHTTPRequestHandler):
    
    def do_POST(self):
        """Handle POST requests to trigger Terraform"""
        
        # Check path
        if self.path != '/restart-process':
            self.send_error(404, 'Not Found')
            return
        
        # Verify authentication
        auth_header = self.headers.get('Authorization')
        if not auth_header or auth_header != f'Bearer {AUTH_TOKEN}':
            logging.warning(f'Unauthorized access attempt from {self.client_address[0]}')
            self.send_error(401, 'Unauthorized')
            return
        
        # Read request body (optional - for future parameters)
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length) if content_length > 0 else b'{}'
        
        try:
            request_data = json.loads(body)
            logging.info(f'Received restart request from {self.client_address[0]}: {request_data}')
        except json.JSONDecodeError:
            request_data = {}
        
        # Execute Terraform
        try:
            result = self.execute_terraform()
            
            # Send success response
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            response = {
                'status': 'success',
                'message': 'Process restart initiated successfully',
                'timestamp': datetime.utcnow().isoformat(),
                'output': result
            }
            self.wfile.write(json.dumps(response).encode())
            
        except Exception as e:
            logging.error(f'Error executing Terraform: {str(e)}')
            
            self.send_response(500)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            
            response = {
                'status': 'error',
                'message': f'Failed to restart process: {str(e)}',
                'timestamp': datetime.utcnow().isoformat()
            }
            self.wfile.write(json.dumps(response).encode())
    
    def execute_terraform(self):
        """Execute Terraform apply command"""
        logging.info(f'Executing Terraform in directory: {TERRAFORM_DIR}')
        
        # Change to Terraform directory and run apply
        result = subprocess.run(
            ['terraform', 'apply', '-auto-approve'],
            cwd=TERRAFORM_DIR,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        if result.returncode != 0:
            raise Exception(f'Terraform failed: {result.stderr}')
        
        logging.info('Terraform apply completed successfully')
        return result.stdout
    
    def do_GET(self):
        """Health check endpoint"""
        if self.path == '/health':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            response = {'status': 'healthy', 'service': 'terraform-restart-api'}
            self.wfile.write(json.dumps(response).encode())
        else:
            self.send_error(404, 'Not Found')
    
    def log_message(self, format, *args):
        """Override to use custom logging"""
        logging.info(f'{self.client_address[0]} - {format % args}')

def run_server():
    server_address = ('', PORT)
    httpd = HTTPServer(server_address, TerraformAPIHandler)
    logging.info(f'Starting Terraform API server on port {PORT}')
    logging.info(f'Terraform directory: {TERRAFORM_DIR}')
    httpd.serve_forever()

if __name__ == '__main__':
    run_server()
