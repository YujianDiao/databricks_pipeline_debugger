# Module Architecture

The Databricks Pipeline Debugger uses a modular architecture for better maintainability, testability, and flexibility.

> **✨ Authentication Update**: When running in a Databricks notebook, **no Databricks token is required**! The `DatabricksMonitor` module automatically uses the notebook's authentication context via the Databricks SDK.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    Databricks Notebook                          │
│                 (pipeline_debugger_modular.py)                  │
└────────────┬────────────────────────────────────────────────────┘
             │
             │ Uses
             │
┌────────────▼─────────────────────────────────────────────────────┐
│                     Core Modules                                 │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────┐  ┌──────────────────┐  ┌────────────────┐ │
│  │ NotebookConfig  │  │ PipelineMonitor  │  │ ResultsDisplay │ │
│  │                 │  │   Orchestrator   │  │                │ │
│  │ • Widget setup  │  │                  │  │ • Formatting   │ │
│  │ • Config load   │  │ • Check failures │  │ • DataFrames   │ │
│  │ • Initialize    │  │ • Debug runs     │  │ • Previews     │ │
│  └────────┬────────┘  └────────┬─────────┘  └───────┬────────┘ │
│           │                    │                     │          │
│           │                    │                     │          │
│           └────────────────────┼─────────────────────┘          │
│                                │                                │
└────────────────────────────────┼────────────────────────────────┘
                                 │
                                 │ Uses
                                 │
┌────────────────────────────────▼─────────────────────────────────┐
│                    Foundation Modules                            │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ DatabricksMonitor│  │ LLMDebugger  │  │ SolutionSaver    │  │
│  │                  │  │              │  │                  │  │
│  │ • API calls      │  │ • LLM calls  │  │ • Save analysis  │  │
│  │ • Get runs       │  │ • Analyze    │  │ • Save code      │  │
│  │ • Get logs       │  │ • Generate   │  │ • Save docs      │  │
│  └──────────────────┘  └──────────────┘  └──────────────────┘  │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

## Module Descriptions

### Core Modules (Orchestration Layer)

#### 1. `config_loader.py` - NotebookConfig

**Purpose**: Manages notebook configuration and initialization.

**Key Functions**:
- `setup_widgets()` - Creates Databricks widgets for user configuration
- `load_config()` - Loads pipeline configuration from YAML
- `get_secrets()` - Retrieves credentials from Databricks secrets (optional)
- `initialize_components()` - Creates monitor, debugger, and saver instances
- `print_summary()` - Displays configuration summary

**Note**: When running in a Databricks notebook, only the LLM API key is required. Databricks authentication uses the notebook context automatically.

**Usage**:
```python
from notebook.config_loader import NotebookConfig

nb_config = NotebookConfig(dbutils)
nb_config.setup_widgets()
config = nb_config.load_config()

# Note: When running in notebook, databricks_token is not needed!
monitor, debugger, saver = nb_config.initialize_components(
    databricks_token=None,  # Uses notebook context
    llm_api_key=api_key
)
```

#### 2. `pipeline_monitor.py` - PipelineMonitorOrchestrator

**Purpose**: Orchestrates the monitoring and debugging workflow.

**Key Functions**:
- `monitor_all_pipelines()` - Checks all configured pipelines
- `check_and_debug_pipeline()` - Checks a single pipeline
- `debug_specific_run()` - Manually debug a specific run
- `_debug_single_run()` - Internal method to debug one run

**Usage**:
```python
from notebook.pipeline_monitor import PipelineMonitorOrchestrator

orchestrator = PipelineMonitorOrchestrator(monitor, debugger, saver, config)
results = orchestrator.monitor_all_pipelines()
```

#### 3. `display_utils.py` - ResultsDisplay & NotificationHelper

**Purpose**: Handles visualization and notifications.

**ResultsDisplay Methods**:
- `create_summary_dataframe()` - Creates pandas DataFrame of results
- `print_detailed_result()` - Prints detailed solution info
- `print_no_failures_message()` - Shows "all healthy" message
- `format_notification_message()` - Formats for notifications
- `create_status_widget()` - Creates status metrics
- `print_solution_preview()` - Shows solution folder preview

