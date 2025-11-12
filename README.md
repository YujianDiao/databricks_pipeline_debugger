# Databricks Pipeline Debugger - LLM-Based Multi-Agent System

An autonomous multi-agent system powered by Large Language Models (LLMs) that automatically detects, analyzes, debugs, and proposes solutions for Databricks pipeline failures.

## Overview

This system monitors Jira tickets for pipeline bugs, leverages multiple specialized AI agents to analyze issues, generate fixes, perform code reviews, and create comprehensive documentation—all without manual intervention.

### Key Features

- **Autonomous Debugging**: Automatically detect and analyze pipeline failures
- **Multi-Agent Architecture**: Five specialized agents working in concert
- **End-to-End Automation**: From bug detection to solution documentation
- **Integration Hub**: Connects Jira, Confluence, Databricks, and GitLab
- **Engineer Augmentation**: Provides comprehensive analysis for engineer decision-making
- **Knowledge Synthesis**: Combines ticket data, documentation, logs, and code analysis

## System Architecture

```
┌─────────────┐
│ Jira Tickets│ ──┐
└─────────────┘   │
                  ▼
         ┌────────────────┐
         │  Orchestrator  │
         │   (Polling &   │
         │  Coordination) │
         └────────────────┘
                  │
        ┌─────────┼─────────┬─────────┬─────────┐
        ▼         ▼         ▼         ▼         ▼
    ┌───────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐
    │Agent 1│ │Agent2│ │Agent3│ │Agent4│ │Agent5│
    │Context│ │Debug │ │Solve │ │Review│ │  Doc │
    └───┬───┘ └──┬───┘ └──┬───┘ └──┬───┘ └──┬───┘
        │        │        │        │        │
        │        │        │        │        ▼
        │        │        │        │   ┌──────────┐
        │        │        │        │   │Confluence│
        │        │        │        │   └──────────┘
        │        │        │        │
        │        │        ▼        │
        │        │    ┌──────┐    │
        │        │    │GitLab│    │
        │        │    └──────┘    │
        │        │                │
        │        ▼                │
        │   ┌──────────┐         │
        │   │Databricks│         │
        │   └──────────┘         │
        │                        │
        ▼                        │
   ┌──────────┐                 │
   │Confluence│                 │
   └──────────┘                 │
                                ▼
                          ┌──────────┐
                          │ Engineer │
                          │  Review  │
                          └──────────┘
```

## Agent Responsibilities

### Agent 1: Context Analyzer
- **Input**: Jira ticket ID
- **Process**: Reads ticket content and linked Confluence documentation
- **Output**: Structured problem summary and debugging guidance
- **LLM Model**: GPT-4 Turbo / Claude 3 Sonnet

### Agent 2: Pipeline Debugger
- **Input**: Context from Agent 1
- **Process**: Locates failing pipeline, retrieves logs, analyzes errors
- **Output**: Root cause analysis with detailed technical context
- **LLM Model**: GPT-4 Turbo / Claude 3 Opus

### Agent 3: Solution Generator
- **Input**: Root cause analysis from Agent 2
- **Process**: Generates code fixes, creates GitLab branch, commits changes
- **Output**: Proposed solution with code changes and tests
- **LLM Model**: GPT-4 Turbo / Claude 3 Sonnet

### Agent 4: Code Review Agent
- **Input**: Solution from Agent 3
- **Process**: Performs automated code review (quality, security, performance)
- **Output**: Review findings and approval recommendation
- **LLM Model**: GPT-4 Turbo / Claude 3 Sonnet

### Agent 5: Documentation Generator
- **Input**: All previous agent outputs
- **Process**: Synthesizes comprehensive debugging report
- **Output**: Confluence documentation and Jira update
- **LLM Model**: GPT-4 Turbo / Claude 3 Sonnet

## Workflow

```
1. TICKET DETECTION
   ↓
2. CONTEXT ANALYSIS (Agent 1)
   - Read Jira ticket
   - Parse Confluence docs
   - Extract key information
   ↓
3. PIPELINE DEBUGGING (Agent 2)
   - Identify failing pipeline
   - Retrieve and analyze logs
   - Determine root cause
   ↓
4. SOLUTION GENERATION (Agent 3)
   - Design fix approach
   - Generate code changes
   - Create GitLab branch
   - Commit solution
   ↓
5. CODE REVIEW (Agent 4)
   - Static analysis
   - Security scan
   - Quality assessment
   - Approve/request changes
   ↓
6. DOCUMENTATION (Agent 5)
   - Generate comprehensive report
   - Publish to Confluence
   - Update Jira ticket
   - Notify engineer
   ↓
7. ENGINEER REVIEW
   - Review analysis
   - Validate solution
   - Approve deployment
```

## Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Language** | Python 3.11+ | Core implementation |
| **LLM Framework** | LangChain | Agent orchestration |
| **LLM Providers** | OpenAI GPT-4, Anthropic Claude | AI reasoning |
| **Database** | PostgreSQL (local) / Delta Lake (Databricks) | Workflow state management |
| **Cache** | Redis | Caching and rate limiting |
| **Local Dev** | Docker Compose | Local development environment |
| **Production** | Databricks Workflows | Production orchestration |
| **Testing** | Apache Spark (local) | Simulate Databricks pipelines |
| **Monitoring** | Prometheus + Grafana (optional) | Metrics and alerts |
| **Logging** | Structlog | Structured logging |

