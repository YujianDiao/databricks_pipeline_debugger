"""
Simplified Databricks monitoring client for notebook usage.
This module provides lightweight methods to monitor job runs and retrieve failure information.
"""

import os
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import json


class DatabricksMonitor:
    """
    Lightweight Databricks monitoring client for use in notebooks.
    Monitors job runs and retrieves failure information.
    """

    def __init__(self, workspace_url: str = None, token: str = None):
        """
        Initialize the Databricks monitor.

        Args:
            workspace_url: Databricks workspace URL (e.g., https://your-workspace.cloud.databricks.com)
            token: Databricks personal access token
        """
        self.workspace_url = workspace_url or os.getenv("DATABRICKS_WORKSPACE_URL")
        self.token = token or os.getenv("DATABRICKS_TOKEN")

        if not self.workspace_url:
            raise ValueError("Databricks workspace URL is required")
        if not self.token:
            raise ValueError("Databricks token is required")

        # Remove trailing slash from workspace URL
        self.workspace_url = self.workspace_url.rstrip("/")

        # Setup session
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        })

    def get_job_runs(
        self,
        job_id: int,
        limit: int = 25,
        lookback_hours: int = 24,
        only_failed: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Get recent runs for a specific job.

        Args:
            job_id: Databricks job ID
            limit: Maximum number of runs to retrieve
            lookback_hours: How far back to look for runs
            only_failed: Only return failed runs

        Returns:
            List of run information dictionaries
        """
        url = f"{self.workspace_url}/api/2.1/jobs/runs/list"

        # Calculate start time
        start_time_ms = int((datetime.now() - timedelta(hours=lookback_hours)).timestamp() * 1000)

        params = {
            "job_id": job_id,
            "limit": limit,
            "start_time_from": start_time_ms
        }

        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            runs = data.get("runs", [])

            # Filter for failed runs if requested
            if only_failed:
                runs = [
                    run for run in runs
                    if run.get("state", {}).get("life_cycle_state") == "TERMINATED"
                    and run.get("state", {}).get("result_state") in ["FAILED", "TIMEDOUT", "CANCELED"]
                ]

            return runs

        except requests.exceptions.RequestException as e:
            print(f"Error retrieving job runs: {e}")
            return []

    def get_run_details(self, run_id: int) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a specific run.

        Args:
            run_id: Run ID

        Returns:
            Run details dictionary or None if error
        """
        url = f"{self.workspace_url}/api/2.1/jobs/runs/get"
        params = {"run_id": run_id}

        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            print(f"Error retrieving run details: {e}")
            return None

    def get_run_output(self, run_id: int) -> Optional[Dict[str, Any]]:
        """
        Get the output of a specific run.

        Args:
            run_id: Run ID

        Returns:
            Run output dictionary or None if error
        """
        url = f"{self.workspace_url}/api/2.1/jobs/runs/get-output"
        params = {"run_id": run_id}

        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            print(f"Error retrieving run output: {e}")
            return None

    def get_cluster_logs(
        self,
        cluster_id: str,
        log_type: str = "driver",
        max_lines: int = 5000
    ) -> Optional[str]:
        """
        Get cluster logs for debugging.

        Args:
            cluster_id: Cluster ID
            log_type: Type of log (driver, executor, eventlog)
            max_lines: Maximum number of log lines to retrieve

        Returns:
            Log content as string or None if error
        """
        # Note: This is a simplified version. In production, you'd use the
        # DBFS API to read log files from the cluster's log directory
        url = f"{self.workspace_url}/api/2.0/clusters/events"
        params = {
            "cluster_id": cluster_id,
            "order": "DESC",
            "limit": 500
        }

        try:
            response = self.session.post(url, json=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            # Extract and format events
            events = data.get("events", [])
            log_lines = []

            for event in events[:max_lines]:
                event_type = event.get("type", "UNKNOWN")
                timestamp = event.get("timestamp", 0)
                details = event.get("details", {})

                log_lines.append(
                    f"[{datetime.fromtimestamp(timestamp/1000)}] {event_type}: {json.dumps(details)}"
                )

            return "\n".join(log_lines)

        except requests.exceptions.RequestException as e:
            print(f"Error retrieving cluster logs: {e}")
            return None

    def get_job_info(self, job_id: int) -> Optional[Dict[str, Any]]:
        """
        Get job configuration and metadata.

        Args:
            job_id: Job ID

        Returns:
            Job information dictionary or None if error
        """
        url = f"{self.workspace_url}/api/2.1/jobs/get"
        params = {"job_id": job_id}

        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            print(f"Error retrieving job info: {e}")
            return None

    def extract_error_info(self, run_details: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract error information from run details.

        Args:
            run_details: Run details from get_run_details()

        Returns:
            Dictionary with structured error information
        """
        state = run_details.get("state", {})
        error_info = {
            "run_id": run_details.get("run_id"),
            "job_id": run_details.get("job_id"),
            "run_name": run_details.get("run_name"),
            "start_time": datetime.fromtimestamp(run_details.get("start_time", 0) / 1000),
            "end_time": datetime.fromtimestamp(run_details.get("end_time", 0) / 1000) if run_details.get("end_time") else None,
            "result_state": state.get("result_state"),
            "state_message": state.get("state_message", ""),
            "cluster_id": run_details.get("cluster_instance", {}).get("cluster_id"),
            "tasks": []
        }

        # Extract task-level errors
        tasks = run_details.get("tasks", [])
        for task in tasks:
            task_state = task.get("state", {})
            if task_state.get("result_state") in ["FAILED", "TIMEDOUT"]:
                error_info["tasks"].append({
                    "task_key": task.get("task_key"),
                    "result_state": task_state.get("result_state"),
                    "state_message": task_state.get("state_message", ""),
                    "error_message": task.get("run_output", {}).get("error", ""),
                    "error_trace": task.get("run_output", {}).get("error_trace", "")
                })

        return error_info

    def get_failed_runs_summary(
        self,
        job_ids: List[int],
        lookback_hours: int = 24
    ) -> List[Dict[str, Any]]:
        """
        Get a summary of all failed runs across multiple jobs.

        Args:
            job_ids: List of job IDs to check
            lookback_hours: How far back to look

        Returns:
            List of failed run summaries
        """
        failed_runs = []

        for job_id in job_ids:
            runs = self.get_job_runs(
                job_id=job_id,
                lookback_hours=lookback_hours,
                only_failed=True
            )

            for run in runs:
                run_id = run.get("run_id")
                details = self.get_run_details(run_id)

                if details:
                    error_info = self.extract_error_info(details)
                    failed_runs.append(error_info)

        return failed_runs

    def format_error_for_llm(self, error_info: Dict[str, Any]) -> str:
        """
        Format error information for LLM analysis.

        Args:
            error_info: Error information from extract_error_info()

        Returns:
            Formatted string suitable for LLM input
        """
        lines = [
            "# Databricks Pipeline Failure Report",
            "",
            f"**Job ID**: {error_info['job_id']}",
            f"**Run ID**: {error_info['run_id']}",
            f"**Run Name**: {error_info['run_name']}",
            f"**Start Time**: {error_info['start_time']}",
            f"**End Time**: {error_info['end_time']}",
            f"**Result State**: {error_info['result_state']}",
            f"**State Message**: {error_info['state_message']}",
            "",
            "## Error Details",
            ""
        ]

        if error_info.get("tasks"):
            lines.append("### Failed Tasks:")
            lines.append("")

            for task in error_info["tasks"]:
                lines.append(f"#### Task: {task['task_key']}")
                lines.append(f"- **Result**: {task['result_state']}")
                lines.append(f"- **Message**: {task['state_message']}")

                if task.get("error_message"):
                    lines.append(f"- **Error**: {task['error_message']}")

                if task.get("error_trace"):
                    lines.append("- **Stack Trace**:")
                    lines.append("```")
                    lines.append(task['error_trace'])
                    lines.append("```")

                lines.append("")

        return "\n".join(lines)