**NotificationHelper Methods**:
- `send_notification()` - Sends notifications via configured channels
- `_send_email_notification()` - Email notification (placeholder)
- `_send_slack_notification()` - Slack notification (placeholder)

**Usage**:
```python
from notebook.display_utils import ResultsDisplay, NotificationHelper

# Display results
df = ResultsDisplay.create_summary_dataframe(results)
display(df)

# Send notifications
notifier = NotificationHelper(config, dbutils)
notifier.send_notification(results)
```

### Foundation Modules (Service Layer)

#### 4. `databricks_monitor.py` - DatabricksMonitor

**Purpose**: Interacts with Databricks SDK to monitor jobs.

**Authentication**: When running in a Databricks notebook, **no token is needed**! The SDK automatically uses the notebook's authentication context.

**Key Methods**:
- `get_job_runs()` - Retrieves recent job runs
- `get_run_details()` - Gets detailed run information
- `get_run_output()` - Gets run output/logs
- `get_cluster_logs()` - Gets cluster event logs
- `extract_error_info()` - Extracts structured error info
- `format_error_for_llm()` - Formats errors for LLM analysis

**Usage**: Typically used through `PipelineMonitorOrchestrator`, but can be used directly:
```python
from notebook.databricks_monitor import DatabricksMonitor

# In notebook - no token needed!
monitor = DatabricksMonitor()  # Uses notebook context
failed_runs = monitor.get_job_runs(job_id, only_failed=True)

# Outside notebook - explicit credentials
monitor = DatabricksMonitor(workspace_url, token)
```

#### 5. `llm_debugger.py` - LLMDebugger

**Purpose**: Uses LLM to analyze failures and generate solutions.

**Key Methods**:
- `analyze_failure()` - Identifies root cause
- `generate_solution()` - Generates code fixes
- `debug_pipeline()` - Complete workflow (analyze + solve)
- `_call_llm()` - Internal LLM API call

**Supported Providers**: OpenAI, Anthropic, Databricks Foundation Models

**Usage**: Typically used through `PipelineMonitorOrchestrator`, but can be used directly:
```python
from notebook.llm_debugger import LLMDebugger

debugger = LLMDebugger(provider="openai", model="gpt-4-turbo", api_key=key)
result = debugger.debug_pipeline(error_report, job_info)
```

#### 6. `solution_saver.py` - SolutionSaver

**Purpose**: Saves debugging results to organized folders.

**Key Methods**:
- `save_debug_result()` - Saves complete debugging result
- `list_solutions()` - Lists saved solutions
- `_save_analysis()` - Saves root cause analysis
- `_save_code_files()` - Saves generated code files
- `_save_implementation_guide()` - Saves implementation steps
- `_create_readme()` - Creates folder README

**Output Structure**:
```
/dbfs/pipeline_debugger/solutions/job_name_run_12345_timestamp/
├── README.md
├── 01_analysis.md
├── 01_analysis.json
├── 02_solution_metadata.json
├── 03_configuration_changes.md
├── 04_implementation_guide.md
├── code/
│   ├── README.md
│   ├── fixed_pipeline.py
│   └── utils.py
└── complete_result.json
```

**Usage**: Typically used through `PipelineMonitorOrchestrator`, but can be used directly:
```python
from notebook.solution_saver import SolutionSaver

saver = SolutionSaver(base_path="/dbfs/solutions")
path = saver.save_debug_result(result, run_id, job_id, job_name)
```

## Module Dependencies

```
NotebookConfig
    └── Uses: DatabricksMonitor, LLMDebugger, SolutionSaver

PipelineMonitorOrchestrator
    └── Uses: DatabricksMonitor, LLMDebugger, SolutionSaver

ResultsDisplay
    └── Uses: pandas (no internal dependencies)

NotificationHelper
    └── Uses: ResultsDisplay

DatabricksMonitor
    └── Uses: databricks-sdk

LLMDebugger
    └── Uses: openai, anthropic

SolutionSaver
    └── Uses: json, os (no external dependencies)
```

## Benefits of Modular Architecture

### 1. Separation of Concerns
- **Configuration** - `NotebookConfig`
- **Orchestration** - `PipelineMonitorOrchestrator`
- **Visualization** - `ResultsDisplay`
- **Services** - `DatabricksMonitor`, `LLMDebugger`, `SolutionSaver`

