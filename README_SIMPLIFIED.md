# Databricks Pipeline Debugger - Simplified Notebook Version

A lightweight, LLM-powered pipeline debugger that runs as a Databricks notebook. Automatically monitors pipeline failures, analyzes root causes, and proposes solutions with code files.

> **✨ NEW**: When running in a Databricks notebook, **no Databricks token is required**! The PoC automatically uses your notebook's authentication context. You only need an LLM API key to get started.

## Overview

This simplified version:
- ✅ Runs entirely within Databricks notebooks
- ✅ Monitors job runs specified in a YAML configuration file
- ✅ Automatically debugs failures using LLM (OpenAI, Anthropic, or Databricks)
- ✅ Saves proposed solutions as code files in organized folders
- ✅ **Modular architecture** for easy customization and testing
- ❌ No Jira integration
- ❌ No GitLab integration
- ❌ No complex orchestration

## Available Notebooks

### 1. Modular Version (Recommended) - `pipeline_debugger_modular.py`
- **Clean, maintainable code**: Separated into reusable modules
- **Easy to customize**: Extend or replace individual modules
- **Better for production**: Clear separation of concerns
- **Easier to test**: Each module can be tested independently

### 2. Original Version - `pipeline_debugger.py`
- **All-in-one**: Complete code in single notebook
- **Quick start**: No module dependencies to understand
- **Works as-is**: Good for simple use cases

## Architecture

```
┌─────────────────────────┐
│  Databricks Notebook    │
│  (Scheduled or Manual)  │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│  Read pipelines_config  │
│  (YAML file)            │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│  Check Job Runs via     │
│  Databricks API         │
└───────────┬─────────────┘
            │
            ▼
   ┌────────┴────────┐
   │ Failures Found? │
   └────────┬────────┘
            │ Yes
            ▼
┌─────────────────────────┐
│  Extract Error Info     │
│  (Logs, Stack Traces)   │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│  Analyze with LLM       │
│  (Root Cause)           │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│  Generate Solution      │
│  (Code + Instructions)  │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│  Save to DBFS Folder    │
│  - Analysis Report      │
│  - Code Files           │
│  - Implementation Guide │
└─────────────────────────┘
```

## Modular Structure

The debugger is organized into clean, reusable modules:

| Module | Description | Key Functions |
|--------|-------------|---------------|
| **config_loader.py** | Configuration management | Widget setup, config loading, component initialization |
| **pipeline_monitor.py** | Monitoring orchestration | Check pipelines, debug runs, coordinate workflow |
| **display_utils.py** | Results visualization | Format tables, display results, send notifications |
| **databricks_monitor.py** | Databricks API client | Get runs, fetch logs, extract errors |
| **llm_debugger.py** | LLM integration | Analyze failures, generate solutions |
| **solution_saver.py** | Solution persistence | Save code files, create reports, organize output |

**For detailed module documentation**, see [docs/MODULE_ARCHITECTURE.md](docs/MODULE_ARCHITECTURE.md)

## Quick Start

### 1. Setup Configuration

Edit `config/pipelines_config.yaml` to specify which pipelines to monitor:

```yaml
databricks:
  workspace_url: "https://your-workspace.cloud.databricks.com"

llm:
  provider: "openai"
  model: "gpt-4-turbo"
  temperature: 0.2
  max_tokens: 4000

output:
  solutions_path: "/dbfs/pipeline_debugger/solutions"

pipelines:
  - name: "daily_data_ingestion"
    job_id: 123456789
    description: "Daily data ingestion from external sources"
    priority: "high"
```

### 2. Set Up Secrets

**Important Note**: When running the PoC in a Databricks notebook, you **do NOT need a Databricks token**! The notebook automatically uses the workspace's authentication context.

You only need to set up the LLM API key:

```bash
# Create secret scope (if not exists)
databricks secrets create-scope --scope pipeline-debugger

# Add LLM API key (REQUIRED)
databricks secrets put --scope pipeline-debugger --key openai-api-key

# Databricks token is NOT needed when running in notebook!
# (Optional: only needed if running outside Databricks)
```

### 3. Upload Files to Databricks

Upload the following to your Databricks workspace:

```
/Workspace/pipeline_debugger/
├── config/
│   └── pipelines_config.yaml
├── src/
│   └── notebook/
│       ├── databricks_monitor.py
│       ├── llm_debugger.py
│       └── solution_saver.py
└── notebooks/
    └── pipeline_debugger.py
```

### 4. Run the Notebook

Open `notebooks/pipeline_debugger.py` in Databricks and:

1. **Configure using widgets** (at the top of the notebook):
   - **Solutions Folder Path**: Where to save results (default: `/dbfs/pipeline_debugger/solutions`)
   - **Config File Path**: Path to your `pipelines_config.yaml`
   - **Source Code Path**: Path to your `src` folder

   You can change these values through the UI widgets without editing code!

