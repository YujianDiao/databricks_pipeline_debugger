# Setup Guide: LLM-Based Pipeline Debugging System

This guide walks you through setting up the LLM-based pipeline debugging system from scratch.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Initial Setup](#initial-setup)
3. [Configuration](#configuration)
4. [Database Setup](#database-setup)
5. [Integration Setup](#integration-setup)
6. [Testing](#testing)
7. [Deployment](#deployment)
8. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### Required Software

- **Python 3.11 or higher**
  ```bash
  python --version  # Should be 3.11+
  ```

- **PostgreSQL 14 or higher**
  ```bash
  psql --version
  ```

- **Redis 7 or higher**
  ```bash
  redis-cli --version
  ```

- **Git**
  ```bash
  git --version
  ```

### Required Access

You'll need API access to the following services:

- ✅ **Jira** - API token with read/write access to tickets
- ✅ **Confluence** - API token with read/write access to pages
- ✅ **Databricks** - Personal access token with job and cluster access
- ✅ **GitLab** - Personal access token with repository read/write access
- ✅ **LLM Provider** - API key for OpenAI or Anthropic

### System Requirements

- **RAM**: Minimum 4GB, recommended 8GB+
- **Storage**: Minimum 10GB free space
- **Network**: Outbound HTTPS access to all services

---

## Initial Setup

### Step 1: Clone the Repository

```bash
git clone <repository-url>
cd databricks_pipeline_debugger
```

### Step 2: Create Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Linux/macOS:
source venv/bin/activate

# On Windows:
venv\Scripts\activate
```

### Step 3: Install Dependencies

```bash
# Upgrade pip
pip install --upgrade pip

# Install required packages
pip install -r requirements.txt

# Verify installation
pip list
```

### Step 4: Verify Installation

```bash
# Test Python imports
python -c "import openai, langchain, jira; print('All imports successful')"
```

---

## Configuration

### Step 1: Create Environment File

```bash
# Copy example environment file
cp .env.example .env

# Edit the file with your credentials
nano .env  # or use your preferred editor
```

### Step 2: Configure Jira Access

1. **Generate Jira API Token**:
   - Go to: https://id.atlassian.com/manage-profile/security/api-tokens
   - Click "Create API token"
   - Copy the token

2. **Update .env**:
   ```bash
   JIRA_URL=https://your-company.atlassian.net
   JIRA_USERNAME=your-email@company.com
   JIRA_API_TOKEN=your-jira-token-here
   ```

3. **Test Connection**:
   ```bash
   python -c "
   from src.integrations.jira_client import JiraClient
   from dotenv import load_dotenv
   load_dotenv()
   client = JiraClient()
   print('Jira connection successful')
   "
   ```

### Step 3: Configure Confluence Access

1. **Use Same Jira Token** (if using Atlassian Cloud):
   ```bash
   CONFLUENCE_URL=https://your-company.atlassian.net/wiki
   CONFLUENCE_USERNAME=your-email@company.com
   CONFLUENCE_API_TOKEN=same-as-jira-token
   ```

2. **Find Space Key**:
   - Navigate to your Confluence space
   - Look in the URL: `/wiki/spaces/SPACEKEY/`
   - Update configuration:
   ```bash
   CONFLUENCE_SPACE_KEY=SPACEKEY
   ```

### Step 4: Configure Databricks Access

1. **Generate Personal Access Token**:
   - In Databricks workspace: Settings → User Settings → Access Tokens
   - Click "Generate New Token"
   - Copy the token

2. **Update .env**:
   ```bash
   DATABRICKS_WORKSPACE_URL=https://your-workspace.cloud.databricks.com
   DATABRICKS_TOKEN=your-databricks-token
   ```

3. **Test Connection**:
   ```bash
   python -c "
   from databricks.sdk import WorkspaceClient
   from dotenv import load_dotenv
   import os
   load_dotenv()

   client = WorkspaceClient(
       host=os.getenv('DATABRICKS_WORKSPACE_URL'),
       token=os.getenv('DATABRICKS_TOKEN')
   )

   # List first 5 jobs
   jobs = list(client.jobs.list(limit=5))
   print(f'Found {len(jobs)} jobs')
   "
   ```

### Step 5: Configure GitLab Access

1. **Generate Personal Access Token**:
   - In GitLab: User Settings → Access Tokens
   - Scopes: `api`, `read_repository`, `write_repository`
   - Create token

2. **Find Project ID**:
   - Navigate to your project
   - Look under project name or in Settings → General

3. **Update .env**:
   ```bash
   GITLAB_URL=https://gitlab.company.com
   GITLAB_TOKEN=your-gitlab-token
   GITLAB_PROJECT_ID=123
   ```

### Step 6: Configure LLM Provider

#### Option A: OpenAI

1. **Get API Key**:
   - Go to: https://platform.openai.com/api-keys
   - Create new secret key

2. **Update .env**:
   ```bash
   LLM_PROVIDER=openai
   OPENAI_API_KEY=sk-your-key-here
   OPENAI_MODEL=gpt-4-turbo
   ```

#### Option B: Anthropic Claude

1. **Get API Key**:
   - Go to: https://console.anthropic.com/settings/keys
   - Create new key

2. **Update .env**:
   ```bash
   LLM_PROVIDER=anthropic
   ANTHROPIC_API_KEY=sk-ant-your-key-here
   ANTHROPIC_MODEL=claude-3-opus-20240229
   ```

### Step 7: Configure Monitored Engineers

Edit `config/system_config.yaml`:

```yaml
monitored_engineers:
  - email: "john.doe@company.com"
    jira_username: "jdoe"
    gitlab_username: "jdoe"
    slack_user_id: "U12345678"  # Optional

  - email: "jane.smith@company.com"
    jira_username: "jsmith"
    gitlab_username: "jsmith"
    slack_user_id: "U87654321"  # Optional
```

To find Slack User IDs:
- In Slack, click on a user's profile
- Click "More" → "Copy member ID"

---

## Database Setup

### Step 1: Install PostgreSQL

**On Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install postgresql postgresql-contrib
sudo systemctl start postgresql
```

**On macOS:**
```bash
brew install postgresql@14
brew services start postgresql@14
```

**On Windows:**
- Download installer from https://www.postgresql.org/download/windows/
- Run installer and follow prompts

### Step 2: Create Database

```bash
# Connect to PostgreSQL
sudo -u postgres psql

# In PostgreSQL shell:
CREATE DATABASE pipeline_debugger;
CREATE USER pipeline_user WITH PASSWORD 'secure_password_here';
GRANT ALL PRIVILEGES ON DATABASE pipeline_debugger TO pipeline_user;

# Exit
\q
```

### Step 3: Update Database Configuration

In `.env`:
```bash
DB_HOST=localhost
DB_PORT=5432
DB_NAME=pipeline_debugger
DB_USERNAME=pipeline_user
DB_PASSWORD=secure_password_here
```

### Step 4: Initialize Database Schema

```bash
# Create tables
python -m src.utils.db_init

# Verify
python -c "
from src.models.workflow import WorkflowState
from sqlalchemy import create_engine
import os
from dotenv import load_dotenv
load_dotenv()

engine = create_engine(os.getenv('DATABASE_URL'))
print('Database connection successful')
"
```

### Step 5: Install Redis

**On Ubuntu/Debian:**
```bash
sudo apt install redis-server
sudo systemctl start redis-server
```

**On macOS:**
```bash
brew install redis
brew services start redis
```

**Test Redis:**
```bash
redis-cli ping
# Should return: PONG
```

---

## Integration Setup

### Jira Custom Fields

1. **Identify Custom Fields**:
   ```bash
   python scripts/list_jira_fields.py
   ```

2. **Update Configuration**:
   In `config/system_config.yaml`:
   ```yaml
   agents:
     context_analyzer:
       jira:
         custom_fields:
           pipeline_job_id: "customfield_10001"
           databricks_workspace: "customfield_10002"
   ```

### Confluence Parent Page

1. **Find Parent Page ID**:
   - Navigate to the page where you want to store debugging reports
   - Look in the URL: `/pages/123456/Page+Title`
   - The number is the page ID

2. **Update Configuration**:
   ```bash
   CONFLUENCE_PARENT_PAGE_ID=123456
   ```

### Slack Integration (Optional)

1. **Create Slack App**:
   - Go to: https://api.slack.com/apps
   - Create new app
   - Add "Incoming Webhooks" feature
   - Copy webhook URL

2. **Update .env**:
   ```bash
   SLACK_ENABLED=true
   SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/WEBHOOK/URL
   SLACK_CHANNEL=#pipeline-alerts
   ```

---

## Testing

### Unit Tests

```bash
# Run all unit tests
pytest tests/unit/ -v

# Run specific test module
pytest tests/unit/test_agents/test_context_analyzer.py -v

# Run with coverage
pytest tests/unit/ --cov=src --cov-report=html
```

### Integration Tests

```bash
# Set test mode in .env
USE_MOCK_INTEGRATIONS=false

# Run integration tests
pytest tests/integration/ -v

# Test specific integration
pytest tests/integration/test_jira_integration.py -v
```

### End-to-End Test

```bash
# Create a test ticket in Jira
python scripts/create_test_ticket.py

# Run the orchestrator manually
python -m src.main --ticket PROJ-123 --debug

# Check results in logs
tail -f logs/application.log
```

### Validate Configuration

```bash
# Validate all configurations
python scripts/validate_config.py

# Test all integrations
python scripts/test_integrations.py
```

---

## Deployment

### Option 1: Local Deployment (Development)

```bash
# Start services
sudo systemctl start postgresql
sudo systemctl start redis

# Activate virtual environment
source venv/bin/activate

# Run application
python -m src.main

# In another terminal, monitor logs
tail -f logs/application.log
```

### Option 2: Docker Deployment

1. **Build Docker Image**:
   ```bash
   docker build -t pipeline-debugger:latest -f docker/Dockerfile .
   ```

2. **Run with Docker Compose**:
   ```bash
   docker-compose -f docker/docker-compose.yaml up -d
   ```

3. **View Logs**:
   ```bash
   docker-compose logs -f orchestrator
   ```

4. **Stop Services**:
   ```bash
   docker-compose down
   ```

### Option 3: Kubernetes Deployment

1. **Create Namespace**:
   ```bash
   kubectl create namespace pipeline-debugger
   ```

2. **Create Secrets**:
   ```bash
   kubectl create secret generic pipeline-debugger-secrets \
     --from-env-file=.env \
     --namespace=pipeline-debugger
   ```

3. **Create ConfigMap**:
   ```bash
   kubectl create configmap pipeline-debugger-config \
     --from-file=config/system_config.yaml \
     --namespace=pipeline-debugger
   ```

4. **Deploy Application**:
   ```bash
   kubectl apply -f k8s/ --namespace=pipeline-debugger
   ```

5. **Check Status**:
   ```bash
   kubectl get pods -n pipeline-debugger
   kubectl logs -f deployment/pipeline-debugger -n pipeline-debugger
   ```

6. **Access Metrics**:
   ```bash
   kubectl port-forward -n pipeline-debugger \
     deployment/pipeline-debugger 9090:9090

   # Access at: http://localhost:9090/metrics
   ```

---

## Monitoring Setup

### Prometheus

1. **Install Prometheus**:
   ```bash
   # Docker
   docker run -d \
     --name prometheus \
     -p 9090:9090 \
     -v ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml \
     prom/prometheus
   ```

2. **Configure Scraping**:
   In `monitoring/prometheus.yml`:
   ```yaml
   scrape_configs:
     - job_name: 'pipeline_debugger'
       static_configs:
         - targets: ['localhost:9090']
   ```

3. **Access UI**: http://localhost:9090

### Grafana

1. **Install Grafana**:
   ```bash
   docker run -d \
     --name grafana \
     -p 3000:3000 \
     grafana/grafana
   ```

2. **Add Data Source**:
   - Login: http://localhost:3000 (admin/admin)
   - Add Prometheus data source
   - URL: http://prometheus:9090

3. **Import Dashboard**:
   - Import `monitoring/grafana_dashboard.json`

---

## Troubleshooting

### Issue: Cannot Connect to Jira

**Symptoms**: `AuthenticationError` or `ConnectionError`

**Solutions**:
1. Verify API token is correct
2. Check username is email address (for Atlassian Cloud)
3. Ensure URL includes protocol: `https://`
4. Test with curl:
   ```bash
   curl -u email@company.com:api-token \
     https://your-company.atlassian.net/rest/api/3/myself
   ```

### Issue: LLM Rate Limits

**Symptoms**: `RateLimitError` from OpenAI/Anthropic

**Solutions**:
1. Reduce `max_concurrent_workflows` in config
2. Increase `poll_interval_minutes`
3. Implement request throttling
4. Upgrade LLM API tier

### Issue: Database Connection Failed

**Symptoms**: `OperationalError: could not connect to server`

**Solutions**:
1. Check PostgreSQL is running:
   ```bash
   sudo systemctl status postgresql
   ```
2. Verify credentials in `.env`
3. Check PostgreSQL allows connections:
   ```bash
   sudo nano /etc/postgresql/14/main/postgresql.conf
   # Ensure: listen_addresses = 'localhost'
   ```
4. Check `pg_hba.conf` for authentication settings

### Issue: Workflows Stuck in IN_PROGRESS

**Symptoms**: Workflows never complete

**Solutions**:
1. Check agent logs for errors:
   ```bash
   grep "ERROR" logs/application.log
   ```
2. Verify LLM API connectivity
3. Increase timeout values in config
4. Check Databricks API access

### Issue: No Tickets Being Detected

**Symptoms**: System runs but finds no tickets

**Solutions**:
1. Verify JQL query:
   ```bash
   python scripts/test_jql_query.py
   ```
2. Check engineer email matches Jira assignee
3. Verify ticket status and type match query
4. Check polling interval hasn't passed

### Debug Mode

Enable detailed logging:

```bash
# In .env
DEBUG=true
LOG_LEVEL=DEBUG

# Restart application
python -m src.main
```

### Health Check

```bash
# Check system health
curl http://localhost:8080/health

# Expected response:
{
  "status": "healthy",
  "services": {
    "database": "up",
    "redis": "up",
    "jira": "up",
    "databricks": "up"
  }
}
```

---

## Next Steps

After successful setup:

1. ✅ **Monitor First Workflow**:
   - Create a test bug ticket
   - Watch it progress through agents
   - Review generated documentation

2. ✅ **Configure Alerts**:
   - Set up Slack notifications
   - Configure email alerts
   - Review Prometheus alerts

3. ✅ **Optimize Performance**:
   - Tune LLM parameters
   - Adjust polling intervals
   - Configure caching

4. ✅ **Train Your Team**:
   - Share documentation with engineers
   - Demonstrate the workflow
   - Gather feedback

5. ✅ **Iterate and Improve**:
   - Monitor accuracy metrics
   - Refine agent prompts
   - Add custom error patterns

---

## Support Resources

- **Documentation**: See `docs/` directory
- **API Reference**: `docs/api.md`
- **Architecture**: `docs/architecture.md`
- **Troubleshooting**: This guide + `docs/troubleshooting.md`

## Getting Help

If you encounter issues not covered in this guide:

1. Check the logs: `logs/application.log`
2. Review error messages carefully
3. Search GitHub issues
4. Contact the development team

---

**Last Updated**: 2025-11-10
**Version**: 1.0.0
