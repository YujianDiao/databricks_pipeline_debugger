# Architecture Comparison: Local vs Production

## Overview

This document compares the local development environment with the production Databricks deployment to help you understand the differences and migration path.

## Side-by-Side Comparison

| Aspect | Local Development | Production (Databricks) |
|--------|------------------|------------------------|
| **Orchestration** | Python script (simple loop) | Databricks Workflows |
| **Compute** | Local Python process | Databricks Jobs/Clusters |
| **Storage** | PostgreSQL + Redis | Delta Lake Tables |
| **Spark** | Docker (Bitnami Spark) | Databricks Runtime |
| **Scheduling** | Manual or cron | Databricks Scheduler |
| **Secrets** | .env file | Databricks Secrets |
| **Logs** | Local files | Databricks Job Logs |
| **Monitoring** | Prometheus (optional) | Databricks Metrics |
| **Cost** | Free (local resources) | ~$25-30/month |

## Architecture Diagrams

### Local Development Environment

```
┌─────────────────────────────────────────────────────────────┐
│                 Your Development Machine                     │
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │  Python Process: src/main.py                       │    │
│  │  ├─ Ticket Poller (checks Jira every 5 min)       │    │
│  │  └─ Orchestrator (runs 5 agents sequentially)     │    │
│  └────────────────────────────────────────────────────┘    │
│                          │                                   │
│  ┌───────────────────────┴────────────────────────────┐    │
│  │              Docker Compose                         │    │
│  │  ┌─────────────┐  ┌──────────┐  ┌─────────────┐  │    │
│  │  │ PostgreSQL  │  │  Redis   │  │ Apache Spark│  │    │
│  │  │ (State DB)  │  │ (Cache)  │  │ (Testing)   │  │    │
│  │  └─────────────┘  └──────────┘  └─────────────┘  │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
                          │
                          │ HTTPS API Calls
                          ▼
            ┌─────────────────────────────┐
            │  External Services (Cloud)  │
            ├─────────────────────────────┤
            │  Jira  │ GitLab │ LLM APIs  │
            └─────────────────────────────┘
```

**Characteristics**:
- Simple single-process application
- All services run locally
- Easy to debug and test
- No cloud costs
- Requires Docker installed
- Good for PoC and development

---

### Production Environment (Databricks)

```
┌─────────────────────────────────────────────────────────────┐
│              Databricks Workspace (Cloud)                    │
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │           Databricks Workflows                      │    │
│  │                                                      │    │
│  │  Job 1: Ticket Poller (Scheduled - Every 5 min)    │    │
│  │  ├─ Notebook: notebooks/ticket_poller.py           │    │
│  │  └─ Queries Jira, triggers orchestrator            │    │
│  │                       ↓                              │    │
│  │  Job 2: Orchestrator (Triggered per ticket)        │    │
│  │  ├─ Notebook: notebooks/orchestrator.py            │    │
│  │  ├─ Runs 5 agent notebooks                         │    │
│  │  └─ Saves results to Delta Lake                    │    │
│  └────────────────────────────────────────────────────┘    │
│                          │                                   │
│  ┌───────────────────────┴────────────────────────────┐    │
│  │           Delta Lake Tables                         │    │
│  │  ├─ pipeline_debugger.workflows                    │    │
│  │  ├─ pipeline_debugger.agent_executions             │    │
│  │  └─ pipeline_debugger.pipeline_failures            │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │           Databricks Secrets                        │   │
│  │  ├─ Jira tokens                                     │   │
│  │  ├─ GitLab tokens                                   │   │
│  │  └─ LLM API keys                                    │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                          │
                          │ HTTPS API Calls
                          ▼
            ┌─────────────────────────────┐
            │  External Services (Cloud)  │
            ├─────────────────────────────┤
            │  Jira  │ GitLab │ LLM APIs  │
            └─────────────────────────────┘
```

**Characteristics**:
- Managed orchestration
- Auto-scaling compute
- Persistent Delta Lake storage
- Secure secrets management
- Built-in monitoring
- Production-grade reliability
- Cloud costs apply

## Key Differences Explained

### 1. Orchestration

**Local**: Simple Python script with while loop
```python
# src/main.py
while True:
    tickets = poll_jira()
    for ticket in tickets:
        run_agent_pipeline(ticket)
    time.sleep(300)  # 5 minutes
```

**Databricks**: Scheduled workflows with job dependencies
```python
# Databricks Job 1: Poller (scheduled)
# Databricks Job 2: Orchestrator (triggered by Job 1)
```

### 2. State Storage

**Local**: PostgreSQL tables
```sql
CREATE TABLE workflows (
    workflow_id VARCHAR,
    ticket_id VARCHAR,
    status VARCHAR,
    ...
);
```

**Databricks**: Delta Lake tables
```python
spark.sql("""
CREATE TABLE pipeline_debugger.workflows (
    workflow_id STRING,
    ticket_id STRING,
    status STRING,
    ...
) USING DELTA
""")
```

### 3. Secrets Management

**Local**: .env file
```bash
# .env
JIRA_TOKEN=abc123
GITLAB_TOKEN=xyz789
```

**Databricks**: Secrets API
```python
jira_token = dbutils.secrets.get(
    scope="pipeline-debugger",
    key="jira-token"
)
```

### 4. Logging

**Local**: File logging
```python
import logging
logging.basicConfig(filename='logs/app.log')
```

**Databricks**: Job logs + stdout
```python
print(f"Processing ticket {ticket_id}")
# Automatically captured in job logs
```

