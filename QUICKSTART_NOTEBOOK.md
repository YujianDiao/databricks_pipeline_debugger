# Quick Start Guide - Databricks Notebook Pipeline Debugger

Get started with the simplified Databricks notebook pipeline debugger in 10 minutes.

> **✨ IMPORTANT**: When running in a Databricks notebook, **no Databricks token is needed**! The notebook uses your workspace's implicit authentication. You only need an LLM API key.

## Prerequisites

- Databricks workspace (any tier)
- Access to Databricks Jobs you want to monitor
- OpenAI API key (or Anthropic/Databricks Foundation Model access)

## Step 1: Clone or Upload Files (5 minutes)

### Option A: Clone Repository

```bash
# In your Databricks workspace, use the Repos feature
# 1. Click "Repos" in the sidebar
# 2. Click "Add Repo"
# 3. Enter your repository URL
# 4. Clone
```

### Option B: Manual Upload

Upload these files to your Databricks workspace:

```
/Workspace/Users/your.email@company.com/pipeline_debugger/
├── config/
│   └── pipelines_config.yaml
├── src/
│   └── notebook/
│       ├── __init__.py
│       ├── databricks_monitor.py
│       ├── llm_debugger.py
│       └── solution_saver.py
└── notebooks/
    └── pipeline_debugger.py
```

## Step 2: Configure Your Pipelines (2 minutes)

Edit `config/pipelines_config.yaml`:

```yaml
databricks:
  workspace_url: "https://your-workspace.cloud.databricks.com"  # Update this!

llm:
  provider: "openai"
  model: "gpt-4-turbo"
  temperature: 0.2
  max_tokens: 4000

output:
  solutions_path: "/dbfs/pipeline_debugger/solutions"

monitoring:
  check_interval_minutes: 5
  lookback_hours: 24
  max_runs_per_check: 10

pipelines:
  # Add your pipelines here
  - name: "my_first_pipeline"
    job_id: YOUR_JOB_ID  # Find this in Databricks UI -> Workflows
    description: "My important pipeline"
    priority: "high"
    debug_config:
      max_log_lines: 5000
      include_cluster_metrics: true
      analyze_historical_runs: 5
```

**How to find your Job ID:**
1. Go to Databricks UI
2. Click "Workflows" in sidebar
3. Click on your job
4. Look at the URL: `...databricks.com/jobs/123456` → Job ID is `123456`

## Step 3: Set Up Secrets (1 minute)

**Important Note**: When running in a Databricks notebook, you **do NOT need a Databricks token**! The notebook uses implicit authentication.

You only need to set up your LLM API key:

### Create Secret Scope

In a Databricks notebook, run:

```python
# Create secret scope
dbutils.secrets.createScope(scope="pipeline-debugger")
```

Or use the Databricks CLI:

```bash
databricks secrets create-scope --scope pipeline-debugger
```

### Add Your LLM API Key

**Using Databricks UI:**
1. Go to `https://your-workspace.cloud.databricks.com/#secrets/createScope`
2. Create scope: `pipeline-debugger`
3. Add secret:
   - Key: `openai-api-key`, Value: Your OpenAI API key
   - (No Databricks token needed!)

**Using CLI:**

```bash
# Add OpenAI API key
databricks secrets put --scope pipeline-debugger --key openai-api-key
# Paste your API key when prompted
```

**Alternative**: If you don't want to use secrets, you can set the API key as an environment variable or directly in the notebook code (see Step 4)

## Step 4: Configure Notebook (1 minute)

Open `notebooks/pipeline_debugger.py` in Databricks. You'll see configurable widgets at the top:

**Widget Parameters:**
- **Solutions Folder Path**: Where to save debugging results (default: `/dbfs/pipeline_debugger/solutions`)
- **Config File Path**: Path to your `pipelines_config.yaml` file
- **Source Code Path**: Path to your `src` folder

**Two ways to configure:**

### Option A: Use Widgets (Recommended - No Code Changes!)
1. Open the notebook
2. Click on the widget fields at the top
3. Update the paths:
   - Config File Path: `/Workspace/Users/your.email@company.com/pipeline_debugger/config/pipelines_config.yaml`
   - Source Code Path: `/Workspace/Users/your.email@company.com/pipeline_debugger/src`
   - Solutions Folder Path: `/dbfs/pipeline_debugger/solutions` (or your preferred location)

### Option B: Edit Widget Defaults (If using scheduled jobs)
Update the default values in the notebook code:

```python
dbutils.widgets.text("solutions_path", "/dbfs/pipeline_debugger/solutions", "Solutions Folder Path")
dbutils.widgets.text("config_path", "/Workspace/Users/your.email@company.com/pipeline_debugger/config/pipelines_config.yaml", "Config File Path")
dbutils.widgets.text("src_path", "/Workspace/Users/your.email@company.com/pipeline_debugger/src", "Source Code Path")
```

Also update the secret scope if you used a different name (around line 75):
```python
token = dbutils.secrets.get(scope="pipeline-debugger", key="databricks-token")
api_key = dbutils.secrets.get(scope="pipeline-debugger", key="openai-api-key")
```

