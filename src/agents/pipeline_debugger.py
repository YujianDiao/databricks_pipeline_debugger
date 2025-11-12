"""
Pipeline Debugger Agent - Agent 2

Accesses Databricks pipelines, retrieves logs, and performs root cause analysis.
"""

from typing import Dict, Any, List, Optional
import logging
import re
from src.agents.base_agent import LLMAgent
from src.integrations.databricks_client import DatabricksClient

logger = logging.getLogger(__name__)


class PipelineDebuggerAgent(LLMAgent):
    """
    Agent that debugs Databricks pipeline failures.

    Responsibilities:
    1. Identify the failing pipeline from context
    2. Retrieve pipeline logs and run information
    3. Parse logs for errors and warnings
    4. Use LLM to analyze errors and determine root cause
    5. Provide structured root cause analysis
    """

    def __init__(
        self,
        llm_client,
        databricks_client: DatabricksClient,
        config: Dict = None
    ):
        """
        Initialize Pipeline Debugger Agent.

        Args:
            llm_client: LLM client instance
            databricks_client: Databricks client instance
            config: Agent configuration
        """
        super().__init__(
            name="PipelineDebuggerAgent",
            llm_client=llm_client,
            config=config
        )

        self.databricks_client = databricks_client
        self.max_log_lines = self.get_config("max_log_lines", 1000)

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute pipeline debugging.

        Args:
            input_data: Output from ContextAnalyzerAgent containing:
                - ticket_summary
                - debugging_guidance
                - llm_analysis

        Returns:
            Dictionary with:
            - pipeline_info: Pipeline and run details
            - error_details: Extracted error information
            - log_analysis: Parsed log excerpts
            - root_cause_analysis: LLM's root cause determination
            - recommendations: Fix recommendations
        """
        logger.info("Starting pipeline debugging")

        # Step 1: Identify the pipeline
        pipeline_info = self._identify_pipeline(input_data)

        if not pipeline_info:
            logger.warning("Could not identify pipeline, returning placeholder")
            return self._generate_placeholder_response(input_data)

        # Step 2: Retrieve logs
        logs_data = self._retrieve_logs(pipeline_info)

        # Step 3: Parse logs for errors
        error_details = self._parse_errors(logs_data)

        # Step 4: Analyze with LLM
        root_cause = self._analyze_root_cause(
            context=input_data,
            pipeline_info=pipeline_info,
            error_details=error_details,
            logs=logs_data
        )

        # Step 5: Generate recommendations
        recommendations = self._generate_recommendations(root_cause)

        # Build output
        output = {
            "pipeline_info": pipeline_info,
            "error_details": error_details,
            "log_analysis": {
                "log_length": len(logs_data.get("logs", "") or ""),
                "relevant_excerpts": self._extract_relevant_excerpts(logs_data.get("logs", "")),
                "error_count": error_details.get("error_count", 0),
                "warning_count": error_details.get("warning_count", 0)
            },
            "root_cause_analysis": root_cause,
            "recommendations": recommendations
        }

        logger.info("Pipeline debugging complete")

        return output

    def _identify_pipeline(self, context: Dict[str, Any]) -> Optional[Dict]:
        """
        Identify the failing pipeline from context.

        Args:
            context: Context from previous agent

        Returns:
            Pipeline information or None
        """
        # Check if job ID was provided in custom fields
        guidance = context.get("debugging_guidance", {})
        job_id = guidance.get("databricks_job_id")

        if job_id:
            logger.info(f"Using job ID from ticket: {job_id}")
            # Get recent runs for this job
            runs = self.databricks_client.get_job_runs(job_id=int(job_id), limit=5)

            # Find most recent failed run
            failed_runs = [r for r in runs if r["result_state"] == "FAILED"]

            if failed_runs:
                run = failed_runs[0]
                return {
                    "job_id": job_id,
                    "job_name": run["run_name"],
                    "run_id": run["run_id"],
                    "start_time": run["start_time"],
                    "end_time": run["end_time"],
                    "state_message": run["state_message"]
                }

        # Try to find by searching job names
        expected_components = context.get("llm_analysis", {}).get("likely_components", [])

        for component in expected_components:
            jobs = self.databricks_client.search_jobs_by_name(component)

            if jobs:
                job = jobs[0]
                runs = self.databricks_client.get_job_runs(job_id=job["job_id"], limit=5)
                failed_runs = [r for r in runs if r["result_state"] == "FAILED"]

                if failed_runs:
                    run = failed_runs[0]
                    logger.info(f"Found failing pipeline: {job['job_name']}")
                    return {
                        "job_id": job["job_id"],
                        "job_name": job["job_name"],
                        "run_id": run["run_id"],
                        "start_time": run["start_time"],
                        "end_time": run["end_time"],
                        "state_message": run["state_message"]
                    }

        logger.warning("Could not identify specific pipeline")
        return None

    def _retrieve_logs(self, pipeline_info: Dict) -> Dict:
        """
        Retrieve logs from the pipeline run.

        Args:
            pipeline_info: Pipeline information

        Returns:
            Logs and output data
        """
        try:
            run_output = self.databricks_client.get_run_output(
                run_id=pipeline_info["run_id"]
            )

            logger.info(f"Retrieved logs for run {pipeline_info['run_id']}")
            return run_output

        except Exception as e:
            logger.error(f"Error retrieving logs: {e}")
            return {
                "logs": None,
                "error": str(e)
            }

    def _parse_errors(self, logs_data: Dict) -> Dict:
        """
        Parse logs to extract error information.

        Args:
            logs_data: Logs from Databricks

        Returns:
            Extracted error details
        """
        logs = logs_data.get("logs", "")
        error_trace = logs_data.get("error_trace", "")

        if not logs and not error_trace:
            return {
                "has_errors": False,
                "error_message": "No logs available"
            }

        # Extract error patterns
        error_lines = []
        warning_lines = []

        if logs:
            for line in logs.split("\n"):
                if re.search(r"\bERROR\b", line, re.IGNORECASE):
                    error_lines.append(line.strip())
                elif re.search(r"\bWARN", line, re.IGNORECASE):
                    warning_lines.append(line.strip())

        # Extract exception information
        exception_match = re.search(
            r"(Exception|Error):\s*(.+?)(?:\n|$)",
            logs or error_trace or "",
            re.IGNORECASE
        )

        error_message = None
        if exception_match:
            error_message = exception_match.group(0).strip()

        return {
            "has_errors": bool(error_lines or error_trace),
            "error_message": error_message or logs_data.get("error"),
            "error_trace": error_trace[:1000] if error_trace else None,
            "error_lines": error_lines[:10],  # First 10 error lines
            "warning_lines": warning_lines[:5],  # First 5 warnings
            "error_count": len(error_lines),
            "warning_count": len(warning_lines)
        }

    def _extract_relevant_excerpts(self, logs: str, max_excerpts: int = 5) -> List[str]:
        """
        Extract relevant log excerpts around errors.

        Args:
            logs: Full logs
            max_excerpts: Maximum number of excerpts

        Returns:
            List of log excerpts
        """
        if not logs:
            return []

        excerpts = []
        lines = logs.split("\n")

        for i, line in enumerate(lines):
            if re.search(r"\b(ERROR|Exception|Failed)\b", line, re.IGNORECASE):
                # Get context: 3 lines before and after
                start = max(0, i - 3)
                end = min(len(lines), i + 4)

                excerpt = "\n".join(lines[start:end])
                excerpts.append(excerpt)

                if len(excerpts) >= max_excerpts:
                    break

        return excerpts

    def _analyze_root_cause(
        self,
        context: Dict,
        pipeline_info: Dict,
        error_details: Dict,
        logs: Dict
    ) -> Dict:
        """
        Use LLM to determine root cause.

        Args:
            context: Context from previous agent
            pipeline_info: Pipeline information
            error_details: Extracted error details
            logs: Log data

        Returns:
            Root cause analysis
        """
        user_prompt = f"""
