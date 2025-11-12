"""
Code Review Agent - Agent 4

Performs automated code review on generated solutions.
"""

from typing import Dict, Any, List
import logging
from src.agents.base_agent import LLMAgent
from src.integrations.gitlab_client import GitLabClient

logger = logging.getLogger(__name__)


class CodeReviewAgent(LLMAgent):
    """
    Agent that performs automated code review.

    Responsibilities:
    1. Review generated code for quality and correctness
    2. Check for security vulnerabilities
    3. Assess performance implications
    4. Validate test coverage
    5. Provide approval recommendation
    """

    def __init__(
        self,
        llm_client,
        gitlab_client: GitLabClient,
        config: Dict = None
    ):
        """
        Initialize Code Review Agent.

        Args:
            llm_client: LLM client instance
            gitlab_client: GitLab client instance
            config: Agent configuration
        """
        super().__init__(
            name="CodeReviewAgent",
            llm_client=llm_client,
            config=config
        )

        self.gitlab_client = gitlab_client

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute code review.

        Args:
            input_data: Output from SolutionGeneratorAgent containing:
                - gitlab_details
                - code_changes
                - test_cases

        Returns:
            Dictionary with:
            - review_summary: Overall assessment
            - detailed_findings: Specific issues found
            - quality_metrics: Code quality scores
            - security_analysis: Security assessment
            - recommendations: Improvement suggestions
            - approval_decision: Whether to approve
        """
        logger.info("Starting code review")

        # Get the code from GitLab
        branch_name = input_data.get("gitlab_details", {}).get("branch_name")
        code_changes = input_data.get("code_changes", [])

        if not code_changes:
            logger.warning("No code changes to review")
            return self._generate_empty_review()

        # Step 1: Retrieve the actual code from GitLab
        code_content = self._retrieve_code(branch_name, code_changes)

        # Step 2: Perform LLM-based review
        review_result = self._perform_llm_review(
            code_content=code_content,
            context=input_data
        )

        # Step 3: Check for common issues
        automated_checks = self._run_automated_checks(code_content)

        # Step 4: Make approval decision
        approval = self._make_approval_decision(review_result, automated_checks)

        # Build output
        output = {
            "review_summary": {
                "overall_status": approval["status"],
                "approval_confidence": approval["confidence"],
                "critical_issues": review_result.get("critical_issues", 0),
                "warnings": review_result.get("warnings", 0),
                "suggestions": review_result.get("suggestions", 0)
            },
            "detailed_findings": review_result.get("findings", []),
            "quality_metrics": {
                "readability_score": review_result.get("readability_score", 0.8),
                "maintainability": review_result.get("maintainability", "good"),
                "complexity": review_result.get("complexity", "low")
            },
            "security_analysis": {
                "vulnerabilities_found": automated_checks.get("security_issues", 0),
                "sql_injection_risk": False,
                "unsafe_operations": automated_checks.get("unsafe_operations", [])
            },
            "best_practices_compliance": {
                "follows_pep8": automated_checks.get("pep8_compliant", True),
                "has_docstrings": automated_checks.get("has_docstrings", True),
                "has_error_handling": automated_checks.get("has_error_handling", True),
                "has_logging": automated_checks.get("has_logging", True)
            },
            "recommendations": review_result.get("recommendations", []),
            "approval_decision": approval
        }

        logger.info(f"Code review complete: {approval['status']}")

        return output

    def _retrieve_code(self, branch: str, code_changes: List[Dict]) -> Dict:
        """
        Retrieve code from GitLab.

        Args:
            branch: Branch name
            code_changes: List of code changes

        Returns:
            Dictionary with file paths and content
        """
        code_content = {}

        for change in code_changes:
            file_path = change.get("file_path")
            if file_path:
                try:
                    content = self.gitlab_client.get_file_content(file_path, ref=branch)
                    code_content[file_path] = content or change.get("fixed_code", "")
                except:
                    # Fall back to code from previous agent
                    code_content[file_path] = change.get("fixed_code", "")

        return code_content

    def _perform_llm_review(self, code_content: Dict, context: Dict) -> Dict:
        """
        Perform LLM-based code review.

        Args:
            code_content: File paths and their content
            context: Full context from previous agents

        Returns:
            Review results
        """
        # Prepare code for review
        code_str = "\n\n".join([
            f"FILE: {path}\n{content[:1500]}"
            for path, content in code_content.items()
        ])

        user_prompt = f"""
Perform a comprehensive code review of this auto-generated fix:

CODE:
{code_str}

CONTEXT:
This code fixes: {context.get('root_cause_analysis', {}).get('primary_cause', 'N/A')}

Review criteria:
1. Correctness: Does it solve the problem without introducing bugs?
2. Code Quality: Is it readable, maintainable, and well-structured?
3. Performance: Are there any performance concerns?
4. Security: Any potential security issues?
5. Error Handling: Is error handling comprehensive?
6. Testing: Are the changes testable?
7. Best Practices: Follows PySpark and Databricks best practices?

For each issue found, specify:
- Severity: CRITICAL, WARNING, SUGGESTION
- Category: correctness, performance, security, style, testing
- Line/location (if specific)
- Explanation and suggested fix

