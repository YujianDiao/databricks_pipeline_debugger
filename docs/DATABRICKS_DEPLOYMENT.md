# Databricks Deployment Guide

## Overview

This guide explains how to deploy the LLM-based pipeline debugging system to run **inside Databricks** for production use, while maintaining integration with external services (Jira, GitLab, Confluence).

## Architecture: Production (Databricks)

```
┌─────────────────────────────────────────────────────────────────┐
│                    Databricks Workspace                          │
│                                                                   │
│  ┌────────────────────────────────────────────────────────┐    │
│  │         Databricks Workflow (Scheduled)                 │    │
│  │                                                          │    │
│  │  ┌──────────────────────────────────────────────┐     │    │
│  │  │  Job 1: Ticket Poller (Every 5 minutes)      │     │    │
│  │  │  - Notebook: notebooks/ticket_poller.py      │     │    │
│  │  │  - Queries Jira API for new bug tickets      │     │    │
│  │  │  - Triggers orchestrator for each ticket     │     │    │
│  │  └──────────────────────────────────────────────┘     │    │
│  │                       │                                 │    │
│  │                       ▼                                 │    │
│  │  ┌──────────────────────────────────────────────┐     │    │
│  │  │  Job 2: Agent Orchestrator (Triggered)       │     │    │
│  │  │  - Notebook: notebooks/orchestrator.py       │     │    │
│  │  │  - Runs 5 agents sequentially                │     │    │
│  │  │  - Uses Databricks dbutils for secrets       │     │    │
│  │  └──────────────────────────────────────────────┘     │    │
│  │                                                          │    │
│  │  ┌──────────────────────────────────────────────┐     │    │
│  │  │  Delta Tables (Workflow State Storage)       │     │    │
│  │  │  - workflows                                  │     │    │
│  │  │  - agent_executions                          │     │    │
│  │  │  - pipeline_failures                         │     │    │
│  │  └──────────────────────────────────────────────┘     │    │
│  └────────────────────────────────────────────────────────┘    │
│                                                                   │
│  Databricks Features Used:                                       │
│  - Workflows (scheduling)                                        │
│  - Secrets (API tokens)                                          │
│  - Delta Lake (state storage)                                    │
│  - Jobs API (access pipeline logs)                               │
└─────────────────────────────────────────────────────────────────┘
                          │
                          │ HTTPS API Calls
                          │
        ┌─────────────────┼─────────────────┬──────────┐
        ▼                 ▼                 ▼          ▼
   ┌────────┐       ┌──────────┐     ┌────────┐  ┌──────┐
   │  Jira  │       │Confluence│     │ GitLab │  │  LLM │
   │  API   │       │   API    │     │  API   │  │  API │
   └────────┘       └──────────┘     └────────┘  └──────┘
```

## Deployment Options

### Option 1: Databricks Community Edition (Free Tier - PoC)

**Pros**:
- Free for testing
- Full Databricks functionality
- Good for validating the concept

**Cons**:
- Limited compute (15GB cluster)
- No Secrets API (use environment variables)
- Auto-termination after 2 hours of inactivity
- Single user only

**Use Case**: Initial PoC and validation

### Option 2: Databricks Standard Tier (Production)

**Pros**:
- Full feature access
- Secrets management
- Workflows API
- Multiple users
- Better performance

**Cons**:
- Costs money (pay-as-you-go)

**Use Case**: Production deployment

## Step-by-Step Deployment

### Phase 1: Setup Databricks Workspace

#### 1.1 Create Databricks Account

**Community Edition (Free)**:
1. Go to https://community.cloud.databricks.com/
2. Sign up with email
3. Verify email and login

**Standard/Premium**:
1. Go to https://databricks.com/
2. Start free trial or contact sales
3. Choose cloud provider (AWS/Azure/GCP)

#### 1.2 Create Cluster

