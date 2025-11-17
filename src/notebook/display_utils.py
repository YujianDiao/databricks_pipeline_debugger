"""
Display and reporting utilities for Databricks notebooks.
Handles formatting and visualization of debugging results.
"""

from typing import List, Dict, Any
import pandas as pd


class ResultsDisplay:
    """
    Utilities for displaying debugging results in notebooks.
    """

    @staticmethod
    def create_summary_dataframe(results: List[Dict[str, Any]]) -> pd.DataFrame:
        """
        Create a pandas DataFrame summarizing debugging results.

        Args:
            results: List of debugging result dictionaries

        Returns:
            DataFrame with summary information
        """
        if not results:
            return pd.DataFrame()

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

        return pd.DataFrame(summary_data)

    @staticmethod
    def print_detailed_result(result: Dict[str, Any]):
        """
        Print detailed information about a single debugging result.

        Args:
            result: Debugging result dictionary
        """
        print("=" * 80)
        print("DETAILED SOLUTION")
        print("=" * 80)

        # Display analysis
        analysis = result["result"]["analysis"]
        print("\n## Root Cause Analysis\n")
        print(f"Root Cause: {analysis.get('root_cause')}")
        print(f"Category: {analysis.get('category')}")
        print(f"Severity: {analysis.get('severity')}")
        print(f"\nAnalysis:\n{analysis.get('analysis')}")

        print("\nRecommendations:")
        for i, rec in enumerate(analysis.get('recommendations', []), 1):
            print(f"{i}. {rec}")

        # Display solution
        solution = result["result"]["solution"]
        print("\n## Solution\n")
        print(f"Type: {solution.get('solution_type')}")
        print(f"Summary: {solution.get('summary')}")

        print("\nImplementation Steps:")
        for i, step in enumerate(solution.get('implementation_steps', []), 1):
            print(f"{i}. {step}")

        # Display generated files
        files = solution.get('files', [])
        if files:
            print(f"\nGenerated Files ({len(files)}):")
            for file_info in files:
                print(f"\n### {file_info['path']}")
                print(f"Description: {file_info['description']}")
                print("\nCode Preview:")
                print("```python")
                code = file_info['content']
                print(code[:500])  # First 500 chars
                if len(code) > 500:
                    print("... (truncated, see solution folder for complete code)")
                print("```")

    @staticmethod
    def print_no_failures_message(pipeline_count: int):
        """
        Print a friendly message when no failures are detected.

        Args:
            pipeline_count: Number of pipelines monitored
        """
        print("\n" + "=" * 80)
        print("✓ ALL PIPELINES HEALTHY")
        print("=" * 80)
        print(f"\nNo failures detected in {pipeline_count} monitored pipeline(s)")
        print("All systems operational! 🎉")
        print("=" * 80 + "\n")

    @staticmethod
    def format_notification_message(results: List[Dict[str, Any]]) -> str:
        """
        Format results into a notification message.

        Args:
            results: List of debugging results

        Returns:
            Formatted notification message
        """
        if not results:
            return "No pipeline failures detected."

        message_lines = [
            f"Pipeline Debugger: {len(results)} failure(s) analyzed\n",
            "=" * 60,
            ""
        ]

        for result in results:
            analysis = result["result"]["analysis"]
            message_lines.extend([
                f"Job: {result['job_name']}",
                f"Run ID: {result['run_id']}",
                f"Root Cause: {analysis.get('root_cause', 'Unknown')}",
                f"Severity: {analysis.get('severity', 'Unknown')}",
                f"Solution: {result['solution_path']}",
                ""
            ])

        message_lines.extend([
            "=" * 60,
            f"View full solutions in the solutions folder"
        ])

        return "\n".join(message_lines)

    @staticmethod
    def create_status_widget(results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Create a status summary suitable for dashboard widgets.

        Args:
            results: List of debugging results

        Returns:
            Status dictionary with metrics
        """
        if not results:
            return {
                "status": "healthy",
                "failures_count": 0,
                "high_severity_count": 0,
                "medium_severity_count": 0,
                "low_severity_count": 0
            }

        severity_counts = {"high": 0, "medium": 0, "low": 0}

        for result in results:
            severity = result["result"]["analysis"].get("severity", "medium").lower()
            if severity in severity_counts:
                severity_counts[severity] += 1

        return {
            "status": "failures_detected",
            "failures_count": len(results),
            "high_severity_count": severity_counts["high"],
            "medium_severity_count": severity_counts["medium"],
            "low_severity_count": severity_counts["low"]
        }

    @staticmethod
    def print_solution_preview(solution_path: str, max_files: int = 3):
        """
        Print a preview of solutions in a given folder.

        Args:
            solution_path: Path to solution folder
            max_files: Maximum number of files to preview
        """
        import os
        import json

        print(f"\n{'=' * 80}")
        print(f"Solution Preview: {os.path.basename(solution_path)}")
        print(f"{'=' * 80}\n")

        # Try to read the complete result
        result_file = os.path.join(solution_path, "complete_result.json")
        if os.path.exists(result_file):
            with open(result_file, 'r') as f:
                data = json.load(f)

            print(f"Job: {data.get('job_name', 'Unknown')}")
            print(f"Run ID: {data.get('run_id', 'Unknown')}")
            print(f"Timestamp: {data.get('timestamp', 'Unknown')}")

            analysis = data.get('analysis', {})
            print(f"\nRoot Cause: {analysis.get('root_cause', 'Unknown')}")
            print(f"Severity: {analysis.get('severity', 'Unknown')}")

        # List code files
        code_dir = os.path.join(solution_path, "code")
        if os.path.exists(code_dir):
            code_files = [f for f in os.listdir(code_dir) if f.endswith('.py')]
            if code_files:
                print(f"\nGenerated Code Files ({len(code_files)}):")
                for i, filename in enumerate(code_files[:max_files], 1):
                    print(f"  {i}. {filename}")
                if len(code_files) > max_files:
                    print(f"  ... and {len(code_files) - max_files} more")

        print(f"\nFull solution at: {solution_path}")
        print(f"{'=' * 80}\n")


class NotificationHelper:
    """
    Helper for sending notifications about debugging results.
    """

    def __init__(self, config: Dict[str, Any], dbutils=None):
        """
        Initialize notification helper.

        Args:
            config: Configuration dictionary
            dbutils: Databricks utilities (optional)
        """
        self.config = config
        self.dbutils = dbutils
        self.enabled = config.get("notifications", {}).get("enabled", False)

    def send_notification(self, results: List[Dict[str, Any]]):
        """
        Send notification about debugging results.

        Args:
            results: List of debugging results
        """
        if not results or not self.enabled:
            return

        channels = self.config.get("notifications", {}).get("channels", [])

        if "email" in channels:
            self._send_email_notification(results)

        if "slack" in channels:
            self._send_slack_notification(results)

    def _send_email_notification(self, results: List[Dict[str, Any]]):
        """Send email notification (placeholder for implementation)."""
        email_config = self.config["notifications"]["email"]
        recipients = email_config.get("recipients", [])

        message = ResultsDisplay.format_notification_message(results)

        print(f"📧 Email notification prepared for {len(recipients)} recipient(s)")
        print(f"   (Email sending not implemented - integrate with your email service)")
        # Implementation depends on your email service
        # Examples: SendGrid, AWS SES, SMTP, etc.

    def _send_slack_notification(self, results: List[Dict[str, Any]]):
        """Send Slack notification (placeholder for implementation)."""
        slack_config = self.config["notifications"].get("slack", {})
        webhook_url = slack_config.get("webhook_url")

        if not webhook_url:
            print("⚠️  Slack webhook URL not configured")
            return

        message = ResultsDisplay.format_notification_message(results)

        print(f"💬 Slack notification prepared")
        print(f"   (Slack sending not implemented - integrate with webhook)")
        # Implementation: POST to webhook_url with formatted message