### 2. Easier Testing
Each module can be tested independently:
```python
# Test monitor (in notebook context)
monitor = DatabricksMonitor()  # No token needed!
assert monitor.get_job_runs(123) is not None

# Test monitor (outside notebook)
monitor = DatabricksMonitor(test_url, test_token)
assert monitor.get_job_runs(123) is not None

# Test debugger
debugger = LLMDebugger(provider="openai", api_key=test_key)
result = debugger.analyze_failure(test_error_report)
assert result["root_cause"] is not None
```

### 3. Easier Customization
Replace or extend individual modules:
```python
# Custom saver
class CustomSolutionSaver(SolutionSaver):
    def save_debug_result(self, result, run_id, job_id, job_name):
        # Custom save logic (e.g., to different storage)
        super().save_debug_result(result, run_id, job_id, job_name)
        self._save_to_s3(result)  # Additional save

# Use custom saver
saver = CustomSolutionSaver(base_path="/dbfs/solutions")
```

### 4. Better Maintainability
- Changes isolated to specific modules
- Clear responsibilities
- Easy to understand code flow
- Reduced coupling

### 5. Reusability
Modules can be used in different contexts:
```python
# Use monitor standalone for custom monitoring (in notebook)
monitor = DatabricksMonitor()  # No credentials needed!
for job_id in my_critical_jobs:
    runs = monitor.get_job_runs(job_id, only_failed=True)
    if runs:
        alert_team(job_id, runs)
```

## File Organization

```
src/notebook/
├── __init__.py                    # Package exports
├── config_loader.py               # Configuration management
├── pipeline_monitor.py            # Orchestration logic
├── display_utils.py               # Display & notifications
├── databricks_monitor.py          # Databricks API client
├── llm_debugger.py                # LLM integration
└── solution_saver.py              # Solution persistence

notebooks/
├── pipeline_debugger.py           # Original monolithic notebook
└── pipeline_debugger_modular.py   # New modular notebook (recommended)
```

## Migration Guide

### From Monolithic to Modular

**Old approach** (pipeline_debugger.py):
- All code in one large notebook
- Hard to test individual components
- Difficult to customize

**New approach** (pipeline_debugger_modular.py):
- Clean notebook with clear sections
- Import and use modules
- Easy to customize by replacing modules
- Testable components

### Usage Recommendation

**For new users**: Use `pipeline_debugger_modular.py`
- Cleaner structure
- Easier to understand
- Better for production

**For existing users**: Either works fine
- `pipeline_debugger.py` - Original, works as-is
- `pipeline_debugger_modular.py` - Recommended for new deployments

## Extension Examples

### Example 1: Custom LLM Provider

```python
from notebook.llm_debugger import LLMDebugger

class AzureOpenAIDebugger(LLMDebugger):
    def _setup_client(self, api_key):
        # Custom Azure OpenAI setup
        import openai
        openai.api_type = "azure"
        openai.api_base = "https://your-resource.openai.azure.com/"
        self.client = openai
```

### Example 2: Custom Display

```python
from notebook.display_utils import ResultsDisplay

class SlackResultsDisplay(ResultsDisplay):
    def send_to_slack(self, results, webhook_url):
        import requests
        message = self.format_notification_message(results)
        requests.post(webhook_url, json={"text": message})
```

### Example 3: Custom Monitoring Logic

```python
from notebook.pipeline_monitor import PipelineMonitorOrchestrator

class SmartOrchestrator(PipelineMonitorOrchestrator):
    def monitor_all_pipelines(self):
        # Only monitor pipelines that failed recently
        results = super().monitor_all_pipelines()

        # Send different alerts based on severity
        high_severity = [r for r in results if r["result"]["analysis"]["severity"] == "high"]
        if high_severity:
            self.page_oncall(high_severity)

        return results
```

## Best Practices

1. **Use the modular notebook** for new deployments
2. **Import only what you need** to keep notebooks clean
3. **Extend modules** via inheritance for custom behavior
4. **Test modules independently** before integrating
5. **Keep notebooks simple** - complex logic belongs in modules
6. **Document customizations** in your notebook comments

## Support

For questions about module architecture:
- See individual module docstrings
- Check example usage in `pipeline_debugger_modular.py`
- Review this architecture document
