"""
Solution Generator Agent - Agent 3

Generates code fixes based on root cause analysis and commits to GitLab.
"""

from typing import Dict, Any, List
import logging
from src.agents.base_agent import LLMAgent
from src.integrations.gitlab_client import GitLabClient

logger = logging.getLogger(__name__)


class SolutionGeneratorAgent(LLMAgent):
    """
    Agent that generates code fixes and commits them to GitLab.

    Responsibilities:
    1. Design a fix based on root cause analysis
    2. Generate or modify code to implement the fix
    3. Create a feature branch in GitLab
    4. Commit changes with descriptive messages
    5. Optionally generate unit tests
    """

    def __init__(
        self,
        llm_client,
        gitlab_client: GitLabClient,
        config: Dict = None
    ):
        """
        Initialize Solution Generator Agent.

        Args:
            llm_client: LLM client instance
            gitlab_client: GitLab client instance
            config: Agent configuration
        """
        super().__init__(
            name="SolutionGeneratorAgent",
            llm_client=llm_client,
            config=config
        )

        self.gitlab_client = gitlab_client
        self.include_tests = self.get_config("include_tests", True)
        self.base_branch = self.get_config("base_branch", "main")

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute solution generation.

        Args:
            input_data: Output from PipelineDebuggerAgent containing:
                - pipeline_info
                - root_cause_analysis
                - recommendations
                - ticket_summary (from context)

        Returns:
            Dictionary with:
            - solution_summary: Overview of the fix
            - gitlab_details: Branch, commit, and MR information
            - code_changes: Details of code modifications
            - test_cases: Generated tests (if enabled)
        """
        logger.info("Starting solution generation")

        # Extract context
        root_cause = input_data.get("root_cause_analysis", {})
        ticket_id = input_data.get("ticket_summary", {}).get("ticket_id", "UNKNOWN")

        # Step 1: Design the solution
        solution_design = self._design_solution(input_data)

        # Step 2: Generate code fix
        code_fix = self._generate_code_fix(solution_design, root_cause)

        # Step 3: Create GitLab branch
        branch_name = self._generate_branch_name(ticket_id)
        branch_info = self.gitlab_client.create_branch(
            branch_name=branch_name,
            ref=self.base_branch
        )

        # Step 4: Commit the fix
        commit_info = self._commit_fix(branch_name, ticket_id, code_fix)

        # Step 5: Generate tests (if enabled)
        tests = None
        if self.include_tests:
            tests = self._generate_tests(code_fix, root_cause)
            if tests:
                self._commit_tests(branch_name, ticket_id, tests)

        # Build output
        output = {
            "solution_summary": {
                "approach": solution_design.get("approach", ""),
                "files_modified": code_fix.get("files_modified", []),
                "files_created": tests.get("files_created", []) if tests else []
            },
            "gitlab_details": {
                "branch_name": branch_name,
                "branch_url": branch_info["web_url"],
                "commit_sha": commit_info.get("commit_id", ""),
                "commit_message": commit_info.get("commit_message", ""),
                "files_changed": code_fix.get("files_modified", [])
            },
            "code_changes": code_fix.get("changes", []),
            "test_cases": tests.get("test_code", []) if tests else [],
            "deployment_notes": {
                "breaking_changes": False,
                "rollback_plan": f"Revert commit {commit_info.get('commit_id', 'N/A')[:8]}",
                "monitoring_metrics": solution_design.get("monitoring_metrics", [])
            }
        }

        logger.info(f"Solution generated and committed to branch: {branch_name}")

        return output

    def _design_solution(self, context: Dict) -> Dict:
        """
        Design the solution approach using LLM.

        Args:
            context: Full context from previous agents

        Returns:
            Solution design dictionary
        """
        root_cause = context.get("root_cause_analysis", {})

        user_prompt = f"""
Design a solution to fix this Databricks pipeline issue:

ROOT CAUSE:
{root_cause.get('primary_cause', 'Unknown')}