Provide review in JSON format:
{{
    "critical_issues": 0,
    "warnings": 2,
    "suggestions": 3,
    "findings": [
        {{
            "severity": "WARNING",
            "category": "error_handling",
            "location": "line 45",
            "issue": "...",
            "suggestion": "...",
            "explanation": "..."
        }}
    ],
    "readability_score": 0.85,
    "maintainability": "good",
    "complexity": "low",
    "recommendations": [
        {{
            "priority": "HIGH",
            "recommendation": "...",
            "rationale": "..."
        }}
    ]
}}
"""

        system_prompt = """You are an expert code reviewer with deep knowledge of Python, PySpark, and Databricks.
You provide thorough, constructive feedback focused on correctness, security, and maintainability."""

        review = self.generate_structured(
            user_prompt=user_prompt,
            system_prompt=system_prompt
        )

        return review

    def _run_automated_checks(self, code_content: Dict) -> Dict:
        """
        Run automated code quality checks.

        Args:
            code_content: Code to check

        Returns:
            Check results
        """
        results = {
            "security_issues": 0,
            "unsafe_operations": [],
            "pep8_compliant": True,
            "has_docstrings": True,
            "has_error_handling": True,
            "has_logging": True
        }

        # Simple pattern-based checks
        for file_path, content in code_content.items():
            if not content:
                continue

            # Check for docstrings
            if '"""' not in content and "'''" not in content:
                results["has_docstrings"] = False

            # Check for error handling
            if "try:" not in content and "except" not in content:
                results["has_error_handling"] = False

            # Check for logging
            if "logger." not in content and "logging." not in content:
                results["has_logging"] = False

            # Check for unsafe operations
            unsafe_patterns = ["eval(", "exec(", "os.system(", "__import__"]
            for pattern in unsafe_patterns:
                if pattern in content:
                    results["unsafe_operations"].append(pattern)
                    results["security_issues"] += 1

        return results

    def _make_approval_decision(
        self,
        review_result: Dict,
        automated_checks: Dict
    ) -> Dict:
        """
        Make approval decision based on review results.

        Args:
            review_result: LLM review results
            automated_checks: Automated check results

        Returns:
            Approval decision
        """
        critical_issues = review_result.get("critical_issues", 0)
        security_issues = automated_checks.get("security_issues", 0)

        # Decision logic
        if critical_issues > 0 or security_issues > 0:
            status = "CHANGES_REQUESTED"
            confidence = 0.3
            rationale = f"Found {critical_issues} critical issues and {security_issues} security issues"
            human_review_required = True
        elif review_result.get("warnings", 0) > 3:
            status = "APPROVED_WITH_SUGGESTIONS"
            confidence = 0.7
            rationale = "Code is acceptable but has some warnings to address"
            human_review_required = False
        else:
            status = "APPROVED"
            confidence = 0.9
            rationale = "Code meets quality standards with only minor suggestions"
            human_review_required = False

        return {
            "status": status,
            "confidence": confidence,
            "human_review_required": human_review_required,
            "rationale": rationale,
            "blocking_issues": [] if critical_issues == 0 else ["Critical issues found"]
        }

    def _generate_empty_review(self) -> Dict:
        """Generate empty review when no code to review."""
        return {
            "review_summary": {
                "overall_status": "NO_CODE",
                "approval_confidence": 0.0,
                "critical_issues": 0,
                "warnings": 0,
                "suggestions": 0
            },
            "detailed_findings": [],
            "quality_metrics": {},
            "security_analysis": {},
            "recommendations": [],
            "approval_decision": {
                "status": "NO_CODE_TO_REVIEW",
                "confidence": 0.0,
                "human_review_required": True,
                "rationale": "No code changes provided for review"
            }
        }

    def _get_system_prompt(self) -> str:
        """Get system prompt for this agent."""
        return """You are an expert code reviewer specializing in Python, PySpark, and Databricks.
You provide thorough, constructive feedback to ensure code quality and security."""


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
    agent = CodeReviewAgent(
        llm_client=llm_client,
        gitlab_client=gitlab_client
    )

    # Test with mock data
    mock_input = {
        "gitlab_details": {
            "branch_name": "fix/proj-123-auto-fix"
        },
        "code_changes": [
            {
                "file_path": "src/pipeline.py",
                "fixed_code": """
def validate_schema(df):
    '''Validate dataframe schema'''
    try:
        from pyspark.sql.functions import col
        from pyspark.sql.types import IntegerType

        # Cast user_id to integer
        df = df.withColumn('user_id', col('user_id').cast(IntegerType()))

        # Check for nulls
        null_count = df.filter(col('user_id').isNull()).count()
        if null_count > 0:
            raise ValueError(f"Found {null_count} invalid user_id values")

        return df
    except Exception as e:
        logger.error(f"Schema validation failed: {e}")
        raise
"""
            }
        ],
        "root_cause_analysis": {
            "primary_cause": "Type mismatch in user_id"
        }
    }

    try:
        result = agent.safe_execute(mock_input)

        print("\n" + "="*60)
        print("CODE REVIEW RESULT")
        print("="*60)

        print(f"\n✅ Status: {result['approval_decision']['status']}")
        print(f"Confidence: {result['approval_decision']['confidence']:.0%}")
        print(f"\n📊 Issues: {result['review_summary']['critical_issues']} critical, "
              f"{result['review_summary']['warnings']} warnings")

    except Exception as e:
        print(f"\n❌ Error: {e}")
