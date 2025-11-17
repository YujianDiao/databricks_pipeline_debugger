"""
Solution output handler that saves debugging results and code files.
Designed for use in Databricks notebooks with DBFS support.
"""

import os
import json
from typing import Dict, Any
from datetime import datetime
from pathlib import Path


class SolutionSaver:
    """
    Saves debugging analysis and proposed solutions to organized folders.
    Supports both local filesystem and DBFS.
    """

    def __init__(self, base_path: str = "/dbfs/pipeline_debugger/solutions"):
        """
        Initialize the solution saver.

        Args:
            base_path: Base directory for saving solutions
        """
        self.base_path = base_path

        # Create base directory if it doesn't exist
        os.makedirs(self.base_path, exist_ok=True)

    def save_debug_result(
        self,
        result: Dict[str, Any],
        run_id: int,
        job_id: int,
        job_name: str = None
    ) -> str:
        """
        Save complete debugging result including analysis and solution.

        Args:
            result: Debugging result from LLMDebugger.debug_pipeline()
            run_id: Databricks run ID
            job_id: Databricks job ID
            job_name: Human-readable job name

        Returns:
            Path to the created solution folder
        """
        # Create unique folder for this debugging session
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        job_name_safe = (job_name or f"job_{job_id}").replace(" ", "_").replace("/", "_")
        folder_name = f"{job_name_safe}_run_{run_id}_{timestamp}"
        solution_path = os.path.join(self.base_path, folder_name)

        os.makedirs(solution_path, exist_ok=True)

        # Save analysis
        self._save_analysis(result.get("analysis", {}), solution_path)

        # Save solution
        solution = result.get("solution", {})
        self._save_solution_metadata(solution, solution_path)

        # Save code files
        files = solution.get("files", [])
        if files:
            self._save_code_files(files, solution_path)

        # Save configuration changes
        config_changes = solution.get("configuration_changes", [])
        if config_changes:
            self._save_configuration_changes(config_changes, solution_path)

        # Save implementation guide
        self._save_implementation_guide(solution, solution_path)

        # Save complete result as JSON
        self._save_complete_result(result, run_id, job_id, job_name, solution_path)

        # Create README
        self._create_readme(result, run_id, job_id, job_name, solution_path)

        print(f"✓ Solution saved to: {solution_path}")

        return solution_path

    def _save_analysis(self, analysis: Dict[str, Any], solution_path: str):
        """Save root cause analysis"""
        analysis_file = os.path.join(solution_path, "01_analysis.json")

        with open(analysis_file, "w") as f:
            json.dump(analysis, f, indent=2)

        # Also create human-readable markdown
        md_file = os.path.join(solution_path, "01_analysis.md")

        with open(md_file, "w") as f:
            f.write("# Root Cause Analysis\n\n")
            f.write(f"**Timestamp**: {analysis.get('timestamp', 'N/A')}\n\n")
            f.write(f"## Root Cause\n\n{analysis.get('root_cause', 'N/A')}\n\n")
            f.write(f"## Category\n\n{analysis.get('category', 'N/A')}\n\n")
            f.write(f"## Severity\n\n{analysis.get('severity', 'N/A')}\n\n")
            f.write(f"## Immediate Error\n\n```\n{analysis.get('immediate_error', 'N/A')}\n```\n\n")
            f.write(f"## Detailed Analysis\n\n{analysis.get('analysis', 'N/A')}\n\n")

            recommendations = analysis.get('recommendations', [])
            if recommendations:
                f.write("## Recommendations\n\n")
                for i, rec in enumerate(recommendations, 1):
                    f.write(f"{i}. {rec}\n")

            affected = analysis.get('affected_components', [])
            if affected:
                f.write("\n## Affected Components\n\n")
                for comp in affected:
                    f.write(f"- {comp}\n")

    def _save_solution_metadata(self, solution: Dict[str, Any], solution_path: str):
        """Save solution metadata"""
        metadata_file = os.path.join(solution_path, "02_solution_metadata.json")

        # Extract metadata (exclude large fields)
        metadata = {
            "solution_type": solution.get("solution_type"),
            "summary": solution.get("summary"),
            "timestamp": solution.get("timestamp"),
            "analysis_reference": solution.get("analysis_reference"),
            "file_count": len(solution.get("files", [])),
            "config_change_count": len(solution.get("configuration_changes", []))
        }

        with open(metadata_file, "w") as f:
            json.dump(metadata, f, indent=2)

    def _save_code_files(self, files: list, solution_path: str):
        """Save proposed code files"""
        code_dir = os.path.join(solution_path, "code")
        os.makedirs(code_dir, exist_ok=True)

        for i, file_info in enumerate(files):
            file_path = file_info.get("path", f"file_{i}.py")
            file_content = file_info.get("content", "")
            file_description = file_info.get("description", "")

            # Create full path
            full_path = os.path.join(code_dir, os.path.basename(file_path))

            # Save code file
            with open(full_path, "w") as f:
                # Add header comment with description
                if file_description:
                    f.write(f'"""\n{file_description}\n"""\n\n')
                f.write(file_content)

        # Create index of code files
        index_file = os.path.join(code_dir, "README.md")
        with open(index_file, "w") as f:
            f.write("# Proposed Code Changes\n\n")
            for i, file_info in enumerate(files, 1):
                f.write(f"## {i}. {file_info.get('path', 'Unknown')}\n\n")
                f.write(f"{file_info.get('description', 'No description')}\n\n")

    def _save_configuration_changes(self, config_changes: list, solution_path: str):
        """Save configuration changes"""
        config_file = os.path.join(solution_path, "03_configuration_changes.json")

        with open(config_file, "w") as f:
            json.dump(config_changes, f, indent=2)

        # Create markdown version
        md_file = os.path.join(solution_path, "03_configuration_changes.md")

        with open(md_file, "w") as f:
            f.write("# Configuration Changes\n\n")

            for i, change in enumerate(config_changes, 1):
                f.write(f"## {i}. {change.get('setting', 'Unknown Setting')}\n\n")
                f.write(f"**Old Value**: `{change.get('old_value', 'N/A')}`\n\n")
                f.write(f"**New Value**: `{change.get('new_value', 'N/A')}`\n\n")
                f.write(f"**Reason**: {change.get('reason', 'N/A')}\n\n")

    def _save_implementation_guide(self, solution: Dict[str, Any], solution_path: str):
        """Save implementation guide"""
        guide_file = os.path.join(solution_path, "04_implementation_guide.md")

        with open(guide_file, "w") as f:
            f.write("# Implementation Guide\n\n")

            f.write(f"## Solution Summary\n\n{solution.get('summary', 'N/A')}\n\n")
            f.write(f"**Solution Type**: {solution.get('solution_type', 'N/A')}\n\n")

            # Implementation steps
            impl_steps = solution.get('implementation_steps', [])
            if impl_steps:
                f.write("## Implementation Steps\n\n")
                for i, step in enumerate(impl_steps, 1):
                    f.write(f"{i}. {step}\n")
                f.write("\n")

            # Testing steps
            test_steps = solution.get('testing_steps', [])
            if test_steps:
                f.write("## Testing Steps\n\n")
                for i, step in enumerate(test_steps, 1):
                    f.write(f"{i}. {step}\n")
                f.write("\n")

            # Validation checks
            validation = solution.get('validation_checks', [])
            if validation:
                f.write("## Validation Checks\n\n")
                for i, check in enumerate(validation, 1):
                    f.write(f"- [ ] {check}\n")
                f.write("\n")

            # Rollback plan
            rollback = solution.get('rollback_plan', 'N/A')
            if rollback and rollback != 'N/A':
                f.write(f"## Rollback Plan\n\n{rollback}\n\n")

    def _save_complete_result(
        self,
        result: Dict[str, Any],
        run_id: int,
        job_id: int,
        job_name: str,
        solution_path: str
    ):
        """Save complete debugging result"""
        complete_file = os.path.join(solution_path, "complete_result.json")

        complete_result = {
            "run_id": run_id,
            "job_id": job_id,
            "job_name": job_name,
            "timestamp": datetime.now().isoformat(),
            **result
        }

        with open(complete_file, "w") as f:
            json.dump(complete_result, f, indent=2)

    def _create_readme(
        self,
        result: Dict[str, Any],
        run_id: int,
        job_id: int,
        job_name: str,
        solution_path: str
    ):
        """Create README for the solution folder"""
        readme_file = os.path.join(solution_path, "README.md")

        analysis = result.get("analysis", {})
        solution = result.get("solution", {})

        with open(readme_file, "w") as f:
            f.write(f"# Pipeline Debugging Result\n\n")
            f.write(f"**Job Name**: {job_name or f'Job {job_id}'}\n\n")
            f.write(f"**Job ID**: {job_id}\n\n")
            f.write(f"**Run ID**: {run_id}\n\n")
            f.write(f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

            f.write("## Quick Summary\n\n")
            f.write(f"**Root Cause**: {analysis.get('root_cause', 'N/A')}\n\n")
            f.write(f"**Category**: {analysis.get('category', 'N/A')}\n\n")
            f.write(f"**Severity**: {analysis.get('severity', 'N/A')}\n\n")
            f.write(f"**Solution**: {solution.get('summary', 'N/A')}\n\n")

            f.write("## Files in This Folder\n\n")
            f.write("1. `01_analysis.md` - Detailed root cause analysis\n")
            f.write("2. `01_analysis.json` - Analysis in JSON format\n")
            f.write("3. `02_solution_metadata.json` - Solution metadata\n")
            f.write("4. `03_configuration_changes.md` - Required configuration changes\n")
            f.write("5. `04_implementation_guide.md` - Step-by-step implementation guide\n")
            f.write("6. `code/` - Proposed code changes\n")
            f.write("7. `complete_result.json` - Complete debugging result\n\n")

            f.write("## Next Steps\n\n")
            f.write("1. Review the analysis in `01_analysis.md`\n")
            f.write("2. Check proposed code changes in the `code/` folder\n")
            f.write("3. Review configuration changes in `03_configuration_changes.md`\n")
            f.write("4. Follow implementation guide in `04_implementation_guide.md`\n")
            f.write("5. Test thoroughly before deploying to production\n")

    def list_solutions(self, job_id: int = None, limit: int = 10) -> list:
        """
        List saved solutions.

        Args:
            job_id: Filter by job ID (optional)
            limit: Maximum number of solutions to return

        Returns:
            List of solution folder paths
        """
        if not os.path.exists(self.base_path):
            return []

        # Get all solution folders
        folders = [
            os.path.join(self.base_path, d)
            for d in os.listdir(self.base_path)
            if os.path.isdir(os.path.join(self.base_path, d))
        ]

        # Sort by modification time (newest first)
        folders.sort(key=lambda x: os.path.getmtime(x), reverse=True)

        # Filter by job_id if specified
        if job_id is not None:
            filtered = []
            for folder in folders:
                metadata_file = os.path.join(folder, "complete_result.json")
                if os.path.exists(metadata_file):
                    try:
                        with open(metadata_file, "r") as f:
                            data = json.load(f)
                            if data.get("job_id") == job_id:
                                filtered.append(folder)
                    except:
                        pass
            folders = filtered

        return folders[:limit]