1. In Databricks workspace: **Compute** → **Create Cluster**
2. Configure:
   ```
   Cluster Name: pipeline-debugger-cluster
   Cluster Mode: Single Node (for PoC) or Standard (for prod)
   Databricks Runtime: 13.3 LTS or later
   Node Type: (Community: default) (Prod: i3.xlarge or similar)
   Autoscaling: Disabled (for PoC)
   ```
3. Click **Create Cluster**

#### 1.3 Install Libraries

In cluster configuration → **Libraries** → **Install New**:

```
PyPI packages:
- openai>=1.12.0
- anthropic>=0.18.1
- langchain>=0.1.9
- jira>=3.6.0
- atlassian-python-api>=3.41.4
- python-gitlab>=4.4.0
- pydantic>=2.6.1
```

### Phase 2: Configure Secrets

#### Community Edition (No Secrets API)

Use environment variables in cluster configuration:

**Compute** → Select cluster → **Configuration** → **Environment variables**:

```bash
JIRA_URL=https://your-company.atlassian.net
JIRA_USERNAME=service-account@company.com
JIRA_API_TOKEN=your-jira-token

CONFLUENCE_URL=https://your-company.atlassian.net/wiki
CONFLUENCE_USERNAME=service-account@company.com
CONFLUENCE_API_TOKEN=your-confluence-token

GITLAB_URL=https://gitlab.company.com
GITLAB_TOKEN=your-gitlab-token
GITLAB_PROJECT_ID=123

OPENAI_API_KEY=sk-your-openai-key
```

**⚠️ Note**: Environment variables are visible to all cluster users. For production, use Secrets API.

#### Standard/Premium (Secrets API)

**Setup Databricks CLI**:
```bash
pip install databricks-cli

# Configure
databricks configure --token
# Enter workspace URL and personal access token
```

**Create Secret Scope**:
```bash
databricks secrets create-scope --scope pipeline-debugger
```

**Add Secrets**:
```bash
# Jira
databricks secrets put --scope pipeline-debugger --key jira-url --string-value "https://your-company.atlassian.net"
databricks secrets put --scope pipeline-debugger --key jira-username --string-value "service@company.com"
databricks secrets put --scope pipeline-debugger --key jira-token

# Confluence
databricks secrets put --scope pipeline-debugger --key confluence-url --string-value "https://confluence.company.com"
databricks secrets put --scope pipeline-debugger --key confluence-token

# GitLab
databricks secrets put --scope pipeline-debugger --key gitlab-url --string-value "https://gitlab.company.com"
databricks secrets put --scope pipeline-debugger --key gitlab-token
databricks secrets put --scope pipeline-debugger --key gitlab-project-id --string-value "123"

# LLM
databricks secrets put --scope pipeline-debugger --key openai-api-key
```

**Access Secrets in Code**:
```python
# In notebooks
jira_token = dbutils.secrets.get(scope="pipeline-debugger", key="jira-token")
```

### Phase 3: Upload Code to Databricks

#### 3.1 Create Directory Structure

In Databricks workspace: **Workspace** → **Create** → **Folder**

Create structure:
```
/Users/your-email@company.com/
└── pipeline_debugger/
    ├── notebooks/
    │   ├── ticket_poller.py
    │   ├── orchestrator.py
    │   └── agents/
    │       ├── context_analyzer.py
    │       ├── pipeline_debugger.py
    │       ├── solution_generator.py
    │       ├── code_reviewer.py
    │       └── documentation_generator.py
    ├── lib/
    │   ├── integrations/
    │   └── utils/
    └── config/
```

#### 3.2 Upload Files

**Option A: Databricks UI**
1. Navigate to folder
2. Click **↑ Upload** → Upload Python files

**Option B: Databricks CLI**
```bash
# Upload entire directory
databricks workspace import_dir ./src/notebooks /Users/your-email/pipeline_debugger/notebooks

# Upload single file
databricks workspace import ./src/main.py /Users/your-email/pipeline_debugger/notebooks/main.py
```

**Option C: Databricks Repos (Recommended for Production)**
1. **Workspace** → **Repos** → **Add Repo**
2. Enter GitLab repository URL
3. Authenticate with GitLab token
4. Clone repository
5. Auto-syncs with GitLab on push

