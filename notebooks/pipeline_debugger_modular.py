# Databricks notebook source
# MAGIC %md
# MAGIC # Databricks Pipeline Debugger (Modular Version)
# MAGIC
# MAGIC This notebook monitors specified Databricks pipelines for failures and automatically:
# MAGIC 1. Detects failed pipeline runs
# MAGIC 2. Analyzes the failure using LLM
# MAGIC 3. Proposes solutions with code files
# MAGIC 4. Saves results to DBFS
# MAGIC
# MAGIC ## Features
# MAGIC - **Modular design**: Clean separation of concerns
# MAGIC - **Configurable**: All paths via widgets
# MAGIC - **Easy to customize**: Modify individual modules without touching notebook
# MAGIC - **Production-ready**: Can be scheduled or run manually
# MAGIC
# MAGIC ## Quick Start
# MAGIC 1. Configure the widgets below
# MAGIC 2. Run all cells
# MAGIC 3. Review results

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Install Dependencies

# COMMAND ----------

# Install required packages
%pip install databricks-sdk openai pyyaml anthropic

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Configuration Setup
# MAGIC
# MAGIC Configure paths using widgets (no code changes needed!)

# COMMAND ----------

from notebook.config_loader import NotebookConfig

# Initialize configuration
nb_config = NotebookConfig(dbutils)

# Setup widgets with defaults (customize these for your environment)
nb_config.setup_widgets(
    default_solutions_path="/dbfs/pipeline_debugger/solutions",
    default_config_path="/Workspace/path/to/databricks_pipeline_debugger/config/pipelines_config.yaml",
    default_src_path="/Workspace/path/to/databricks_pipeline_debugger/src"
)

# Load pipeline configuration
config = nb_config.load_config()

# Print summary
nb_config.print_summary()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Initialize Components
# MAGIC
# MAGIC Initialize monitor, debugger, and saver
# MAGIC
# MAGIC **Note**: When running in a Databricks notebook, no Databricks token is needed!
# MAGIC The monitor automatically uses the notebook's authentication context.

# COMMAND ----------

# Get LLM API key from secrets
# Note: Databricks token is NOT needed when running in notebook
_, llm_api_key = nb_config.get_secrets(
    scope="pipeline-debugger",
    llm_api_key="openai-api-key",
    required=False  # Won't fail if secret scope doesn't exist
)

# If secrets not available, you can set the API key directly here
if not llm_api_key:
    # Option 1: Set directly (not recommended for production)
    # llm_api_key = "your-api-key-here"

    # Option 2: Get from environment variable
    import os
    llm_api_key = os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")

    if not llm_api_key:
        raise ValueError(
            "LLM API key not found. Please either:\n"
            "1. Set up secret scope 'pipeline-debugger' with key 'openai-api-key', or\n"
            "2. Set environment variable OPENAI_API_KEY or ANTHROPIC_API_KEY"
        )

# Initialize components
# databricks_token=None uses notebook context for authentication
monitor, debugger, saver = nb_config.initialize_components(
    databricks_token=None,  # Not needed in notebook!
    llm_api_key=llm_api_key
)

print("✓ All components initialized successfully!")
print(f"  Solutions folder: {nb_config.solutions_path}")
print(f"  Using notebook context for Databricks authentication")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Run Pipeline Monitoring
# MAGIC
# MAGIC Monitor all configured pipelines for failures

# COMMAND ----------

from notebook.pipeline_monitor import PipelineMonitorOrchestrator

# Create orchestrator
orchestrator = PipelineMonitorOrchestrator(
    monitor=monitor,
    debugger=debugger,
    saver=saver,
    config=config
)

# Run monitoring
results = orchestrator.monitor_all_pipelines()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Display Results
# MAGIC
# MAGIC View debugging results in a formatted table

# COMMAND ----------

from notebook.display_utils import ResultsDisplay

if results:
    # Create summary DataFrame
    summary_df = ResultsDisplay.create_summary_dataframe(results)
    display(summary_df)

    # Print status
    status = ResultsDisplay.create_status_widget(results)
    print(f"\n📊 Status Summary:")
    print(f"   Total failures: {status['failures_count']}")
    print(f"   High severity: {status['high_severity_count']}")
    print(f"   Medium severity: {status['medium_severity_count']}")
    print(f"   Low severity: {status['low_severity_count']}")
else:
    ResultsDisplay.print_no_failures_message(len(config['pipelines']))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. View Detailed Solution (Optional)
# MAGIC
# MAGIC Uncomment to view details of a specific solution

# COMMAND ----------

# # View first result in detail
# if results:
#     ResultsDisplay.print_detailed_result(results[0])

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Send Notifications (Optional)
# MAGIC
# MAGIC Send notifications about debugging results

# COMMAND ----------

# from notebook.display_utils import NotificationHelper
#
# notifier = NotificationHelper(config, dbutils)
# notifier.send_notification(results)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Advanced: Debug Specific Run
# MAGIC
# MAGIC Manually debug a specific run by providing run_id and job_id

# COMMAND ----------

# # Example: Debug a specific run
# specific_result = orchestrator.debug_specific_run(
#     run_id=12345,
#     job_id=67890,
#     job_name="My Pipeline"
# )
#
# if specific_result:
#     ResultsDisplay.print_detailed_result(specific_result)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Scheduling This Notebook
# MAGIC
# MAGIC To run this notebook automatically:
# MAGIC
# MAGIC 1. Click **Schedule** in the notebook toolbar
# MAGIC 2. Configure schedule:
# MAGIC    - **Frequency**: Every 5 minutes, hourly, daily, etc.
# MAGIC    - **Cluster**: Select an existing cluster
# MAGIC 3. (Optional) Override widget values in Job Parameters:
# MAGIC    - `solutions_path` = `/dbfs/production/solutions`
# MAGIC    - `config_path` = `/Workspace/prod/config/pipelines_config.yaml`
# MAGIC    - `src_path` = `/Workspace/prod/src`
# MAGIC 4. Save the schedule
# MAGIC
# MAGIC The notebook will run automatically and debug any failures!

# COMMAND ----------

# MAGIC %md
# MAGIC ## Cleanup (Optional)
# MAGIC
# MAGIC Remove widgets if needed

# COMMAND ----------

# # Uncomment to remove widgets
# dbutils.widgets.removeAll()
