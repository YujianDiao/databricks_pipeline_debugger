"""
Configuration loader for the pipeline debugger notebook.
Handles widget creation, configuration loading, and initialization.
"""

import os
import yaml
import sys
from typing import Dict, Any, Tuple, Optional


class NotebookConfig:
    """
    Manages configuration for the Databricks pipeline debugger notebook.
    """

    def __init__(self, dbutils):
        """
        Initialize configuration manager.

        Args:
            dbutils: Databricks utilities object
        """
        self.dbutils = dbutils
        self.config = None
        self.solutions_path = None
        self.config_path = None
        self.src_path = None

    def setup_widgets(
        self,
        default_solutions_path: str = "/dbfs/pipeline_debugger/solutions",
        default_config_path: str = "/Workspace/path/to/databricks_pipeline_debugger/config/pipelines_config.yaml",
        default_src_path: str = "/Workspace/path/to/databricks_pipeline_debugger/src"
    ):
        """
        Create Databricks widgets for configuration.

        Args:
            default_solutions_path: Default path for solutions folder
            default_config_path: Default path to config YAML
            default_src_path: Default path to source code
        """
        self.dbutils.widgets.text("solutions_path", default_solutions_path, "Solutions Folder Path")
        self.dbutils.widgets.text("config_path", default_config_path, "Config File Path")
        self.dbutils.widgets.text("src_path", default_src_path, "Source Code Path")

        # Get widget values
        self.solutions_path = self.dbutils.widgets.get("solutions_path")
        self.config_path = self.dbutils.widgets.get("config_path")
        self.src_path = self.dbutils.widgets.get("src_path")

        # Add source to Python path
        if self.src_path not in sys.path:
            sys.path.insert(0, self.src_path)

    def load_config(self) -> Dict[str, Any]:
        """
        Load pipeline configuration from YAML file.

        Returns:
            Configuration dictionary

        Raises:
            FileNotFoundError: If config file doesn't exist
            yaml.YAMLError: If config file is invalid YAML
        """
        if not self.config_path:
            raise ValueError("Config path not set. Call setup_widgets() first.")

        with open(self.config_path, "r") as f:
            self.config = yaml.safe_load(f)

        return self.config

    def get_secrets(
        self,
        scope: str = "pipeline-debugger",
        databricks_token_key: str = "databricks-token",
        llm_api_key: str = "openai-api-key",
        required: bool = False
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Retrieve secrets from Databricks secret scope.

        Args:
            scope: Secret scope name
            databricks_token_key: Key for Databricks token
            llm_api_key: Key for LLM API key
            required: If True, raises error if secrets not found. If False, returns None for missing secrets.

        Returns:
            Tuple of (databricks_token, llm_api_key)

        Note:
            When running in a Databricks notebook, databricks_token is not needed as the
            notebook context provides implicit authentication.
        """
        try:
            databricks_token = self.dbutils.secrets.get(scope=scope, key=databricks_token_key)
        except Exception as e:
            if required:
                raise ValueError(f"Failed to get Databricks token from secret scope: {e}")
            databricks_token = None

        try:
            llm_key = self.dbutils.secrets.get(scope=scope, key=llm_api_key)
        except Exception as e:
            if required:
                raise ValueError(f"Failed to get LLM API key from secret scope: {e}")
            llm_key = None

        return databricks_token, llm_key

    def initialize_components(
        self,
        databricks_token: Optional[str] = None,
        llm_api_key: Optional[str] = None
    ) -> Tuple[Any, Any, Any]:
        """
        Initialize monitor, debugger, and saver components.

        Args:
            databricks_token: Databricks API token (optional when running in notebook)
            llm_api_key: LLM provider API key (required)

        Returns:
            Tuple of (monitor, debugger, saver)

        Note:
            When running in a Databricks notebook, databricks_token can be None
            as the monitor will use notebook context for authentication.
        """
        from notebook.databricks_monitor import DatabricksMonitor
        from notebook.llm_debugger import LLMDebugger
        from notebook.solution_saver import SolutionSaver

        if not self.config:
            raise ValueError("Configuration not loaded. Call load_config() first.")

        # Initialize Databricks monitor
        # When token is None, monitor will use notebook context for auth
        workspace_url = self.config.get("databricks", {}).get("workspace_url")
        monitor = DatabricksMonitor(
            workspace_url=workspace_url,
            token=databricks_token
        )

        # Initialize LLM debugger
        if not llm_api_key:
            raise ValueError("LLM API key is required")

        llm_config = self.config["llm"]
        debugger = LLMDebugger(
            provider=llm_config["provider"],
            model=llm_config["model"],
            temperature=llm_config["temperature"],
            max_tokens=llm_config["max_tokens"],
            api_key=llm_api_key
        )

        # Initialize solution saver (uses widget value)
        saver = SolutionSaver(base_path=self.solutions_path)

        return monitor, debugger, saver

    def print_summary(self):
        """Print configuration summary."""
        if not self.config:
            print("⚠️  Configuration not loaded yet")
            return

        print("=" * 80)
        print("Pipeline Debugger Configuration")
        print("=" * 80)
        print(f"✓ Config file: {self.config_path}")
        print(f"✓ Source path: {self.src_path}")
        print(f"✓ Solutions folder: {self.solutions_path}")
        print(f"✓ Monitoring {len(self.config['pipelines'])} pipeline(s):")

        for pipeline in self.config['pipelines']:
            priority = pipeline.get('priority', 'medium')
            priority_symbol = "🔴" if priority == "high" else "🟡" if priority == "medium" else "🟢"
            print(f"  {priority_symbol} {pipeline['name']} (Job ID: {pipeline['job_id']})")

        print(f"✓ LLM Provider: {self.config['llm']['provider']}")
        print(f"✓ LLM Model: {self.config['llm']['model']}")
        print("=" * 80)
