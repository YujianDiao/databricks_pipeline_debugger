"""
Databricks Notebook Pipeline Debugger

A lightweight, LLM-powered pipeline debugger for Databricks.
Monitors job runs, analyzes failures, and proposes solutions.
"""

from .databricks_monitor import DatabricksMonitor
from .llm_debugger import LLMDebugger
from .solution_saver import SolutionSaver
from .config_loader import NotebookConfig
from .pipeline_monitor import PipelineMonitorOrchestrator
from .display_utils import ResultsDisplay, NotificationHelper

__version__ = "2.0.0"
__all__ = [
    "DatabricksMonitor",
    "LLMDebugger",
    "SolutionSaver",
    "NotebookConfig",
    "PipelineMonitorOrchestrator",
    "ResultsDisplay",
    "NotificationHelper"
]
