"""
Simplified Databricks monitoring client for notebook usage.
This module provides lightweight methods to monitor job runs and retrieve failure information.

When running in a Databricks notebook, authentication is handled automatically through
the notebook context - no tokens needed!
"""

import os
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.jobs import RunResultState


class DatabricksMonitor:
    """
    Lightweight Databricks monitoring client for use in notebooks.
    Monitors job runs and retrieves failure information.

    When running in a Databricks notebook, no authentication credentials are needed.
    The Databricks SDK automatically uses the notebook's context.
    """

    def __init__(self, workspace_url: str = None, token: str = None):
        """
        Initialize the Databricks monitor.

        Args:
            workspace_url: Databricks workspace URL (optional when running in notebook)
            token: Databricks personal access token (optional when running in notebook)

        Note:
            When running in a Databricks notebook, both parameters can be omitted.
            The SDK will automatically use the notebook's authentication context.
        """
        # Initialize Databricks SDK client
        # When running in a notebook, WorkspaceClient() with no args uses notebook context
        if workspace_url and token:
            # Explicit credentials provided (for testing outside notebook)
            self.client = WorkspaceClient(host=workspace_url, token=token)
            self.workspace_url = workspace_url.rstrip("/")
        elif workspace_url or token:
            # Partial credentials - use what's provided plus environment
            self.client = WorkspaceClient(
                host=workspace_url or os.getenv("DATABRICKS_WORKSPACE_URL"),
                token=token or os.getenv("DATABRICKS_TOKEN")
            )
            self.workspace_url = (workspace_url or os.getenv("DATABRICKS_WORKSPACE_URL", "")).rstrip("/")
        else:
            # No credentials - use notebook context (implicit auth)
            self.client = WorkspaceClient()
            self.workspace_url = os.getenv("DATABRICKS_WORKSPACE_URL", "").rstrip("/")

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
        try:
            # Calculate start time
            start_time_ms = int((datetime.now() - timedelta(hours=lookback_hours)).timestamp() * 1000)

            # Get runs using SDK
            runs_iter = self.client.jobs.list_runs(
                job_id=job_id,
                limit=limit,
                start_time_from=start_time_ms
            )

            runs = []
            for run in runs_iter:
                run_dict = {
                    "run_id": run.run_id,
                    "run_name": run.run_name,
                    "job_id": run.job_id,
                    "start_time": run.start_time,
                    "end_time": run.end_time,
                    "state": {
                        "life_cycle_state": run.state.life_cycle_state.value if run.state else None,
                        "result_state": run.state.result_state.value if run.state and run.state.result_state else None,
                        "state_message": run.state.state_message if run.state else None
                    },
                    "cluster_instance": {
                        "cluster_id": run.cluster_instance.cluster_id if run.cluster_instance else None
                    } if run.cluster_instance else {},
                    "tasks": []
                }

                # Add task information if available
                if hasattr(run, 'tasks') and run.tasks:
                    for task in run.tasks:
                        run_dict["tasks"].append({
                            "task_key": task.task_key if hasattr(task, 'task_key') else None,
                            "state": {
                                "result_state": task.state.result_state.value if task.state and task.state.result_state else None,
                                "state_message": task.state.state_message if task.state else None
                            } if hasattr(task, 'state') and task.state else {}
                        })

                # Filter for failed runs if requested
                if only_failed:
                    if (run_dict["state"]["life_cycle_state"] == "TERMINATED" and
                        run_dict["state"]["result_state"] in ["FAILED", "TIMEDOUT", "CANCELED"]):
                        runs.append(run_dict)
                else:
                    runs.append(run_dict)

            return runs

        except Exception as e:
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
        try:
            run = self.client.jobs.get_run(run_id=run_id)

            run_dict = {
                "run_id": run.run_id,
                "run_name": run.run_name,
                "job_id": run.job_id,
                "start_time": run.start_time,
                "end_time": run.end_time,
                "state": {
                    "life_cycle_state": run.state.life_cycle_state.value if run.state else None,
                    "result_state": run.state.result_state.value if run.state and run.state.result_state else None,
                    "state_message": run.state.state_message if run.state else None
                },
                "cluster_instance": {
                    "cluster_id": run.cluster_instance.cluster_id if run.cluster_instance else None
                } if run.cluster_instance else {},
                "tasks": []
            }

            # Add task information if available
            if hasattr(run, 'tasks') and run.tasks:
                for task in run.tasks:
                    task_dict = {
                        "task_key": task.task_key if hasattr(task, 'task_key') else None,
                        "state": {
                            "result_state": task.state.result_state.value if task.state and task.state.result_state else None,
                            "state_message": task.state.state_message if task.state else None
                        } if hasattr(task, 'state') and task.state else {},
                        "run_output": {}
                    }

                    # Try to get task run output
                    if hasattr(task, 'run_id'):
                        try:
                            output = self.client.jobs.get_run_output(run_id=task.run_id)
                            if output:
                                task_dict["run_output"] = {
                                    "error": output.error if hasattr(output, 'error') else None,
                                    "error_trace": output.error_trace if hasattr(output, 'error_trace') else None
                                }
                        except:
                            pass  # Task output may not be available

                    run_dict["tasks"].append(task_dict)

            return run_dict

        except Exception as e:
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
        try:
            output = self.client.jobs.get_run_output(run_id=run_id)

            output_dict = {
                "run_id": run_id,
                "logs": output.logs if hasattr(output, 'logs') else None,
                "logs_truncated": output.logs_truncated if hasattr(output, 'logs_truncated') else False,
                "error": output.error if hasattr(output, 'error') else None,
                "error_trace": output.error_trace if hasattr(output, 'error_trace') else None,
                "metadata": {
                    "notebook_output": output.notebook_output.as_dict() if hasattr(output, 'notebook_output') and output.notebook_output else None
                }
            }

            return output_dict

        except Exception as e:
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
        try:
            # Get cluster events using SDK
            events = self.client.clusters.events(
                cluster_id=cluster_id,
                order="DESC",
                limit=min(500, max_lines)
            )

            # Extract and format events
            log_lines = []
            for event in events.events[:max_lines]:
                event_type = event.type.value if event.type else "UNKNOWN"
                timestamp = event.timestamp
                details = event.details if hasattr(event, 'details') else {}

                log_lines.append(
                    f"[{datetime.fromtimestamp(timestamp/1000) if timestamp else 'N/A'}] {event_type}: {details}"
                )

            return "\n".join(log_lines)

        except Exception as e:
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
        try:
            job = self.client.jobs.get(job_id=job_id)

            job_dict = {
                "job_id": job.job_id,
                "settings": {
                    "name": job.settings.name if job.settings else None,
                    "description": job.settings.description if job.settings and hasattr(job.settings, 'description') else None,
                    "timeout_seconds": job.settings.timeout_seconds if job.settings and hasattr(job.settings, 'timeout_seconds') else None,
                    "max_concurrent_runs": job.settings.max_concurrent_runs if job.settings and hasattr(job.settings, 'max_concurrent_runs') else None
                } if job.settings else {},
                "created_time": job.created_time if hasattr(job, 'created_time') else None,
                "creator_user_name": job.creator_user_name if hasattr(job, 'creator_user_name') else None
            }

            return job_dict

        except Exception as e:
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