### Phase 4: Create Delta Tables for State Storage

Create notebook: `notebooks/setup/create_tables.py`

```python
# Databricks notebook source

# Create database
spark.sql("CREATE DATABASE IF NOT EXISTS pipeline_debugger")

# Workflows table
spark.sql("""
CREATE TABLE IF NOT EXISTS pipeline_debugger.workflows (
    workflow_id STRING,
    ticket_id STRING,
    status STRING,
    current_stage STRING,
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    error_message STRING,
    context_data STRING  -- JSON serialized
) USING DELTA
""")

# Agent executions table
spark.sql("""
CREATE TABLE IF NOT EXISTS pipeline_debugger.agent_executions (
    execution_id STRING,
    workflow_id STRING,
    agent_name STRING,
    status STRING,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    input_data STRING,  -- JSON
    output_data STRING,  -- JSON
    error_message STRING
) USING DELTA
""")

# Pipeline failures table
spark.sql("""
CREATE TABLE IF NOT EXISTS pipeline_debugger.pipeline_failures (
    failure_id STRING,
    workflow_id STRING,
    job_id STRING,
    run_id STRING,
    error_type STRING,
    error_message STRING,
    root_cause STRING,  -- JSON
    detected_at TIMESTAMP
) USING DELTA
""")

print("✅ Tables created successfully")
```

Run this notebook once to initialize.

### Phase 5: Create Databricks Jobs

#### Job 1: Ticket Poller

**Create notebook**: `notebooks/ticket_poller.py`

```python
# Databricks notebook source
"""
Ticket Poller Job
Runs every 5 minutes to check for new bug tickets in Jira
"""

import os
import json
from datetime import datetime
from jira import JIRA

# COMMAND ----------
# Configuration

# Get secrets
jira_url = dbutils.secrets.get(scope="pipeline-debugger", key="jira-url")
jira_username = dbutils.secrets.get(scope="pipeline-debugger", key="jira-username")
jira_token = dbutils.secrets.get(scope="pipeline-debugger", key="jira-token")

# Monitored engineers
MONITORED_ENGINEERS = [
    "engineer1@company.com",
    "engineer2@company.com"
]

# COMMAND ----------
# Connect to Jira

jira_client = JIRA(
    server=jira_url,
    basic_auth=(jira_username, jira_token)
)

# COMMAND ----------
# Query for new tickets

new_tickets = []

for engineer_email in MONITORED_ENGINEERS:
    jql = f"""
        type = Bug AND
        assignee = "{engineer_email}" AND
        status in (Open, "In Progress") AND
        created >= -24h AND
        labels not in ("auto-analyzed")
    """

    issues = jira_client.search_issues(jql, maxResults=10)

    for issue in issues:
        new_tickets.append({
            "ticket_id": issue.key,
            "engineer_email": engineer_email,
            "created_at": issue.fields.created
        })
        print(f"📋 Found ticket: {issue.key}")

# COMMAND ----------
# Trigger orchestrator for each new ticket

if new_tickets:
    # Store in Delta table for processing
    df = spark.createDataFrame(new_tickets)
    df.write.format("delta").mode("append").saveAsTable("pipeline_debugger.pending_tickets")

    print(f"✅ Queued {len(new_tickets)} tickets for processing")

    # Trigger orchestrator job (using Jobs API)
    from databricks.sdk import WorkspaceClient

    w = WorkspaceClient()

    for ticket in new_tickets:
        # Trigger orchestrator job with ticket_id as parameter
        run = w.jobs.run_now(
            job_id=<ORCHESTRATOR_JOB_ID>,  # Will be filled after creating orchestrator job
            notebook_params={"ticket_id": ticket["ticket_id"]}
        )
        print(f"🚀 Triggered workflow for {ticket['ticket_id']}: Run ID {run.run_id}")
else:
    print("ℹ️  No new tickets found")
```

