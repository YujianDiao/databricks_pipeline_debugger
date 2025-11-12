# Running the Pipeline Debugging System

## Quick Start

### 1. Setup Environment

```bash
# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env

# Edit .env with your credentials
nano .env
```

### 2. Test Integrations

```bash
# Test all integrations
python scripts/test_integrations.py
```

Expected output:
```
Testing All Integrations
============================================================
🔗 Testing Jira Connection...
   ✅ Connected to: https://your-company.atlassian.net
   ✅ Logged in as: your-email@company.com

🔗 Testing GitLab Connection...
   ✅ Connected to project: your-project
   ...

Test Results
============================================================
  Jira            ✅ PASS
  GitLab          ✅ PASS
  Databricks      ✅ PASS
  LLM             ✅ PASS

🎉 All integrations working!
```

### 3. Test a Single Ticket

```bash
# Process a specific ticket (doesn't poll, runs once)
python -m src.main --ticket PROJ-123
```

### 4. Run Continuous Polling

```bash
# Start the system in polling mode
python -m src.main
```

This will:
1. Poll Jira every 5 minutes (configurable)
2. Find bug tickets assigned to configured engineers
3. Process each ticket through the 5-agent pipeline
4. Update Jira with findings

Press `Ctrl+C` to stop.

## Testing Individual Agents

You can test agents in isolation:

```bash
# Test Context Analyzer only
python scripts/test_single_agent.py --agent context --ticket PROJ-123

# Test Pipeline Debugger
python scripts/test_single_agent.py --agent debugger --ticket PROJ-123

# Test Solution Generator
python scripts/test_single_agent.py --agent solution --ticket PROJ-123

# Test Code Reviewer
python scripts/test_single_agent.py --agent reviewer --ticket PROJ-123

# Test Documentation Generator
python scripts/test_single_agent.py --agent documentation --ticket PROJ-123
```

## Configuration

### Monitored Engineers

Edit `.env` or `config/system_config.yaml`:

```yaml
monitored_engineers:
  - engineer1@company.com
  - engineer2@company.com
```

### Poll Interval

```bash
# In .env
POLL_INTERVAL_MINUTES=5
```

### Agent Settings

Each agent can be configured in `config/system_config.yaml`:

```yaml
agents:
  context_analyzer:
    temperature: 0.2
    max_tokens: 2000

  solution_generator:
    include_tests: true
    base_branch: "main"
```

## Debugging

### Enable Debug Logging

```bash
python -m src.main --debug
```

### View Logs

```bash
tail -f logs/application.log
```

### Test Individual Components

```python
# In Python REPL
from src.integrations.jira_client import JiraClient

client = JiraClient()
tickets = client.get_bugs_for_engineer("engineer@company.com")
print(tickets)
```

## Common Issues

### "Missing credentials" Error

Make sure your `.env` file has all required variables:
- `JIRA_URL`, `JIRA_USERNAME`, `JIRA_API_TOKEN`
- `GITLAB_URL`, `GITLAB_TOKEN`, `GITLAB_PROJECT_ID`
- `DATABRICKS_WORKSPACE_URL`, `DATABRICKS_TOKEN`
- `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`

### "No new tickets found"

- Check that engineers are configured correctly
- Verify JQL query matches your ticket structure
- Ensure tickets don't already have "auto-analyzed" label

### LLM Errors

- Check API key is valid
- Verify you have API credits/quota
- Try reducing `max_tokens` if hitting context limits

## Output

The system will:

1. **Create GitLab branches** with fixes: `fix/PROJ-123-auto-fix`
2. **Commit code changes** with descriptive messages
3. **Update Jira tickets** with:
   - Comment with analysis summary
   - Label "auto-analyzed"
   - Label "fix-ready" (if approved)
4. **Generate logs** in `logs/application.log`

## Next Steps

- Review generated code in GitLab branches
- Test fixes in development environment
- Approve and merge to deploy
- Monitor results and refine prompts as needed

## Architecture

```
Jira Ticket → Context Analyzer → Pipeline Debugger → Solution Generator →
Code Reviewer → Documentation Generator → Updated Jira + GitLab Branch
```

See `TECHNICAL_SPEC.md` for detailed architecture documentation.