2. Update secret scope names in the code (if you used a different scope name)
3. Run all cells manually, or
4. Schedule the notebook to run automatically

**Note**: The solutions folder path is now a user-configurable widget, so you can easily change where debugging results are saved without editing any code.

## Features

### Automatic Failure Detection

Monitors specified pipelines and automatically detects:
- Failed runs
- Timed-out runs
- Canceled runs (optional)

### LLM-Powered Analysis

Uses advanced LLMs to:
- Identify root causes
- Categorize errors (memory, data quality, configuration, etc.)
- Assess severity
- Provide detailed analysis

### Solution Generation

Automatically generates:
- **Code fixes**: Complete, working code files
- **Configuration changes**: Recommended settings
- **Implementation guide**: Step-by-step instructions
- **Testing steps**: How to validate the fix
- **Rollback plan**: How to undo if needed

### Organized Output

Each debugging session creates a folder with:

```
/dbfs/pipeline_debugger/solutions/job_name_run_12345_20251117_143022/
├── README.md                          # Quick summary
├── 01_analysis.md                     # Root cause analysis
├── 01_analysis.json                   # Analysis (JSON)
├── 02_solution_metadata.json          # Solution metadata
├── 03_configuration_changes.md        # Config changes needed
├── 04_implementation_guide.md         # Step-by-step guide
├── code/                              # Proposed code fixes
│   ├── README.md                      # Code files index
│   ├── fixed_pipeline.py              # Fixed code
│   └── utils.py                       # Supporting files
└── complete_result.json               # Full debugging result
```

## Configuration Reference

### Pipeline Configuration

```yaml
pipelines:
  - name: "pipeline_name"           # Human-readable name
    job_id: 123456                  # Databricks job ID
    description: "What this does"   # Description
    priority: "high"                # high|medium|low
    debug_config:
      max_log_lines: 5000           # Max log lines to analyze
      include_cluster_metrics: true # Include cluster stats
      analyze_historical_runs: 5    # Compare with N previous runs
```

### LLM Configuration

```yaml
llm:
  provider: "openai"                # openai|anthropic|databricks
  model: "gpt-4-turbo"              # Model name
  temperature: 0.2                  # Creativity (0.0-1.0)
  max_tokens: 4000                  # Max response length
```

### Monitoring Configuration

```yaml
monitoring:
  check_interval_minutes: 5         # How often to check
  lookback_hours: 24                # How far back to look
  max_runs_per_check: 10            # Max runs to debug per check
```

### Notebook Widget Configuration

The notebook uses Databricks widgets for easy configuration without code changes:

**Available Widgets:**

| Widget Name | Description | Default Value |
|-------------|-------------|---------------|
| `solutions_path` | Root folder for saving debugging results | `/dbfs/pipeline_debugger/solutions` |
| `config_path` | Path to pipelines_config.yaml | `/Workspace/path/to/config/pipelines_config.yaml` |
| `src_path` | Path to source code folder | `/Workspace/path/to/src` |

**How to use:**
1. Open the notebook in Databricks
2. Widgets appear at the top of the notebook
3. Click on any widget to change its value
4. Changes apply immediately when you run the notebook

**Example: Change Solutions Folder**
```python
# Widget will show at top of notebook
# Just click and type your custom path
solutions_path = "/dbfs/custom/location/my_solutions"
```

**For Scheduled Jobs:**
When scheduling the notebook, you can set widget values in the job configuration:
- Go to Job Settings → Parameters
- Add key-value pairs for each widget
- Example: `solutions_path` = `/dbfs/production/pipeline_solutions`

## Usage Examples

### Example 1: Monitor Multiple Pipelines

```yaml
pipelines:
  - name: "data_ingestion"
    job_id: 111
    priority: "high"

  - name: "etl_pipeline"
    job_id: 222
    priority: "medium"

  - name: "reporting"
    job_id: 333
    priority: "low"
```

The debugger will check all three pipelines, prioritizing high-priority ones first.

### Example 2: Debug a Specific Run Manually

Add this cell to the notebook:

```python
# Debug a specific run manually
run_id = 12345
job_id = 678

# Get run details
run_details = monitor.get_run_details(run_id)
error_info = monitor.extract_error_info(run_details)
error_report = monitor.format_error_for_llm(error_info)

# Debug
result = debugger.debug_pipeline(error_report)

# Save
solution_path = saver.save_debug_result(
    result=result,
    run_id=run_id,
    job_id=job_id,
    job_name="My Pipeline"
)

print(f"Solution saved to: {solution_path}")
```

### Example 3: Schedule Automatic Monitoring

1. Open the notebook in Databricks
2. Click "Schedule" in the toolbar
3. Set schedule: "Every 5 minutes" or "Hourly"
4. Select a cluster
5. Save

The notebook will run automatically and debug any failures.

## LLM Provider Setup

### OpenAI