**Create Job**:
1. **Workflows** → **Create Job**
2. Configure:
   ```
   Job Name: ticket-poller
   Task: Notebook
   Notebook Path: /Users/your-email/pipeline_debugger/notebooks/ticket_poller.py
   Cluster: pipeline-debugger-cluster
   Schedule: Every 5 minutes
   ```

#### Job 2: Orchestrator

**Create notebook**: `notebooks/orchestrator.py`

```python
# Databricks notebook source
"""
Agent Orchestrator
Runs the 5-agent pipeline for a single ticket
"""

import json
from datetime import datetime
import uuid

# COMMAND ----------
# Get parameters

dbutils.widgets.text("ticket_id", "")
ticket_id = dbutils.widgets.get("ticket_id")

if not ticket_id:
    raise ValueError("ticket_id parameter is required")

print(f"🎯 Processing ticket: {ticket_id}")

# COMMAND ----------
# Initialize workflow

workflow_id = f"wf-{uuid.uuid4()}"

spark.sql(f"""
INSERT INTO pipeline_debugger.workflows
VALUES (
    '{workflow_id}',
    '{ticket_id}',
    'IN_PROGRESS',
    'CONTEXT_ANALYSIS',
    current_timestamp(),
    current_timestamp(),
    NULL,
    '{{}}'
)
""")

# COMMAND ----------
# Import agent modules

import sys
sys.path.append("/Workspace/Users/your-email/pipeline_debugger/notebooks/agents")

from context_analyzer import ContextAnalyzerAgent
from pipeline_debugger import PipelineDebuggerAgent
from solution_generator import SolutionGeneratorAgent
from code_reviewer import CodeReviewAgent
from documentation_generator import DocumentationGeneratorAgent

# COMMAND ----------
# Initialize agents

context = {}

agents = {
    "context_analyzer": ContextAnalyzerAgent(dbutils),
    "pipeline_debugger": PipelineDebuggerAgent(dbutils),
    "solution_generator": SolutionGeneratorAgent(dbutils),
    "code_reviewer": CodeReviewAgent(dbutils),
    "documentation_generator": DocumentationGeneratorAgent(dbutils)
}

# COMMAND ----------
# Execute agent pipeline

try:
    # Agent 1: Context Analysis
    print("📖 Running Context Analyzer...")
    context_result = agents["context_analyzer"].execute({"ticket_id": ticket_id})
    context["context_analysis"] = context_result

    # Agent 2: Pipeline Debugging
    print("🔍 Running Pipeline Debugger...")
    debug_result = agents["pipeline_debugger"].execute(context_result)
    context["root_cause_analysis"] = debug_result

    # Agent 3: Solution Generation
    print("💡 Running Solution Generator...")
    solution_result = agents["solution_generator"].execute(debug_result)
    context["solution"] = solution_result

    # Agent 4: Code Review
    print("✅ Running Code Reviewer...")
    review_result = agents["code_reviewer"].execute(solution_result)
    context["code_review"] = review_result

    # Agent 5: Documentation
    print("📝 Running Documentation Generator...")
    doc_result = agents["documentation_generator"].execute({
        **context,
        "ticket_id": ticket_id
    })

    # Update workflow status
    spark.sql(f"""
    UPDATE pipeline_debugger.workflows
    SET status = 'COMPLETED',
        updated_at = current_timestamp(),
        context_data = '{json.dumps(context)}'
    WHERE workflow_id = '{workflow_id}'
    """)

    print(f"✅ Workflow completed successfully!")
    print(f"📄 Documentation: {doc_result.get('confluence_url')}")

except Exception as e:
    # Update workflow with error
    spark.sql(f"""
    UPDATE pipeline_debugger.workflows
    SET status = 'FAILED',
        updated_at = current_timestamp(),
        error_message = '{str(e)}'
    WHERE workflow_id = '{workflow_id}'
    """)

    print(f"❌ Workflow failed: {str(e)}")
    raise
```

