"""
Pipeline monitoring orchestrator.
Handles the workflow of checking pipelines, debugging failures, and saving results.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime


class PipelineMonitorOrchestrator:
    """
    Orchestrates the pipeline monitoring and debugging workflow.
    """

    def __init__(
        self,
        monitor,
        debugger,
        saver,
        config: Dict[str, Any]
    ):
        """
        Initialize the orchestrator.

        Args:
            monitor: DatabricksMonitor instance
            debugger: LLMDebugger instance
            saver: SolutionSaver instance
            config: Configuration dictionary
        """
        self.monitor = monitor
        self.debugger = debugger
        self.saver = saver
        self.config = config

    def check_and_debug_pipeline(self, pipeline_config: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
        """
        Check a single pipeline for failures and debug if found.

        Args:
            pipeline_config: Pipeline configuration from YAML

        Returns:
            List of debugging results or None if no failures
        """
        job_id = pipeline_config["job_id"]
        job_name = pipeline_config["name"]
        priority = pipeline_config.get("priority", "medium")
        debug_config = pipeline_config.get("debug_config", {})

        print(f"\n{'=' * 80}")
        print(f"🔍 Checking pipeline: {job_name} (Job ID: {job_id})")
        print(f"   Priority: {priority}")
        print(f"{'=' * 80}\n")

        # Get failed runs
        lookback_hours = self.config["monitoring"]["lookback_hours"]
        failed_runs = self.monitor.get_job_runs(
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
        max_runs = self.config["monitoring"]["max_runs_per_check"]

        # Debug each failed run
        for i, run in enumerate(failed_runs[:max_runs], 1):
            run_id = run["run_id"]
            print(f"\n--- Debugging Run {i}/{min(len(failed_runs), max_runs)} (Run ID: {run_id}) ---")

            try:
                result = self._debug_single_run(
                    run_id=run_id,
                    job_id=job_id,
                    job_name=job_name,
                    debug_config=debug_config,
                    lookback_hours=lookback_hours
                )

                if result:
                    results.append(result)

            except Exception as e:
                print(f"❌ Error debugging run {run_id}: {e}")
                import traceback
                traceback.print_exc()

        return results if results else None

    def _debug_single_run(
        self,
        run_id: int,
        job_id: int,
        job_name: str,
        debug_config: Dict[str, Any],
        lookback_hours: int
    ) -> Optional[Dict[str, Any]]:
        """
        Debug a single failed run.

        Args:
            run_id: Run ID to debug
            job_id: Job ID
            job_name: Job name
            debug_config: Debug configuration
            lookback_hours: Lookback period for historical runs

        Returns:
            Debugging result dictionary or None if failed
        """
        # Get detailed run information
        run_details = self.monitor.get_run_details(run_id)
        if not run_details:
            print(f"❌ Could not retrieve details for run {run_id}")
            return None

        # Extract error information
        error_info = self.monitor.extract_error_info(run_details)
        error_report = self.monitor.format_error_for_llm(error_info)

        # Get job info
        job_info = self.monitor.get_job_info(job_id)

        # Get historical context if enabled
        historical_context = None
        if debug_config.get("analyze_historical_runs", 0) > 0:
            historical_runs = self.monitor.get_job_runs(
                job_id=job_id,
                lookback_hours=lookback_hours * 7,  # Look back further
                only_failed=False,
                limit=debug_config["analyze_historical_runs"]
            )
            historical_context = f"Recent runs: {len(historical_runs)} in the past week"

        # Debug with LLM
        result = self.debugger.debug_pipeline(
            error_report=error_report,
            job_info=job_info,
            historical_context=historical_context
        )

        # Save solution
        solution_path = self.saver.save_debug_result(
            result=result,
            run_id=run_id,
            job_id=job_id,
            job_name=job_name
        )

        print(f"✓ Debugging complete for run {run_id}")

        return {
            "run_id": run_id,
            "job_id": job_id,
            "job_name": job_name,
            "solution_path": solution_path,
            "result": result
        }

    def monitor_all_pipelines(self) -> List[Dict[str, Any]]:
        """
        Monitor all configured pipelines for failures.

        Returns:
            List of all debugging results
        """
        print(f"\n{'=' * 80}")
        print(f"Pipeline Monitoring - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'=' * 80}\n")

        all_results = []

        # Sort pipelines by priority (high -> medium -> low)
        priority_order = {"high": 0, "medium": 1, "low": 2}
        sorted_pipelines = sorted(
            self.config["pipelines"],
            key=lambda p: priority_order.get(p.get("priority", "medium"), 1)
        )

        for pipeline in sorted_pipelines:
            try:
                results = self.check_and_debug_pipeline(pipeline)
                if results:
                    all_results.extend(results)
            except Exception as e:
                print(f"❌ Error checking pipeline {pipeline['name']}: {e}")
                import traceback
                traceback.print_exc()

        print(f"\n{'=' * 80}")
        print(f"Monitoring Complete")
        print(f"{'=' * 80}\n")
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

    def debug_specific_run(
        self,
        run_id: int,
        job_id: int,
        job_name: str = None
    ) -> Optional[Dict[str, Any]]:
        """
        Debug a specific run manually (useful for testing).

        Args:
            run_id: Run ID to debug
            job_id: Job ID
            job_name: Optional job name

        Returns:
            Debugging result dictionary or None if failed
        """
        print(f"\n{'=' * 80}")
        print(f"Manual Debugging: Run {run_id} (Job {job_id})")
        print(f"{'=' * 80}\n")

        if not job_name:
            job_name = f"Job_{job_id}"

        # Use default debug config
        debug_config = {
            "max_log_lines": 5000,
            "include_cluster_metrics": True,
            "analyze_historical_runs": 5
        }

        result = self._debug_single_run(
            run_id=run_id,
            job_id=job_id,
            job_name=job_name,
            debug_config=debug_config,
            lookback_hours=24
        )

        if result:
            print(f"\n✓ Solution saved to: {result['solution_path']}")

        return result
