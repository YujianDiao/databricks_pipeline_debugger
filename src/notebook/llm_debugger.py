"""
LLM-based debugger for analyzing pipeline failures and generating solutions.
Supports OpenAI, Anthropic, and Databricks Foundation Model APIs.
"""

import os
import json
from typing import Dict, List, Optional, Any
from datetime import datetime


class LLMDebugger:
    """
    LLM-based pipeline debugger that analyzes failures and proposes solutions.
    """

    def __init__(
        self,
        provider: str = "openai",
        model: str = "gpt-4-turbo",
        temperature: float = 0.2,
        max_tokens: int = 4000,
        api_key: str = None
    ):
        """
        Initialize the LLM debugger.

        Args:
            provider: LLM provider (openai, anthropic, databricks)
            model: Model name
            temperature: Sampling temperature
            max_tokens: Maximum tokens in response
            api_key: API key (or set via environment variable)
        """
        self.provider = provider.lower()
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

        # Setup client based on provider
        if self.provider == "openai":
            self._setup_openai(api_key)
        elif self.provider == "anthropic":
            self._setup_anthropic(api_key)
        elif self.provider == "databricks":
            self._setup_databricks(api_key)
        else:
            raise ValueError(f"Unsupported provider: {provider}")

    def _setup_openai(self, api_key: str = None):
        """Setup OpenAI client"""
        try:
            import openai
            self.client = openai.OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))
        except ImportError:
            raise ImportError("OpenAI package not installed. Run: pip install openai")

    def _setup_anthropic(self, api_key: str = None):
        """Setup Anthropic client"""
        try:
            import anthropic
            self.client = anthropic.Anthropic(api_key=api_key or os.getenv("ANTHROPIC_API_KEY"))
        except ImportError:
            raise ImportError("Anthropic package not installed. Run: pip install anthropic")

    def _setup_databricks(self, api_key: str = None):
        """Setup Databricks Foundation Model API client"""
        try:
            import openai
            # Databricks Foundation Model API is OpenAI-compatible
            self.client = openai.OpenAI(
                api_key=api_key or os.getenv("DATABRICKS_TOKEN"),
                base_url=f"{os.getenv('DATABRICKS_WORKSPACE_URL')}/serving-endpoints"
            )
        except ImportError:
            raise ImportError("OpenAI package not installed. Run: pip install openai")

    def _call_llm(self, messages: List[Dict[str, str]]) -> str:
        """
        Call the LLM with messages.

        Args:
            messages: List of message dictionaries

        Returns:
            LLM response text
        """
        if self.provider == "openai" or self.provider == "databricks":
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            return response.choices[0].message.content

        elif self.provider == "anthropic":
            # Anthropic uses a different format
            system_message = None
            user_messages = []

            for msg in messages:
                if msg["role"] == "system":
                    system_message = msg["content"]
                else:
                    user_messages.append(msg)

            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                system=system_message,
                messages=user_messages
            )
            return response.content[0].text

    def analyze_failure(
        self,
        error_report: str,
        job_info: Optional[Dict[str, Any]] = None,
        historical_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Analyze a pipeline failure and identify root cause.

        Args:
            error_report: Formatted error report
            job_info: Job configuration and metadata
            historical_context: Information about historical runs

        Returns:
            Analysis results dictionary
        """
        # Build context
        context_parts = [error_report]

        if job_info:
            context_parts.append("\n## Job Configuration\n")
            context_parts.append(f"```json\n{json.dumps(job_info, indent=2)}\n```")

        if historical_context:
            context_parts.append("\n## Historical Context\n")
            context_parts.append(historical_context)

        context = "\n".join(context_parts)

        # Create analysis prompt
        system_prompt = """You are an expert Databricks pipeline debugger. Your task is to analyze pipeline failures and identify root causes.

When analyzing failures:
1. Examine error messages and stack traces carefully
2. Identify the immediate cause of failure
3. Determine the underlying root cause
4. Consider common Databricks issues (memory, cluster config, data issues, etc.)
5. Provide specific, actionable insights

Format your analysis as JSON with the following structure:
{
  "root_cause": "Brief description of the root cause",
  "immediate_error": "The immediate error that caused failure",
  "category": "error_category (e.g., memory, data_quality, configuration, code_error, resource)",
  "severity": "high|medium|low",
  "affected_components": ["list", "of", "affected", "components"],
  "analysis": "Detailed analysis of what went wrong and why",
  "recommendations": ["list", "of", "immediate", "recommendations"]
}"""

        user_prompt = f"""Analyze this Databricks pipeline failure and identify the root cause:

{context}

Provide your analysis in the specified JSON format."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        try:
            response = self._call_llm(messages)

            # Parse JSON response
            # Remove markdown code blocks if present
            response = response.strip()
            if response.startswith("```json"):
                response = response[7:]
            if response.startswith("```"):
                response = response[3:]
            if response.endswith("```"):
                response = response[:-3]

            analysis = json.loads(response.strip())
            analysis["timestamp"] = datetime.now().isoformat()
            return analysis

        except json.JSONDecodeError as e:
            # Fallback if JSON parsing fails
            return {
                "root_cause": "Analysis failed - JSON parsing error",
                "immediate_error": str(e),
                "category": "unknown",
                "severity": "high",
                "affected_components": [],
                "analysis": response,
                "recommendations": [],
                "timestamp": datetime.now().isoformat(),
                "error": "Failed to parse LLM response as JSON"
            }

    def generate_solution(
        self,
        analysis: Dict[str, Any],
        error_report: str,
        job_info: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Generate a solution to fix the identified issue.

        Args:
            analysis: Root cause analysis from analyze_failure()
            error_report: Original error report
            job_info: Job configuration

        Returns:
            Solution dictionary with code and instructions
        """
        # Build context
        context_parts = [
            "## Root Cause Analysis\n",
            f"```json\n{json.dumps(analysis, indent=2)}\n```\n",
            "## Original Error Report\n",
            error_report
        ]

        if job_info:
            context_parts.append("\n## Job Configuration\n")
            context_parts.append(f"```json\n{json.dumps(job_info, indent=2)}\n```")

        context = "\n".join(context_parts)

        # Create solution generation prompt
        system_prompt = """You are an expert Databricks engineer. Your task is to generate solutions to fix pipeline failures.

When generating solutions:
1. Provide specific, working code fixes
2. Include clear explanations of what the code does
3. Consider best practices and edge cases
4. Include validation and testing steps
5. Provide both immediate fixes and long-term improvements

Format your solution as JSON with the following structure:
{
  "solution_type": "code_fix|configuration_change|infrastructure_update",
  "summary": "Brief summary of the solution",
  "files": [
    {
      "path": "path/to/file.py",
      "content": "complete file content with fix",
      "description": "what this file does"
    }
  ],
  "configuration_changes": [
    {
      "setting": "setting_name",
      "old_value": "current value",
      "new_value": "recommended value",
      "reason": "why this change is needed"
    }
  ],
  "implementation_steps": ["step 1", "step 2", "..."],
  "testing_steps": ["test 1", "test 2", "..."],
  "validation_checks": ["check 1", "check 2", "..."],
  "rollback_plan": "how to rollback if this doesn't work"
}"""

        user_prompt = f"""Generate a solution to fix this Databricks pipeline failure:

{context}

Provide a complete, working solution in the specified JSON format. Include all necessary code files and configuration changes."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        try:
            response = self._call_llm(messages)

            # Parse JSON response
            response = response.strip()
            if response.startswith("```json"):
                response = response[7:]
            if response.startswith("```"):
                response = response[3:]
            if response.endswith("```"):
                response = response[:-3]

            solution = json.loads(response.strip())
            solution["timestamp"] = datetime.now().isoformat()
            solution["analysis_reference"] = analysis.get("timestamp")

            return solution

        except json.JSONDecodeError as e:
            return {
                "solution_type": "unknown",
                "summary": "Solution generation failed - JSON parsing error",
                "files": [],
                "configuration_changes": [],
                "implementation_steps": [],
                "testing_steps": [],
                "validation_checks": [],
                "rollback_plan": "N/A",
                "timestamp": datetime.now().isoformat(),
                "analysis_reference": analysis.get("timestamp"),
                "error": "Failed to parse LLM response as JSON",
                "raw_response": response
            }

    def debug_pipeline(
        self,
        error_report: str,
        job_info: Optional[Dict[str, Any]] = None,
        historical_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Complete debugging workflow: analyze failure and generate solution.

        Args:
            error_report: Formatted error report
            job_info: Job configuration
            historical_context: Historical run information

        Returns:
            Complete debugging result with analysis and solution
        """
        print("🔍 Analyzing failure...")
        analysis = self.analyze_failure(error_report, job_info, historical_context)

        print(f"✓ Root cause identified: {analysis.get('root_cause', 'Unknown')}")
        print(f"  Category: {analysis.get('category', 'Unknown')}")
        print(f"  Severity: {analysis.get('severity', 'Unknown')}")

        print("\n💡 Generating solution...")
        solution = self.generate_solution(analysis, error_report, job_info)

        print(f"✓ Solution generated: {solution.get('summary', 'N/A')}")
        print(f"  Type: {solution.get('solution_type', 'Unknown')}")
        print(f"  Files to create/modify: {len(solution.get('files', []))}")

        return {
            "analysis": analysis,
            "solution": solution,
            "timestamp": datetime.now().isoformat()
        }