## Migration Path: Local → Databricks

### Phase 1: Develop Locally
1. Build and test agents locally
2. Validate integrations (Jira, GitLab, LLM)
3. Test with sample tickets
4. Refine prompts and logic

### Phase 2: Adapt for Databricks
1. Convert modules to Databricks notebooks
2. Replace PostgreSQL with Delta Lake
3. Add dbutils.secrets calls
4. Test in Databricks Community Edition

### Phase 3: Deploy to Production
1. Upload notebooks to workspace
2. Create Databricks workflows
3. Configure secrets
4. Schedule jobs
5. Monitor execution

## Code Adaptation Examples

### Example 1: Database Access

**Local (PostgreSQL)**:
```python
import psycopg2

conn = psycopg2.connect(
    host=os.getenv("DB_HOST"),
    database=os.getenv("DB_NAME"),
    user=os.getenv("DB_USERNAME"),
    password=os.getenv("DB_PASSWORD")
)

cursor = conn.cursor()
cursor.execute("""
    INSERT INTO workflows (workflow_id, ticket_id, status)
    VALUES (%s, %s, %s)
""", (workflow_id, ticket_id, "IN_PROGRESS"))
conn.commit()
```

**Databricks (Delta Lake)**:
```python
spark.sql(f"""
    INSERT INTO pipeline_debugger.workflows
    VALUES (
        '{workflow_id}',
        '{ticket_id}',
        'IN_PROGRESS',
        current_timestamp(),
        current_timestamp(),
        NULL,
        '{{}}'
    )
""")
```

### Example 2: Configuration

**Local (Environment Variables)**:
```python
import os
from dotenv import load_dotenv

load_dotenv()

JIRA_URL = os.getenv("JIRA_URL")
JIRA_TOKEN = os.getenv("JIRA_API_TOKEN")
```

**Databricks (Secrets + Widgets)**:
```python
# Get secrets
JIRA_URL = dbutils.secrets.get(scope="pipeline-debugger", key="jira-url")
JIRA_TOKEN = dbutils.secrets.get(scope="pipeline-debugger", key="jira-token")

# Get notebook parameters
dbutils.widgets.text("ticket_id", "")
ticket_id = dbutils.widgets.get("ticket_id")
```

### Example 3: Agent Execution

**Local (Direct Import)**:
```python
from src.agents.context_analyzer import ContextAnalyzerAgent

agent = ContextAnalyzerAgent(config)
result = agent.execute({"ticket_id": "PROJ-123"})
```

**Databricks (Notebook Run)**:
```python
# Option 1: Import from shared location
sys.path.append("/Workspace/Users/your-email/pipeline_debugger")
from agents.context_analyzer import ContextAnalyzerAgent

agent = ContextAnalyzerAgent(dbutils)
result = agent.execute({"ticket_id": "PROJ-123"})

# Option 2: Run as separate notebook
result = dbutils.notebook.run(
    "/Users/your-email/pipeline_debugger/agents/context_analyzer",
    timeout_seconds=600,
    arguments={"ticket_id": "PROJ-123"}
)
```

## When to Use Each Environment

### Use Local Development When:
- ✅ Initial development and testing
- ✅ Debugging agent logic
- ✅ Testing LLM prompts
- ✅ Validating integrations
- ✅ No budget for cloud resources
- ✅ Learning and experimentation

### Use Databricks When:
- ✅ Production deployment
- ✅ Need access to real Databricks pipelines
- ✅ Require scheduled execution
- ✅ Need scalable compute
- ✅ Want managed infrastructure
- ✅ Security and compliance requirements

## Best Practices

### For Local Development
1. Use Docker Compose for all dependencies
2. Keep .env file secure (never commit)
3. Use mock data for testing
4. Test with small datasets
5. Version control everything

### For Databricks Deployment
1. Use Databricks Repos for version control
2. Store all credentials in Secrets
3. Use job clusters (auto-terminate)
4. Monitor costs regularly
5. Set up alerts for failures
6. Use Delta Lake for all data storage
7. Test in Community Edition first

## Cost Comparison

### Local Development
```
Infrastructure: $0 (uses local resources)
LLM API calls: ~$0.58 per ticket
Monthly (10 tickets/day): ~$174 (LLM only)
```

### Databricks Production
```
Databricks compute: ~$21/month (10 tickets/day)
LLM API calls: ~$174/month
Storage (Delta Lake): ~$1/month
Total: ~$196/month
```

**Savings with Local Dev**: ~$21/month for infrastructure

## FAQ

**Q: Can I test locally without Docker?**
A: Yes, but you'll need to install PostgreSQL, Redis, and Spark locally. Docker is recommended for easier setup.

**Q: Can I use Databricks for local development?**
A: Databricks Community Edition works, but has limitations (auto-termination, no Secrets API). Better to develop locally first.

**Q: How do I migrate from local to Databricks?**
A: See `docs/DATABRICKS_DEPLOYMENT.md` for step-by-step migration guide.

**Q: Do I need both environments?**
A: No. Use local for PoC and development. Use Databricks for production when you need access to real pipelines.

**Q: Can agents access Databricks pipelines from local environment?**
A: Yes! Your local agents can call Databricks API to access pipeline logs. You just can't run the orchestrator itself in Databricks.

---

**Recommendation**: Start with local development, validate the concept, then deploy to Databricks Community Edition for testing, and finally move to Databricks Standard for production.
