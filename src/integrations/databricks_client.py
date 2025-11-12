"""
Databricks Client for accessing pipeline logs and metrics
"""

import os
from typing import List, Dict, Optional
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.jobs import Run, RunResultState
from dotenv import load_dotenv
import logging

load_dotenv()

logger = logging.getLogger(__name__)


class DatabricksClient:
    """Client for interacting with Databricks API"""

    def __init__(self):
        """Initialize Databricks client"""
        self.workspace_url = os.getenv("DATABRICKS_WORKSPACE_URL")
        self.token = os.getenv("DATABRICKS_TOKEN")

        if not all([self.workspace_url, self.token]):
            raise ValueError(
                "Missing Databricks credentials. Required: DATABRICKS_WORKSPACE_URL, DATABRICKS_TOKEN"
            )

        # Initialize Databricks SDK client
        self.client = WorkspaceClient(
            host=self.workspace_url,
            token=self.token
        )

        logger.info(f"Connected to Databricks: {self.workspace_url}")

    def search_jobs_by_name(self, name_pattern: str) -> List[Dict]:
        """
        Search for jobs by name pattern.

        Args:
            name_pattern: Pattern to match job names (case-insensitive)

        Returns:
            List of matching jobs
        """
        try:
            all_jobs = self.client.jobs.list()

            matching_jobs = []
            for job in all_jobs:
                if name_pattern.lower() in job.settings.name.lower():
                    matching_jobs.append({
                        "job_id": job.job_id,
                        "job_name": job.settings.name,
                        "created_time": job.created_time,
                        "creator_user_name": job.creator_user_name
                    })

            logger.info(f"Found {len(matching_jobs)} jobs matching '{name_pattern}'")
            return matching_jobs

        except Exception as e:
            logger.error(f"Error searching jobs: {e}")
            raise

    def get_job_runs(
        self,
        job_id: int,
        limit: int = 10,
        status_filter: Optional[str] = None
    ) -> List[Dict]:
        """
        Get recent runs for a job.

        Args:
            job_id: Databricks job ID
            limit: Maximum number of runs to return
            status_filter: Filter by status (e.g., "FAILED", "SUCCESS")

        Returns:
            List of job runs
        """
        try:
            runs = list(self.client.jobs.list_runs(
                job_id=job_id,
                limit=limit
            ))

            formatted_runs = []
            for run in runs:
                run_dict = {
                    "run_id": run.run_id,
                    "run_name": run.run_name,
                    "job_id": run.job_id,
                    "start_time": run.start_time,
                    "end_time": run.end_time,
                    "state": run.state.life_cycle_state.value if run.state else None,
                    "result_state": run.state.result_state.value if run.state and run.state.result_state else None,
                    "state_message": run.state.state_message if run.state else None
                }

                # Filter by status if specified
                if status_filter:
                    if run_dict["result_state"] == status_filter:
                        formatted_runs.append(run_dict)
                else:
                    formatted_runs.append(run_dict)

            logger.info(f"Retrieved {len(formatted_runs)} runs for job {job_id}")
            return formatted_runs

        except Exception as e:
            logger.error(f"Error getting job runs: {e}")
            raise

    def get_run_output(self, run_id: int) -> Dict:
        """
        Get output and logs from a job run.

        Args:
            run_id: Run ID

        Returns:
            Dictionary with run output and logs
        """
        try:
            run_output = self.client.jobs.get_run_output(run_id=run_id)

            output_dict = {
                "run_id": run_id,
                "logs": run_output.logs if hasattr(run_output, 'logs') else None,
                "logs_truncated": run_output.logs_truncated if hasattr(run_output, 'logs_truncated') else False,
                "error": run_output.error if hasattr(run_output, 'error') else None,
                "error_trace": run_output.error_trace if hasattr(run_output, 'error_trace') else None,
                "metadata": {
                    "notebook_output": run_output.notebook_output.as_dict() if hasattr(run_output, 'notebook_output') and run_output.notebook_output else None
                }
            }

            logger.info(f"Retrieved output for run {run_id}")
            return output_dict

        except Exception as e:
            logger.error(f"Error getting run output: {e}")
            raise

    def get_cluster_info(self, cluster_id: str) -> Dict:
        """
        Get cluster information.

        Args:
            cluster_id: Cluster ID

        Returns:
            Cluster information dictionary
        """
        try:
            cluster = self.client.clusters.get(cluster_id=cluster_id)

            cluster_info = {
                "cluster_id": cluster.cluster_id,
                "cluster_name": cluster.cluster_name,
                "state": cluster.state.value if cluster.state else None,
                "spark_version": cluster.spark_version,
                "node_type_id": cluster.node_type_id,
                "driver_node_type_id": cluster.driver_node_type_id,
                "num_workers": cluster.num_workers
            }

            logger.info(f"Retrieved cluster info: {cluster_id}")
            return cluster_info

        except Exception as e:
            logger.error(f"Error getting cluster info: {e}")
            raise

    def find_failed_runs(
        self,
        job_name_pattern: Optional[str] = None,
        lookback_hours: int = 24,
        limit: int = 50
    ) -> List[Dict]:
        """
        Find recent failed job runs.

        Args:
            job_name_pattern: Optional pattern to filter job names
            lookback_hours: Hours to look back
            limit: Maximum runs to check

        Returns:
            List of failed runs with details
        """
        try:
            failed_runs = []

            # Get all recent runs
            all_runs = list(self.client.jobs.list_runs(
                limit=limit
            ))

            for run in all_runs:
                # Check if failed
                if run.state and run.state.result_state == RunResultState.FAILED:
                    run_info = {
                        "run_id": run.run_id,
                        "run_name": run.run_name,
                        "job_id": run.job_id,
                        "start_time": run.start_time,
                        "end_time": run.end_time,
                        "state_message": run.state.state_message if run.state else None,
                        "execution_duration": run.execution_duration
                    }

                    # Filter by job name if pattern provided
                    if job_name_pattern:
                        if job_name_pattern.lower() in (run.run_name or "").lower():
                            failed_runs.append(run_info)
                    else:
                        failed_runs.append(run_info)

            logger.info(f"Found {len(failed_runs)} failed runs")
            return failed_runs

        except Exception as e:
            logger.error(f"Error finding failed runs: {e}")
            raise


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    client = DatabricksClient()

    # Search for jobs
    print("\n🔍 Searching for jobs...")
    jobs = client.search_jobs_by_name("pipeline")

    if jobs:
        print(f"\nFound {len(jobs)} jobs:")
        for job in jobs[:5]:
            print(f"  - {job['job_id']}: {job['job_name']}")

    # Find failed runs
    print("\n❌ Finding failed runs...")
    failed_runs = client.find_failed_runs(limit=10)

    if failed_runs:
        print(f"\nFound {len(failed_runs)} failed runs:")
        for run in failed_runs[:5]:
            print(f"  - Run {run['run_id']}: {run['run_name']}")
            print(f"    Error: {run['state_message']}")