EXPLANATION:
{root_cause.get('explanation', 'No explanation')}

AFFECTED CODE:
Component: {root_cause.get('affected_code', {}).get('component', 'Unknown')}
Location: {root_cause.get('affected_code', {}).get('location', 'Unknown')}

CONTRIBUTING FACTORS:
{chr(10).join(root_cause.get('contributing_factors', ['None']))}

Design a fix that:
1. Addresses the root cause (not just symptoms)
2. Includes proper error handling
3. Is production-ready and well-tested
4. Follows PySpark and Databricks best practices

Provide the solution design in JSON format:
{{
    "approach": "High-level solution approach",
    "files_to_modify": ["file1.py", "file2.py"],
    "key_changes": ["change1", "change2"],
    "testing_strategy": "How to test this fix",
    "monitoring_metrics": ["metric1", "metric2"]
}}
"""

        system_prompt = """You are an expert software engineer specializing in Databricks and PySpark.
Design robust, production-ready solutions that address root causes and follow best practices."""

        design = self.generate_structured(
            user_prompt=user_prompt,
            system_prompt=system_prompt
        )

        return design

    def _generate_code_fix(self, solution_design: Dict, root_cause: Dict) -> Dict:
        """
        Generate the actual code fix.

        Args:
            solution_design: Solution design from LLM
            root_cause: Root cause analysis

        Returns:
            Code fix details
        """
        # Get the file to modify
        files_to_modify = solution_design.get("files_to_modify", [])

        if not files_to_modify:
            # Default to a likely file based on affected component
            component = root_cause.get("affected_code", {}).get("component", "pipeline")
            files_to_modify = [f"src/{component}.py"]

        # For now, generate fix for the first file
        target_file = files_to_modify[0]

        # Try to read current code
        current_code = self.gitlab_client.get_file_content(target_file, ref=self.base_branch)

        user_prompt = f"""
Generate a code fix for this issue:

ROOT CAUSE: {root_cause.get('primary_cause', '')}

SOLUTION APPROACH: {solution_design.get('approach', '')}

KEY CHANGES NEEDED:
{chr(10).join(solution_design.get('key_changes', []))}

CURRENT CODE (if available):
{current_code[:2000] if current_code else 'File does not exist yet - create new'}

Generate the COMPLETE fixed code with:
1. The fix implemented
2. Proper error handling
3. Logging for debugging
4. Type hints
5. Docstrings
6. Comments explaining the fix

Provide in JSON format:
{{
    "fixed_code": "The complete fixed code",
    "explanation": "What was changed and why",
    "breaking_changes": false
}}
"""

        system_prompt = """You are an expert PySpark and Python developer.
Generate production-ready code with comprehensive error handling and clear documentation."""

        fix = self.generate_structured(
            user_prompt=user_prompt,
            system_prompt=system_prompt
        )

        return {
            "files_modified": [target_file],
            "changes": [
                {
                    "file_path": target_file,
                    "change_type": "update" if current_code else "create",
                    "fixed_code": fix.get("fixed_code", ""),
                    "explanation": fix.get("explanation", "")
                }
            ]
        }

    def _generate_tests(self, code_fix: Dict, root_cause: Dict) -> Dict:
        """
        Generate unit tests for the fix.

        Args:
            code_fix: Code fix details
            root_cause: Root cause analysis

        Returns:
            Test code details
        """
        if not code_fix.get("changes"):
            return None

        change = code_fix["changes"][0]

        user_prompt = f"""
Generate unit tests for this code fix:

FIXED CODE:
{change.get('fixed_code', '')[:1500]}

ROOT CAUSE THAT WAS FIXED:
{root_cause.get('primary_cause', '')}

Generate pytest tests that:
1. Test the fix works correctly
2. Test edge cases
3. Test error handling
4. Prevent regression