## Project Structure

```
databricks_pipeline_debugger/
├── README.md                          # This file
├── TECHNICAL_SPEC.md                  # Detailed technical specification
├── requirements.txt                   # Python dependencies
├── setup.py                           # Package configuration
├── .env.example                       # Environment variables template
├── .gitignore                         # Git ignore rules
│
├── config/                            # Configuration files
│   ├── system_config.yaml            # Main system configuration
│   ├── agents_config.yaml            # Agent-specific settings
│   └── integrations_config.yaml      # External service configs
│
├── src/                               # Source code
│   ├── __init__.py
│   ├── main.py                       # Application entry point
│   │
│   ├── agents/                        # LLM agents
│   │   ├── __init__.py
│   │   ├── base_agent.py             # Abstract base agent
│   │   ├── context_analyzer.py       # Agent 1
│   │   ├── pipeline_debugger.py      # Agent 2
│   │   ├── solution_generator.py     # Agent 3
│   │   ├── code_reviewer.py          # Agent 4
│   │   └── documentation_generator.py # Agent 5
│   │
│   ├── orchestration/                 # Workflow management
│   │   ├── __init__.py
│   │   ├── orchestrator.py           # Main orchestrator
│   │   ├── scheduler.py              # Ticket polling scheduler
│   │   └── state_manager.py          # Workflow state management
│   │
│   ├── integrations/                  # External service clients
│   │   ├── __init__.py
│   │   ├── jira_client.py            # Jira API integration
│   │   ├── confluence_client.py      # Confluence API integration
│   │   ├── databricks_client.py      # Databricks API integration
│   │   ├── gitlab_client.py          # GitLab API integration
│   │   └── llm_client.py             # LLM provider integration
│   │
│   ├── models/                        # Data models
│   │   ├── __init__.py
│   │   ├── workflow.py               # Workflow state models
│   │   ├── agent_context.py          # Agent context models
│   │   └── config.py                 # Configuration models
│   │
│   └── utils/                         # Utilities
│       ├── __init__.py
│       ├── logging_config.py         # Logging setup
│       ├── secrets_manager.py        # Secret management
│       ├── retry.py                  # Retry logic
│       └── validators.py             # Input validation
│
├── tests/                             # Test files
│   ├── __init__.py
│   ├── unit/                         # Unit tests
│   │   ├── test_agents/
│   │   └── test_integrations/
│   ├── integration/                  # Integration tests
│   └── e2e/                          # End-to-end tests
│
├── docs/                              # Documentation
│   ├── setup.md                      # Setup guide
│   ├── configuration.md              # Configuration reference
│   ├── architecture.md               # Architecture details
│   ├── api.md                        # API documentation
│   └── troubleshooting.md            # Common issues
│
├── docker/                            # Docker files
│   ├── Dockerfile                    # Main application image
│   └── docker-compose.yaml           # Local development setup
│
└── k8s/                               # Kubernetes manifests
    ├── deployment.yaml               # Deployment configuration
    ├── service.yaml                  # Service definition
    ├── configmap.yaml                # ConfigMap
    └── secrets.yaml.example          # Secrets template
```

## Quick Start

### Prerequisites

- Python 3.11+
- Docker Desktop (for local development)
- Access to:
  - Jira instance with API token
  - Confluence with API token
  - Databricks workspace (Community Edition works for PoC)
  - GitLab instance with token
  - OpenAI API key or Anthropic API key

### Local Development Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd databricks_pipeline_debugger
   ```

2. **Start local services (PostgreSQL, Redis, Spark)**
   ```bash
   docker-compose up -d
   ```

3. **Install Python dependencies**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your API credentials
   nano .env
   ```

5. **Initialize database**
   ```bash
   python scripts/init_db.py
   ```

6. **Run the agent system**
   ```bash
   python -m src.main
   ```

7. **Access UIs**
   - Spark Master: http://localhost:8080
   - Database Admin: http://localhost:8082
   - Prometheus: http://localhost:9090
   - Grafana: http://localhost:3000

### Databricks Deployment (Production)

For production deployment to Databricks:

```bash
# See detailed guide
cat docs/DATABRICKS_DEPLOYMENT.md

# Quick steps:
# 1. Upload code to Databricks workspace
# 2. Configure secrets for API tokens
# 3. Create Delta tables for state storage
# 4. Create Databricks workflows (scheduled jobs)
# 5. Monitor execution through Databricks UI
```

**Deployment Options**:
- **PoC**: Databricks Community Edition (Free)
- **Production**: Databricks Standard/Premium (~$25-30/month)

## Configuration

### Monitored Engineers

Edit `config/system_config.yaml`:

```yaml
monitored_engineers:
  - email: "engineer1@company.com"
    jira_username: "engineer1"
  - email: "engineer2@company.com"
    jira_username: "engineer2"
```

### Agent Settings