Analyze this Databricks pipeline failure and determine the root cause:

TICKET CONTEXT:
{context.get('llm_analysis', {}).get('problem_summary', 'N/A')}

PIPELINE INFORMATION:
Job: {pipeline_info.get('job_name', 'Unknown')}
Run ID: {pipeline_info.get('run_id', 'Unknown')}
State: {pipeline_info.get('state_message', 'Unknown')}

ERROR DETAILS:
{error_details.get('error_message', 'No error message')}

ERROR TRACE:
{error_details.get('error_trace', 'No trace available')[:1500]}

RELEVANT LOG EXCERPTS:
{chr(10).join(error_details.get('error_lines', ['No error lines'])[:5])}

Your task:
1. Identify the PRIMARY root cause of the failure
2. Explain WHY this error occurred (not just what happened)
3. Identify the specific code location or component causing the issue
4. List any contributing factors (configuration, data, dependencies)
5. Assess the severity and impact

Provide your analysis in JSON format:
{{
    "primary_cause": "...",
    "explanation": "...",
    "affected_code": {{
        "component": "...",
        "location": "...",
        "function": "..."
    }},
    "contributing_factors": ["factor1", "factor2"],
    "severity": "high|medium|low",
    "impact": "...",
    "llm_reasoning": "..."
}}
"""

        system_prompt = """You are an expert Databricks and PySpark debugger.
