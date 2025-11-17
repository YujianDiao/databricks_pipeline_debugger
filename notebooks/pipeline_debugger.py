# Databricks notebook source
# MAGIC %md
# MAGIC # Databricks Pipeline Debugger
# MAGIC
# MAGIC This notebook monitors specified Databricks pipelines for failures and automatically:
# MAGIC 1. Detects failed pipeline runs
# MAGIC 2. Analyzes the failure using LLM
# MAGIC 3. Proposes solutions with code files
# MAGIC 4. Saves results to DBFS
# MAGIC
# MAGIC ## Setup
# MAGIC
# MAGIC 1. Configure your pipelines in `config/pipelines_config.yaml`
# MAGIC 2. Set environment variables or Databricks secrets:
# MAGIC    - `DATABRICKS_TOKEN`
# MAGIC    - `OPENAI_API_KEY` (or your chosen LLM provider)
# MAGIC 3. Run this notebook on a schedule or manually

# COMMAND ----------

# MAGIC %md
# MAGIC ## Install Dependencies

# COMMAND ----------

# Install required packages
%pip install openai pyyaml requests

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

import os
import yaml
import sys
from datetime import datetime
from pathlib import Path

# Create user-configurable widgets
dbutils.widgets.text("solutions_path", "/dbfs/pipeline_debugger/solutions", "Solutions Folder Path")
dbutils.widgets.text("config_path", "/Workspace/path/to/databricks_pipeline_debugger/config/pipelines_config.yaml", "Config File Path")
dbutils.widgets.text("src_path", "/Workspace/path/to/databricks_pipeline_debugger/src", "Source Code Path")

# Get widget values
solutions_path = dbutils.widgets.get("solutions_path")
config_path = dbutils.widgets.get("config_path")
src_path = dbutils.widgets.get("src_path")

# Add src to path
sys.path.insert(0, src_path)

# Load configuration
with open(config_path, "r") as f:
    config = yaml.safe_load(f)