Provide in JSON format:
{{
    "test_file_path": "tests/test_xxxx.py",
    "test_code": "Complete pytest test code"
}}
"""

        system_prompt = """You are an expert Python test engineer.
Generate comprehensive pytest tests with good coverage and clear test names."""

        try:
            tests = self.generate_structured(
                user_prompt=user_prompt,
                system_prompt=system_prompt
            )

            return {
                "files_created": [tests.get("test_file_path", "tests/test_fix.py")],
                "test_code": [
                    {
                        "file_path": tests.get("test_file_path", "tests/test_fix.py"),
                        "code": tests.get("test_code", "")
                    }
                ]
            }
        except Exception as e:
            logger.warning(f"Could not generate tests: {e}")
            return None

    def _generate_branch_name(self, ticket_id: str) -> str:
        """
        Generate branch name.

        Args:
            ticket_id: Jira ticket ID

        Returns:
            Branch name
        """
        return f"fix/{ticket_id.lower()}-auto-fix"

    def _commit_fix(self, branch: str, ticket_id: str, code_fix: Dict) -> Dict:
        """
        Commit the code fix to GitLab.

        Args:
            branch: Branch name
            ticket_id: Ticket ID
            code_fix: Code fix details

        Returns:
            Commit information
        """
        if not code_fix.get("changes"):
            raise ValueError("No changes to commit")

        change = code_fix["changes"][0]

        commit_message = f"""Fix {ticket_id}: {change.get('explanation', 'Pipeline fix')[:100]}

Auto-generated fix for {ticket_id}

Changes:
{change.get('explanation', 'See code for details')}

This commit was automatically generated by the Pipeline Debugging Agent.
"""

        commit_info = self.gitlab_client.create_or_update_file(
            file_path=change["file_path"],
            content=change["fixed_code"],
            commit_message=commit_message,
            branch=branch
        )

        return commit_info

    def _commit_tests(self, branch: str, ticket_id: str, tests: Dict) -> Dict:
        """
        Commit test files.

        Args:
            branch: Branch name
            ticket_id: Ticket ID
            tests: Test details

        Returns:
            Commit information
        """
        if not tests.get("test_code"):
            return {}

        test = tests["test_code"][0]

        commit_message = f"Add tests for {ticket_id} fix\n\nAuto-generated tests"

        return self.gitlab_client.create_or_update_file(
            file_path=test["file_path"],
            content=test["code"],
            commit_message=commit_message,
            branch=branch
        )

    def _get_system_prompt(self) -> str:
        """Get system prompt for this agent."""
        return """You are an expert software engineer specializing in Databricks pipelines.
You generate production-ready code fixes with proper error handling and documentation."""


# Example usage
if __name__ == "__main__":
    import os
    from dotenv import load_dotenv
    from src.integrations.llm_client import LLMClient

    logging.basicConfig(level=logging.INFO)
    load_dotenv()

    # Initialize clients
    llm_client = LLMClient()
    gitlab_client = GitLabClient()

    # Initialize agent
    agent = SolutionGeneratorAgent(
        llm_client=llm_client,
        gitlab_client=gitlab_client
    )

    # Test with mock data
    mock_input = {
        "ticket_summary": {
            "ticket_id": "PROJ-123"
        },
        "root_cause_analysis": {
            "primary_cause": "Type mismatch in user_id column",
            "explanation": "Pipeline expects INT but receives STRING",
            "affected_code": {
                "component": "data_validation",
                "location": "src/pipeline.py",
                "function": "validate_schema"
            }
        }
    }

    try:
        result = agent.safe_execute(mock_input)

        print("\n" + "="*60)
        print("SOLUTION GENERATION RESULT")
        print("="*60)

        print(f"\n📌 Branch: {result['gitlab_details']['branch_name']}")
        print(f"URL: {result['gitlab_details']['branch_url']}")
        print(f"\n💡 Approach: {result['solution_summary']['approach']}")

    except Exception as e:
        print(f"\n❌ Error: {e}")