Customize agent behavior in `config/agents_config.yaml`:

```yaml
agents:
  context_analyzer:
    llm_model: "gpt-4-turbo"
    temperature: 0.2
    max_confluence_docs: 5

  pipeline_debugger:
    llm_model: "gpt-4-turbo"
    max_log_lines: 10000
```

### Integration Settings

Configure external services in `config/integrations_config.yaml`:

```yaml
databricks:
  workspace_url: "https://workspace.cloud.databricks.com"
  # Token from environment variable

jira:
  url: "https://jira.company.com"
  bug_jql_query: "type = Bug AND status in (Open, 'In Progress')"
```

## Monitoring

### Prometheus Metrics

Access metrics at `http://localhost:9090/metrics`:

- `workflows_total` - Total workflows executed
- `workflows_success` - Successful workflows
- `workflows_failed` - Failed workflows
- `agent_execution_duration_seconds` - Agent execution time
- `llm_tokens_total` - LLM token usage

### Grafana Dashboard

Import the provided Grafana dashboard from `monitoring/grafana_dashboard.json`.

### Logs

Structured JSON logs are written to stdout:

```json
{
  "timestamp": "2025-11-10T09:30:15Z",
  "level": "INFO",
  "workflow_id": "wf-123",
  "agent": "ContextAnalyzerAgent",
  "message": "Successfully analyzed ticket PROJ-1234"
}
```

## Usage Examples

### Example 1: Automated Bug Resolution

```
1. Engineer creates Jira ticket: "Pipeline data_ingestion_daily failing"
2. System detects ticket within 5 minutes
3. Agent 1 analyzes ticket and Confluence docs
4. Agent 2 identifies root cause: schema mismatch
5. Agent 3 generates fix and creates GitLab branch
6. Agent 4 reviews code (approval)
7. Agent 5 creates Confluence documentation
8. Engineer receives notification with complete analysis
9. Engineer approves and merges fix
```

### Example 2: Complex Multi-Component Failure

```
1. Ticket: "ETL pipeline failing with OOM errors"
2. Context Analyzer finds related Confluence doc on memory tuning
3. Pipeline Debugger analyzes cluster metrics and logs
4. Root cause: Inefficient join operation causing memory spike
5. Solution Generator creates optimized join with broadcast hint
6. Code Reviewer validates performance improvement
7. Documentation includes before/after metrics comparison
8. Engineer validates in staging before production deployment
```

## Performance

### Expected Metrics

- **Ticket Detection Latency**: < 5 minutes
- **End-to-End Workflow**: 10-20 minutes per ticket
- **Concurrent Workflows**: 5-10 parallel executions
- **Accuracy**: 85%+ correct root cause identification

### Cost Estimation

- **LLM Cost**: ~$0.58 per ticket
- **Infrastructure**: ~$320/month (AWS)
- **Break-even**: 2-3 bugs resolved per month (vs engineer time)

## Security

- **Secrets**: Never commit credentials; use environment variables
- **API Tokens**: Rotate regularly and use least-privilege access
- **Code Review**: All generated code is reviewed before commit
- **Audit Log**: All actions logged with workflow IDs

## Troubleshooting

### Common Issues

**Q: Workflows are stuck in IN_PROGRESS state**
- Check agent logs for errors
- Verify LLM API connectivity
- Ensure sufficient API rate limits

**Q: No tickets being detected**
- Verify Jira JQL query in configuration
- Check Jira API credentials
- Review polling interval setting

**Q: LLM rate limit errors**
- Reduce concurrent workflows
- Implement request throttling
- Consider upgrading LLM API tier

See `docs/troubleshooting.md` for detailed troubleshooting guide.

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Development

### Running Tests

```bash
# Unit tests
pytest tests/unit/

# Integration tests
pytest tests/integration/

# E2E tests
pytest tests/e2e/

# Coverage report
pytest --cov=src tests/
```

### Code Quality

```bash
# Linting
flake8 src/ tests/

# Type checking
mypy src/

# Formatting
black src/ tests/
```

## Roadmap

### Phase 1 (Current)
- ✅ Core agent framework
- ✅ Five specialized agents
- ✅ Integration with Jira, Confluence, Databricks, GitLab
- ✅ Basic orchestration and workflow management

### Phase 2 (Planned)
- [ ] Auto-deployment to staging
- [ ] Learning from historical fixes
- [ ] Proactive monitoring before bugs are filed
- [ ] Multi-cloud support (AWS EMR, Azure Synapse)

### Phase 3 (Future)
- [ ] Self-healing with auto-rollback
- [ ] ML-based root cause prediction
- [ ] Integration test generation
- [ ] Cost optimization recommendations

## License

[Add your license here]

## Support

For issues and questions:
- **Issues**: [GitHub Issues](link-to-issues)
- **Documentation**: See `docs/` directory
- **Email**: devops@company.com

## Acknowledgments

- Built with LangChain framework
- Powered by OpenAI GPT-4 and Anthropic Claude
- Integrates with Databricks, Jira, Confluence, and GitLab

---

**Version**: 1.0.0
**Last Updated**: 2025-11-10
**Status**: Design Phase