```python
llm:
  provider: "openai"
  model: "gpt-4-turbo"  # or gpt-4, gpt-3.5-turbo
```

Set secret:
```bash
databricks secrets put --scope pipeline-debugger --key openai-api-key
```

### Anthropic Claude

```python
llm:
  provider: "anthropic"
  model: "claude-3-opus-20240229"  # or claude-3-sonnet-20240229
```

Set secret:
```bash
databricks secrets put --scope pipeline-debugger --key anthropic-api-key
```

### Databricks Foundation Models

```python
llm:
  provider: "databricks"
  model: "databricks-llama-2-70b-chat"  # or other foundation models
```

Uses your Databricks token (no additional setup needed).

## Output Format

### Analysis Report (01_analysis.md)

```markdown
# Root Cause Analysis

**Timestamp**: 2025-11-17T14:30:22

## Root Cause

Memory overflow due to inefficient join operation on large datasets

## Category

memory

## Severity

high

## Immediate Error

```
OutOfMemoryError: Java heap space
```

## Detailed Analysis

The pipeline is performing a cross join between two large tables...

## Recommendations

1. Use broadcast join for smaller table
2. Increase driver memory to 16GB
3. Partition data before joining
```

### Implementation Guide (04_implementation_guide.md)

```markdown
# Implementation Guide

## Solution Summary

Optimize join operation using broadcast hint and increased memory

## Implementation Steps

1. Add broadcast hint to join operation
2. Update cluster configuration to increase memory
3. Add data partitioning before join
4. Test with sample data

## Testing Steps

1. Run pipeline on test cluster with sample data
2. Monitor memory usage during join
3. Verify output correctness
4. Compare runtime with previous implementation

## Validation Checks

- [ ] Memory usage stays below 80% of allocated
- [ ] Join completes successfully
- [ ] Output row count matches expected
- [ ] Data quality checks pass
```

## Troubleshooting

### Issue: "Configuration file not found"

**Solution**: Update the `config_path` in the notebook to point to your YAML file:

```python
config_path = "/Workspace/your/path/to/pipelines_config.yaml"
```

### Issue: "API authentication failed"

**Solution**: Verify your secrets are set correctly:

```python
# Test Databricks token
token = dbutils.secrets.get(scope="pipeline-debugger", key="databricks-token")
print(f"Token starts with: {token[:10]}...")

# Test OpenAI key
api_key = dbutils.secrets.get(scope="pipeline-debugger", key="openai-api-key")
print(f"API key starts with: {api_key[:10]}...")
```

### Issue: "No failures detected" but I know there are failures

**Solution**:
1. Check the `lookback_hours` setting - increase it
2. Verify the job_id is correct
3. Check if the runs are truly "FAILED" vs other states

### Issue: LLM response parsing errors

**Solution**: The debugger includes fallback handling. Check the `complete_result.json` for the raw LLM response.

## Cost Estimation

### LLM Costs (approximate)

- **OpenAI GPT-4 Turbo**: ~$0.40 per failure analyzed
- **Anthropic Claude Opus**: ~$0.50 per failure analyzed
- **Anthropic Claude Sonnet**: ~$0.15 per failure analyzed
- **Databricks Foundation Models**: Included in DBU costs

### Databricks Costs

- Notebook runs on existing clusters (no additional cost if using existing clusters)
- DBFS storage: Negligible (~few MB per solution)

### Example Monthly Cost

If you debug 10 failures per month with GPT-4 Turbo:
- 10 failures × $0.40 = **$4/month**

Much cheaper than engineer time!

## Best Practices

1. **Start with high-priority pipelines**: Focus on critical pipelines first
2. **Review solutions before applying**: Always review LLM-generated code
3. **Test in development first**: Never apply solutions directly to production
4. **Keep configuration updated**: Update pipelines_config.yaml as you add/remove jobs
5. **Monitor solution quality**: Track how often solutions actually fix the problem
6. **Set appropriate lookback**: Don't analyze the same failure multiple times

## Limitations

- **Code context**: The debugger doesn't have access to your full pipeline code (only error logs)
- **Complex issues**: May struggle with complex multi-component failures
- **Historical knowledge**: Doesn't learn from past solutions (stateless)
- **Manual review required**: Solutions should always be reviewed by engineers

## Roadmap

Potential future enhancements:
- [ ] Integration with MLflow for tracking solution effectiveness
- [ ] Pattern matching from historical solutions
- [ ] Automatic solution validation (dry-run)
- [ ] Integration with incident management systems
- [ ] Support for streaming pipelines
- [ ] Custom error pattern library

## Support

For issues or questions:
- Check the troubleshooting section above
- Review example configurations
- Check Databricks logs for detailed error messages

## License

[Add your license here]

---

**Version**: 2.0.0 (Simplified Notebook Version)
**Last Updated**: 2025-11-17
**Status**: Ready for Use