You excel at analyzing error messages, stack traces, and logs to identify root causes.
Focus on the underlying reason for failures, not just the symptoms."""

        analysis = self.generate_structured(
            user_prompt=user_prompt,
            system_prompt=system_prompt
        )

        return analysis

    def _generate_recommendations(self, root_cause: Dict) -> Dict:
        """
        Generate fix recommendations.

        Args:
            root_cause: Root cause analysis

        Returns:
            Recommendations dictionary
        """
        return {
            "immediate_fix": root_cause.get("primary_cause", "See root cause analysis"),
            "long_term_fix": "Implement comprehensive error handling and validation",
            "testing_suggestions": [
                "Test with sample data that triggered the error",
                "Add unit tests for the affected component",
                "Validate data schema before processing"
            ],
            "monitoring_recommendations": [
                "Add alerts for this error pattern",
                "Monitor data quality metrics",
                "Track pipeline execution time"
            ]
        }

    def _generate_placeholder_response(self, context: Dict) -> Dict:
        """
        Generate placeholder response when pipeline cannot be identified.

        Args:
            context: Context from previous agent

        Returns:
            Placeholder response
        """
        return {
            "pipeline_info": {
                "status": "NOT_FOUND",
                "message": "Could not identify specific pipeline from ticket information"
            },
            "error_details": {
                "has_errors": False,
                "note": "Pipeline identification failed"
            },
            "log_analysis": {
                "note": "No logs available - pipeline not found"
            },
            "root_cause_analysis": {
                "primary_cause": "Pipeline identification required",
                "explanation": "Could not locate the failing pipeline in Databricks workspace",
                "recommendation": "Please provide job ID or more specific pipeline name in Jira ticket"
            },
            "recommendations": {
                "immediate_fix": "Manually identify the failing pipeline",
                "note": "Add custom field 'pipeline_job_id' to Jira ticket for automated debugging"
            }
        }

    def _get_system_prompt(self) -> str:
        """Get system prompt for this agent."""
        return """You are an expert Databricks pipeline debugger.
You analyze logs, errors, and stack traces to identify root causes of failures."""


# Example usage
if __name__ == "__main__":
    import os
    from dotenv import load_dotenv
    from src.integrations.llm_client import LLMClient

    logging.basicConfig(level=logging.INFO)
    load_dotenv()

    # Initialize clients
    llm_client = LLMClient()
    databricks_client = DatabricksClient()

    # Initialize agent
    agent = PipelineDebuggerAgent(
        llm_client=llm_client,
        databricks_client=databricks_client
    )

    # Test with context from previous agent
    mock_context = {
        "ticket_summary": {
            "ticket_id": "PROJ-123",
            "title": "Pipeline failing"
        },
        "llm_analysis": {
            "problem_summary": "Data validation failure",
            "likely_components": ["data_ingestion"]
        },
        "debugging_guidance": {
            "databricks_job_id": "12345"  # Replace with real job ID
        }
    }

    try:
        result = agent.safe_execute(mock_context)

        print("\n" + "="*60)
        print("PIPELINE DEBUGGING RESULT")
        print("="*60)

        print(f"\n📊 Pipeline: {result['pipeline_info'].get('job_name', 'N/A')}")
        print(f"Run ID: {result['pipeline_info'].get('run_id', 'N/A')}")

        print(f"\n🔍 Root Cause:")
        print(f"{result['root_cause_analysis'].get('primary_cause', 'N/A')}")

    except Exception as e:
        print(f"\n❌ Error: {e}")