print("Configuration loaded successfully!")
print(f"Monitoring {len(config['pipelines'])} pipeline(s)")
print(f"Solutions will be saved to: {solutions_path}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Initialize Components

# COMMAND ----------

from notebook.databricks_monitor import DatabricksMonitor
from notebook.llm_debugger import LLMDebugger
from notebook.solution_saver import SolutionSaver

# Initialize Databricks monitor
workspace_url = config["databricks"]["workspace_url"]
token = dbutils.secrets.get(scope="your-scope", key="databricks-token")

monitor = DatabricksMonitor(
    workspace_url=workspace_url,
    token=token
)

# Initialize LLM debugger
llm_config = config["llm"]
api_key = dbutils.secrets.get(scope="your-scope", key="openai-api-key")

debugger = LLMDebugger(
    provider=llm_config["provider"],
    model=llm_config["model"],
    temperature=llm_config["temperature"],
    max_tokens=llm_config["max_tokens"],
    api_key=api_key
)

# Initialize solution saver
# Use widget value for solutions path (overrides config file)
saver = SolutionSaver(base_path=solutions_path)

print("✓ All components initialized successfully!")
print(f"  Solutions folder: {solutions_path}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Check for Failed Runs

# COMMAND ----------

def check_and_debug_pipeline(pipeline_config):
    """
    Check a pipeline for failures and debug if found.

    Args:
        pipeline_config: Pipeline configuration from YAML
    """
    job_id = pipeline_config["job_id"]
    job_name = pipeline_config["name"]
    priority = pipeline_config.get("priority", "medium")
    debug_config = pipeline_config.get("debug_config", {})

    print(f"\n{'='*80}")
    print(f"🔍 Checking pipeline: {job_name} (Job ID: {job_id})")
    print(f"   Priority: {priority}")
    print(f"{'='*80}\n")

    # Get failed runs
    lookback_hours = config["monitoring"]["lookback_hours"]
    failed_runs = monitor.get_job_runs(
        job_id=job_id,
        lookback_hours=lookback_hours,
        only_failed=True,
        limit=5
    )

    if not failed_runs:
        print(f"✓ No failures found in the last {lookback_hours} hours")
        return None

    print(f"⚠️  Found {len(failed_runs)} failed run(s)")

    results = []

    # Debug each failed run
    for i, run in enumerate(failed_runs[:config["monitoring"]["max_runs_per_check"]], 1):
        run_id = run["run_id"]
        print(f"\n--- Debugging Run {i}/{len(failed_runs)} (Run ID: {run_id}) ---")

        # Get detailed run information
        run_details = monitor.get_run_details(run_id)
        if not run_details:
            print(f"❌ Could not retrieve details for run {run_id}")
            continue

        # Extract error information
        error_info = monitor.extract_error_info(run_details)
        error_report = monitor.format_error_for_llm(error_info)

        # Get job info
        job_info = monitor.get_job_info(job_id)

        # Get historical context if enabled
        historical_context = None
        if debug_config.get("analyze_historical_runs", 0) > 0:
            historical_runs = monitor.get_job_runs(
                job_id=job_id,
                lookback_hours=lookback_hours * 7,  # Look back further
                only_failed=False,
                limit=debug_config["analyze_historical_runs"]
            )
            historical_context = f"Recent runs: {len(historical_runs)} in the past week"

        # Debug with LLM
        try:
            result = debugger.debug_pipeline(
                error_report=error_report,
                job_info=job_info,
                historical_context=historical_context
            )

            # Save solution
            solution_path = saver.save_debug_result(
                result=result,
                run_id=run_id,
                job_id=job_id,
                job_name=job_name
            )

            results.append({
                "run_id": run_id,
                "job_id": job_id,
                "job_name": job_name,
                "solution_path": solution_path,
                "result": result
            })

            print(f"✓ Debugging complete for run {run_id}")

        except Exception as e:
            print(f"❌ Error debugging run {run_id}: {e}")
            import traceback
            traceback.print_exc()

    return results

# COMMAND ----------

# MAGIC %md
# MAGIC ## Monitor All Pipelines

# COMMAND ----------

def monitor_all_pipelines():
    """Monitor all configured pipelines for failures."""
    print(f"\n{'='*80}")
    print(f"Pipeline Monitoring - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*80}\n")

    all_results = []

    # Sort pipelines by priority (high -> medium -> low)
    priority_order = {"high": 0, "medium": 1, "low": 2}
    sorted_pipelines = sorted(
        config["pipelines"],
        key=lambda p: priority_order.get(p.get("priority", "medium"), 1)
    )

    for pipeline in sorted_pipelines:
        try:
            results = check_and_debug_pipeline(pipeline)
            if results:
                all_results.extend(results)
        except Exception as e:
            print(f"❌ Error checking pipeline {pipeline['name']}: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n{'='*80}")
    print(f"Monitoring Complete")
    print(f"{'='*80}\n")
    print(f"Total failed runs debugged: {len(all_results)}")

    if all_results:
        print("\nSummary:")
        for result in all_results:
            analysis = result["result"]["analysis"]
            print(f"\n• {result['job_name']} (Run {result['run_id']})")
            print(f"  Root Cause: {analysis.get('root_cause', 'Unknown')}")
            print(f"  Severity: {analysis.get('severity', 'Unknown')}")
            print(f"  Solution: {result['solution_path']}")

    return all_results

# Run monitoring
results = monitor_all_pipelines()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Display Results

# COMMAND ----------

# Create summary display
if results:
    import pandas as pd

    summary_data = []
    for result in results:
        analysis = result["result"]["analysis"]
        solution = result["result"]["solution"]

        summary_data.append({
            "Job Name": result["job_name"],
            "Run ID": result["run_id"],
            "Root Cause": analysis.get("root_cause", "Unknown")[:80],
            "Category": analysis.get("category", "Unknown"),
            "Severity": analysis.get("severity", "Unknown"),
            "Solution Type": solution.get("solution_type", "Unknown"),
            "Files Generated": len(solution.get("files", [])),
            "Solution Path": result["solution_path"]
        })

    summary_df = pd.DataFrame(summary_data)
    display(summary_df)
else:
    print("✓ No failures detected in monitored pipelines")

# COMMAND ----------

# MAGIC %md
# MAGIC ## View Specific Solution (Optional)

# COMMAND ----------

# Example: View details of a specific solution
# Uncomment and modify to inspect a specific result

# if results:
#     # Get first result
#     result = results[0]
#
#     print("="*80)
#     print("DETAILED SOLUTION")
#     print("="*80)
#
#     # Display analysis
#     analysis = result["result"]["analysis"]
#     print("\n## Root Cause Analysis\n")
#     print(f"Root Cause: {analysis.get('root_cause')}")
#     print(f"Category: {analysis.get('category')}")
#     print(f"Severity: {analysis.get('severity')}")
#     print(f"\nAnalysis:\n{analysis.get('analysis')}")
#
#     print("\nRecommendations:")
#     for i, rec in enumerate(analysis.get('recommendations', []), 1):
#         print(f"{i}. {rec}")
#
#     # Display solution
#     solution = result["result"]["solution"]
#     print("\n## Solution\n")
#     print(f"Type: {solution.get('solution_type')}")
#     print(f"Summary: {solution.get('summary')}")
#
#     print("\nImplementation Steps:")
#     for i, step in enumerate(solution.get('implementation_steps', []), 1):
#         print(f"{i}. {step}")
#
#     # Display generated files
#     files = solution.get('files', [])
#     if files:
#         print(f"\nGenerated Files ({len(files)}):")
#         for file_info in files:
#             print(f"\n### {file_info['path']}")
#             print(f"Description: {file_info['description']}")
#             print("\nCode:")
#             print("```python")
#             print(file_info['content'][:500])  # First 500 chars
#             if len(file_info['content']) > 500:
#                 print("... (truncated)")
#             print("```")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Schedule This Notebook
# MAGIC
# MAGIC To run this notebook automatically:
# MAGIC
# MAGIC 1. Click "Schedule" in the notebook toolbar
# MAGIC 2. Set schedule (e.g., every 5 minutes, hourly, etc.)
# MAGIC 3. Select cluster
# MAGIC 4. Save schedule
# MAGIC
# MAGIC Or use Databricks Jobs API to create a scheduled job programmatically.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Notification Helper (Optional)

# COMMAND ----------

def send_notification(results):
    """
    Send notification about debugging results.
    Configure this based on your notification preferences.
    """
    if not results:
        return

    if not config.get("notifications", {}).get("enabled", False):
        return

    # Email notification example
    if "email" in config["notifications"].get("channels", []):
        email_config = config["notifications"]["email"]
        recipients = email_config.get("recipients", [])

        subject = f"Pipeline Debugger: {len(results)} failure(s) analyzed"

        body = f"""
Pipeline Debugger has analyzed {len(results)} failed run(s):

"""

        for result in results:
            analysis = result["result"]["analysis"]
            body += f"""
Job: {result['job_name']}
Run ID: {result['run_id']}
Root Cause: {analysis.get('root_cause', 'Unknown')}
Severity: {analysis.get('severity', 'Unknown')}
Solution: {result['solution_path']}

"""

        body += f"""
View full solutions in DBFS at: {config['output']['solutions_path']}

Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""

        # Send email (implement based on your email service)
        # dbutils.notebook.run("send_email_notebook", 60, {
        #     "to": ",".join(recipients),
        #     "subject": subject,
        #     "body": body
        # })

        print(f"✓ Notification sent to {len(recipients)} recipient(s)")

# Uncomment to enable notifications
# send_notification(results)