## Step 5: Run the Notebook! (< 1 minute)

1. Open `notebooks/pipeline_debugger.py` in Databricks
2. Attach to a cluster
3. Configure widgets (if needed)
4. Click "Run All"

The notebook will:
- Check all configured pipelines for failures
- Analyze any failures it finds
- Generate solutions with code files
- Save everything to DBFS

## Example Output

If failures are found, you'll see:

```
================================================================================
Pipeline Monitoring - 2025-11-17 14:30:22
================================================================================

🔍 Checking pipeline: my_first_pipeline (Job ID: 123456)
   Priority: high
================================================================================

⚠️  Found 1 failed run(s)

--- Debugging Run 1/1 (Run ID: 789012) ---
🔍 Analyzing failure...
✓ Root cause identified: Memory overflow in join operation
  Category: memory
  Severity: high

💡 Generating solution...
✓ Solution generated: Optimize join with broadcast hint and increased memory
  Type: code_fix
  Files to create/modify: 2

✓ Solution saved to: /dbfs/pipeline_debugger/solutions/my_first_pipeline_run_789012_20251117_143022
✓ Debugging complete for run 789012

================================================================================
Monitoring Complete
================================================================================
Total failed runs debugged: 1

Summary:

• my_first_pipeline (Run 789012)
  Root Cause: Memory overflow in join operation causing OOM errors
  Severity: high
  Solution: /dbfs/pipeline_debugger/solutions/my_first_pipeline_run_789012_20251117_143022
```

## View Your Solution

Navigate to the solution folder in DBFS:

```
/dbfs/pipeline_debugger/solutions/my_first_pipeline_run_789012_20251117_143022/
├── README.md                      # Start here!
├── 01_analysis.md                 # Root cause analysis
├── 04_implementation_guide.md     # Step-by-step fix
└── code/                          # Proposed fixes
    ├── fixed_pipeline.py
    └── optimized_join.py
```

Open `README.md` first for a quick summary!

## Optional: Schedule Automatic Monitoring

To run this notebook automatically every 5 minutes:

1. Open the notebook
2. Click "Schedule" in top right
3. Configure:
   - **Name**: "Pipeline Debugger Monitor"
   - **Schedule**: Every 5 minutes (or your preference)
   - **Cluster**: Select an existing cluster or create new
4. Click "Create"

Now the notebook will automatically monitor your pipelines!

## Next Steps

### Test with a Real Failure

1. Trigger a failure in one of your monitored pipelines (optional: use a test pipeline)
2. Wait for the notebook to run (or run manually)
3. Check the solutions folder
4. Review the analysis and proposed fix
5. Test the fix in a development environment
6. Apply to production if validated

### Add More Pipelines

Edit `config/pipelines_config.yaml` and add more pipelines:

```yaml
pipelines:
  - name: "data_ingestion"
    job_id: 111111
    priority: "high"

  - name: "etl_pipeline"
    job_id: 222222
    priority: "medium"

  - name: "reporting"
    job_id: 333333
    priority: "low"
```

### Customize LLM Settings

Try different models:

```yaml
llm:
  provider: "anthropic"
  model: "claude-3-sonnet-20240229"  # Faster and cheaper than Opus
  temperature: 0.1  # More deterministic
  max_tokens: 3000
```

## Troubleshooting

### "Configuration file not found"

**Fix**: Update the `config_path` in the notebook to the correct location.

### "Authentication failed"

**Fix**: Verify your secrets are set:

```python
# In a notebook cell:
token = dbutils.secrets.get(scope="pipeline-debugger", key="databricks-token")
print(f"Token exists: {len(token) > 0}")

api_key = dbutils.secrets.get(scope="pipeline-debugger", key="openai-api-key")
print(f"API key exists: {len(api_key) > 0}")
```

### "No failures detected"

This is good! It means your pipelines are healthy. To test:
1. Increase `lookback_hours` to 168 (1 week)
2. Check a job that you know has failed recently
3. Verify the job_id is correct

### "Package not found"

**Fix**: Make sure the first cell runs:

```python
%pip install openai pyyaml requests
```

Restart the Python kernel after installing.

## Tips

1. **Start small**: Begin with 1-2 critical pipelines
2. **Review solutions**: Always review before applying to production
3. **Use test pipelines**: Test the debugger on non-critical pipelines first
4. **Adjust lookback**: Set `lookback_hours` based on your needs
5. **Monitor costs**: Track your LLM API usage

## Cost Estimate

For a typical use case:
- **10 failures per month**
- **Using GPT-4 Turbo**
- **Cost: ~$4/month**

Much cheaper than engineer debugging time!

## Support

- **Documentation**: See `README_SIMPLIFIED.md` for full documentation
- **Configuration**: See `config/pipelines_config.yaml` for all options
- **Examples**: Check the notebook for usage examples

## Success!

You're now automatically monitoring and debugging your Databricks pipelines! 🎉

The system will:
- ✅ Detect failures automatically
- ✅ Analyze root causes with AI
- ✅ Generate code fixes
- ✅ Save organized solutions
- ✅ Run on your schedule

Focus on reviewing and applying the solutions, not debugging from scratch!
