# Local Development Environment Setup

## Overview

This guide sets up a simplified local development environment for the LLM-based pipeline debugging system. The PoC runs locally with Docker Compose, calling real Jira and GitLab APIs while using a local Spark environment for testing.

## Architecture: Local Development

```
┌─────────────────────────────────────────────────────────────┐
│                    Local Development Machine                 │
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │          Agent Orchestrator (Python)                │    │
│  │  - Runs as simple Python process                   │    │
│  │  - Polls Jira, calls external APIs                 │    │
│  │  - Coordinates 5 agents sequentially               │    │
│  └────────────────────────────────────────────────────┘    │
│                          │                                   │
│  ┌───────────────────────┼────────────────────────────┐    │
│  │         Docker Compose Services                     │    │
│  │                       │                             │    │
│  │  ┌─────────┐   ┌─────────┐   ┌──────────────┐    │    │
│  │  │PostgreSQL│   │  Redis  │   │ Apache Spark │    │    │
│  │  │  (State) │   │ (Cache) │   │  Standalone  │    │    │
│  │  └─────────┘   └─────────┘   └──────────────┘    │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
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

## Quick Start

### Prerequisites

- Docker Desktop installed
- Python 3.11+
- 8GB RAM minimum

### 1. Clone and Setup

```bash
git clone <repo-url>
cd databricks_pipeline_debugger

# Create Python virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your credentials
nano .env
```

**Required configurations**:
```bash
# External Services (Real APIs)
JIRA_URL=https://your-company.atlassian.net
JIRA_USERNAME=your-email@company.com
JIRA_API_TOKEN=your-jira-token

GITLAB_URL=https://gitlab.company.com
GITLAB_TOKEN=your-gitlab-token
GITLAB_PROJECT_ID=123

# LLM Provider
OPENAI_API_KEY=sk-your-openai-key

# Local services (default values work with Docker Compose)
DB_HOST=localhost
DB_PORT=5432
REDIS_HOST=localhost
REDIS_PORT=6379

# Optional: For testing pipeline debugging with local Spark
SPARK_MASTER=local[*]  # or spark://localhost:7077 for standalone
```

### 3. Start Local Services

```bash
# Start Docker services
docker-compose up -d

# Verify services are running
docker-compose ps

# Expected output:
# NAME                STATUS
# postgres            Up
# redis               Up
# spark-master        Up
# spark-worker        Up
```

### 4. Initialize Database

```bash
# Run database migrations
python scripts/init_db.py

# Verify
python scripts/health_check.py
```

### 5. Run the Agent System

```bash
# Start the orchestrator
python -m src.main

# Or with debug logging
python -m src.main --debug
```

## Docker Compose Configuration

The `docker-compose.yaml` provides all necessary services:

### Services Included

1. **PostgreSQL** - Workflow state storage
2. **Redis** - Caching and message queue
3. **Apache Spark (Standalone)** - Local Spark cluster for testing pipeline code
4. **Adminer** - Database web UI (optional)

### Service Details

```yaml
# docker-compose.yaml
version: '3.8'

services:
  # PostgreSQL Database
  postgres:
    image: postgres:15-alpine
    container_name: pipeline-debugger-postgres
    environment:
      POSTGRES_DB: pipeline_debugger
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
      timeout: 5s
      retries: 5

  # Redis Cache
  redis:
    image: redis:7-alpine
    container_name: pipeline-debugger-redis
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 5

  # Apache Spark Master (for local testing)
  spark-master:
    image: bitnami/spark:3.5
    container_name: pipeline-debugger-spark-master
    environment:
      - SPARK_MODE=master
      - SPARK_RPC_AUTHENTICATION_ENABLED=no
      - SPARK_RPC_ENCRYPTION_ENABLED=no
    ports:
      - "8080:8080"  # Spark Master Web UI
      - "7077:7077"  # Spark Master Port
    volumes:
      - ./test_data:/opt/spark/data
      - ./test_notebooks:/opt/spark/notebooks

  # Apache Spark Worker
  spark-worker:
    image: bitnami/spark:3.5
    container_name: pipeline-debugger-spark-worker
    environment:
      - SPARK_MODE=worker
      - SPARK_MASTER_URL=spark://spark-master:7077
      - SPARK_WORKER_MEMORY=2G
      - SPARK_WORKER_CORES=2
    depends_on:
      - spark-master
    ports:
      - "8081:8081"  # Spark Worker Web UI

  # Adminer - Database Web UI (optional)
  adminer:
    image: adminer:latest
    container_name: pipeline-debugger-adminer
    ports:
      - "8082:8080"
    depends_on:
      - postgres

volumes:
  postgres_data:
  redis_data:
```

## Local Spark Testing

### Option 1: Use Docker Spark (Recommended for PoC)

The Docker Compose setup includes Apache Spark 3.5 in standalone mode.

**Access Spark UI**: http://localhost:8080

**Test Spark Connection**:
```python
from pyspark.sql import SparkSession

spark = SparkSession.builder \
    .appName("PipelineDebuggerTest") \
    .master("spark://localhost:7077") \
    .getOrCreate()

# Test
df = spark.createDataFrame([(1, "test"), (2, "data")], ["id", "value"])
df.show()

spark.stop()
```

### Option 2: Local Spark (No Docker)

Install Spark locally:

```bash
# macOS
brew install apache-spark

# Ubuntu
wget https://archive.apache.org/dist/spark/spark-3.5.0/spark-3.5.0-bin-hadoop3.tgz
tar -xvf spark-3.5.0-bin-hadoop3.tgz
export SPARK_HOME=~/spark-3.5.0-bin-hadoop3
export PATH=$PATH:$SPARK_HOME/bin
```

Use local mode:
```python
spark = SparkSession.builder \
    .appName("PipelineDebuggerTest") \
    .master("local[*]") \
    .getOrCreate()
```

### Simulating Databricks Pipeline Failures

Create test notebooks in `test_notebooks/`:

```python
# test_notebooks/failing_pipeline.py
from pyspark.sql import SparkSession
from pyspark.sql.functions import col
from pyspark.sql.types import IntegerType

spark = SparkSession.builder.getOrCreate()

# Simulate data ingestion
df = spark.read.csv("/opt/spark/data/input.csv", header=True)

# This will fail if user_id is string
df = df.withColumn("user_id", col("user_id").cast(IntegerType()))

# Validation that will fail
assert df.filter(col("user_id").isNull()).count() == 0, "Invalid user_id values found"

df.write.parquet("/opt/spark/data/output.parquet")
```

**Run and capture logs**:
```bash
docker exec spark-master spark-submit \
  --master spark://spark-master:7077 \
  /opt/spark/notebooks/failing_pipeline.py \
  2>&1 | tee logs/spark_run.log
```

## Development Workflow

### 1. Create Test Jira Ticket

Manually create a test ticket in your Jira instance:

```
Title: [TEST] Pipeline data_ingestion_daily failing
Type: Bug
Assignee: <your configured engineer>
Description:
The data ingestion pipeline is failing during validation.

Error: user_id column type mismatch

Link to Confluence doc: https://confluence.../pipeline-docs
```

### 2. Run Agent System

```bash
# Start with debug mode
python -m src.main --debug

# Or run specific workflow manually
python -m src.main --ticket PROJ-123
```

### 3. Monitor Progress

```bash
# Watch logs
tail -f logs/application.log

# Check database
docker exec -it pipeline-debugger-postgres psql -U postgres -d pipeline_debugger
SELECT workflow_id, ticket_id, status, current_stage FROM workflows;

# Check Spark UI (if testing with Spark)
open http://localhost:8080
```

### 4. Review Output

- Check Confluence for generated documentation
- Check GitLab for created branch and code changes
- Review Jira ticket for updates

## Testing with Mock Data

For initial development without external APIs:

```bash
# Enable mock mode
USE_MOCK_INTEGRATIONS=true

# Run tests
pytest tests/integration/ -v
```

## Common Development Tasks

### Reset Database

```bash
docker-compose down -v
docker-compose up -d
python scripts/init_db.py
```

### View Logs

```bash
# Application logs
tail -f logs/application.log

# Docker service logs
docker-compose logs -f

# Specific service
docker-compose logs -f spark-master
```

### Debug Agent Execution

```bash
# Run single agent in isolation
python scripts/test_agent.py --agent context_analyzer --ticket PROJ-123

# Test LLM prompts
python scripts/test_llm_prompt.py --agent pipeline_debugger
```

### Database Queries

```bash
# Connect to database
docker exec -it pipeline-debugger-postgres psql -U postgres -d pipeline_debugger

# Useful queries
\dt  # List tables
SELECT * FROM workflows ORDER BY created_at DESC LIMIT 5;
SELECT * FROM agent_executions WHERE workflow_id = 'wf-123';
```

## Next Steps

1. **Test Integration**: Verify Jira and GitLab connections
2. **Implement Agents**: Start with Agent 1 (Context Analyzer)
3. **Test End-to-End**: Run full workflow with test ticket
4. **Iterate**: Refine prompts and logic based on results

## Transitioning to Production (Databricks)

Once the PoC is validated locally, see `docs/DATABRICKS_DEPLOYMENT.md` for guidance on:
- Running the agent system as Databricks jobs
- Using Databricks Secrets for API tokens
- Scheduling with Databricks Workflows
- Accessing real Databricks pipelines for debugging

---

**Note**: This local setup uses open-source Apache Spark to simulate Databricks pipelines. For production, the system will run directly in Databricks and access real pipeline logs.