**Create Job**:
1. **Workflows** → **Create Job**
2. Configure:
   ```
   Job Name: agent-orchestrator
   Task: Notebook
   Notebook Path: /Users/your-email/pipeline_debugger/notebooks/orchestrator.py
   Cluster: pipeline-debugger-cluster
   Parameters: ticket_id (leave empty - will be passed by poller)
   Schedule: None (triggered by poller)
   ```

### Phase 6: Integration with External Services

All integrations work the same way from Databricks:

**Jira/Confluence/GitLab**: Standard REST API calls using `requests` library
**LLM APIs**: OpenAI/Anthropic APIs work normally from Databricks

**Example - Calling Jira from Databricks**:
```python
import requests

jira_url = dbutils.secrets.get(scope="pipeline-debugger", key="jira-url")
jira_token = dbutils.secrets.get(scope="pipeline-debugger", key="jira-token")

response = requests.get(
    f"{jira_url}/rest/api/3/issue/PROJ-123",
    headers={"Authorization": f"Bearer {jira_token}"}
)

ticket_data = response.json()
```

**Example - Accessing Databricks Pipelines**:
```python
from databricks.sdk import WorkspaceClient

w = WorkspaceClient()

# List jobs
jobs = w.jobs.list()

# Get job runs
runs = w.jobs.list_runs(job_id=12345, limit=10)

# Get run output (logs)
run_output = w.jobs.get_run_output(run_id=67890)

# Access logs
print(run_output.logs)
```

### Phase 7: Monitoring

**View Job Runs**:
- **Workflows** → Select job → **Runs** tab

**View Logs**:
- Click on specific run → **Logs** tab

**Query Workflow State**:
```sql
-- In Databricks SQL or notebook
SELECT
    workflow_id,
    ticket_id,
    status,
    current_stage,
    created_at,
    updated_at
FROM pipeline_debugger.workflows
ORDER BY created_at DESC
LIMIT 10
```

**Create Dashboard** (Databricks SQL):
1. **SQL** → **Create** → **Dashboard**
2. Add visualizations:
   - Workflows by status (pie chart)
   - Workflows over time (line chart)
   - Average execution time (metric)
   - Error rate (metric)

## Cost Optimization

### Community Edition
- **Free**: Perfect for PoC
- Limitations: Auto-terminates after 2 hours idle

### Standard Tier
Approximate costs (AWS us-west-2):
- **Cluster**: i3.xlarge (~$0.50/hour DBU + $0.312/hour EC2 = ~$0.81/hour)
- **Workflow runs**: 5 minutes per ticket × 10 tickets/day = ~50 minutes/day = ~$0.70/day
- **Monthly**: ~$21/month for compute (assuming 10 tickets/day)
- **Storage**: Delta Lake storage negligible (< $1/month)

**Total estimated cost**: ~$25-30/month

### Optimization Tips
1. Use job clusters (auto-terminate after job)
2. Use smaller instance types for light workloads
3. Schedule poller only during business hours
4. Use Spot instances for non-critical workloads

## Troubleshooting

### Cannot Access External APIs
**Issue**: Databricks cluster cannot reach Jira/GitLab

**Solution**:
- Check network configuration
- Ensure workspace allows outbound HTTPS
- Verify firewall rules
- Use VPC peering if needed

### Secrets Not Working
**Issue**: `dbutils.secrets.get()` returns error

**Solution**:
- Community Edition: Use environment variables instead
- Standard: Verify secret scope exists and has correct permissions

### Library Installation Fails
**Issue**: PyPI packages won't install

**Solution**:
- Use Maven/PyPI interface in cluster UI
- Specify version constraints
- Check for conflicting dependencies

## Next Steps

1. ✅ Deploy to Databricks Community Edition for PoC
2. ✅ Test end-to-end workflow with test ticket
3. ✅ Validate integrations (Jira, GitLab, LLM)
4. ✅ Gather feedback from engineers
5. ✅ Migrate to Standard tier for production

---

**For questions, see**: `docs/FAQ.md` or contact DevOps team
