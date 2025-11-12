"""
Documentation Generator Agent - Agent 5

Creates comprehensive documentation and updates Jira tickets.
"""

from typing import Dict, Any
import logging
from datetime import datetime
from src.agents.base_agent import LLMAgent
from src.integrations.jira_client import JiraClient

logger = logging.getLogger(__name__)


class DocumentationGeneratorAgent(LLMAgent):
    """
    Agent that generates documentation and updates tickets.

    Responsibilities:
    1. Synthesize information from all previous agents
    2. Generate comprehensive debugging report
    3. Create engineer review checklist
    4. Update Jira ticket with findings
    5. Add appropriate labels
    """

    def __init__(
        self,
        llm_client,
        jira_client: JiraClient,
        config: Dict = None
    ):
        """
        Initialize Documentation Generator Agent.

        Args:
            llm_client: LLM client instance
            jira_client: Jira client instance
            config: Agent configuration
        """
        super().__init__(
            name="DocumentationGeneratorAgent",
            llm_client=llm_client,
            config=config
        )

        self.jira_client = jira_client
        self.auto_update_jira = self.get_config("auto_update_jira", True)

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute documentation generation.

        Args:
            input_data: Combined outputs from all previous agents

        Returns:
            Dictionary with:
            - documentation: Generated documentation
            - jira_update: Jira update status
            - engineer_checklist: Review items
            - decision_support: Recommendations
        """
        logger.info("Starting documentation generation")

        # Extract key information
        ticket_id = input_data.get("ticket_summary", {}).get("ticket_id", "UNKNOWN")

        # Step 1: Generate comprehensive documentation
        documentation = self._generate_documentation(input_data)

        # Step 2: Create engineer checklist
        checklist = self._create_engineer_checklist(input_data)

        # Step 3: Generate decision support
        decision_support = self._generate_decision_support(input_data)

        # Step 4: Update Jira ticket
        jira_update = None
        if self.auto_update_jira:
            jira_update = self._update_jira_ticket(ticket_id, documentation, decision_support)

        # Build output
        output = {
            "documentation": documentation,
            "jira_update": jira_update,
            "engineer_checklist": checklist,
            "decision_support": decision_support,
            "summary": self._create_summary(input_data)
        }

        logger.info(f"Documentation generated for {ticket_id}")

        return output

    def _generate_documentation(self, context: Dict) -> Dict:
        """
        Generate comprehensive documentation using LLM.

        Args:
            context: Full context from all agents

        Returns:
            Documentation dictionary
        """
        user_prompt = f"""
Generate a comprehensive debugging report based on this analysis:

TICKET INFORMATION:
{self._format_ticket_info(context.get('ticket_summary', {}))}

CONTEXT ANALYSIS:
{context.get('llm_analysis', {}).get('problem_summary', 'N/A')}

PIPELINE INFORMATION:
{self._format_pipeline_info(context.get('pipeline_info', {}))}

ROOT CAUSE:
{context.get('root_cause_analysis', {}).get('primary_cause', 'N/A')}

EXPLANATION:
{context.get('root_cause_analysis', {}).get('explanation', 'N/A')}

SOLUTION IMPLEMENTED:
{context.get('solution_summary', {}).get('approach', 'N/A')}

CODE REVIEW STATUS:
{context.get('approval_decision', {}).get('status', 'N/A')}

Create a professional debugging report in Markdown format with these sections:
1. Executive Summary (2-3 sentences)
2. Issue Details
3. Root Cause Analysis
4. Proposed Solution
5. Code Review Results
6. Engineer Action Items
7. Deployment Recommendations

Provide in JSON format:
{{
    "title": "Report title",
    "executive_summary": "Brief summary",
    "sections": [
        {{
            "heading": "Section name",
            "content": "Section content in markdown"
        }}
    ]
}}
"""

        system_prompt = """You are a technical writer creating documentation for engineers.
Write clear, concise, and professional reports that help engineers make informed decisions."""

        doc = self.generate_structured(
            user_prompt=user_prompt,
            system_prompt=system_prompt
        )

        # Convert to markdown
        markdown = self._convert_to_markdown(doc)

        return {
            "title": doc.get("title", "Pipeline Debugging Report"),
            "executive_summary": doc.get("executive_summary", ""),
            "markdown": markdown,
            "generated_at": datetime.utcnow().isoformat()
        }

    def _create_engineer_checklist(self, context: Dict) -> Dict:
        """
        Create checklist for engineer review.

        Args:
            context: Full context

        Returns:
            Checklist dictionary
        """
        checklist_items = [
            {
                "item": "Review root cause analysis for accuracy",
                "status": "PENDING",
                "priority": "HIGH"
            },
            {
                "item": "Validate proposed code changes",
                "status": "PENDING",
                "priority": "HIGH"
            },
            {
                "item": "Review code review findings",
                "status": "PENDING",
                "priority": "MEDIUM"
            },
            {
                "item": "Test fix in development environment",
                "status": "PENDING",
                "priority": "HIGH"
            }
        ]

        # Add deployment item if code review passed
        if context.get("approval_decision", {}).get("status") in ["APPROVED", "APPROVED_WITH_SUGGESTIONS"]:
            checklist_items.append({
                "item": "Approve deployment to production",
                "status": "PENDING",
                "priority": "HIGH"
            })

        return {
            "items": checklist_items,
            "total": len(checklist_items),
            "completed": 0
        }

    def _generate_decision_support(self, context: Dict) -> Dict:
        """
        Generate decision support information.

        Args:
            context: Full context

        Returns:
            Decision support dictionary
        """
        # Aggregate confidence scores
        root_cause_severity = context.get("root_cause_analysis", {}).get("severity", "medium")
        review_status = context.get("approval_decision", {}).get("status", "UNKNOWN")
        review_confidence = context.get("approval_decision", {}).get("confidence", 0.5)

        # Determine recommendation
        if review_status == "APPROVED" and root_cause_severity == "low":
            recommended_action = "APPROVE_AND_DEPLOY"
            risk_level = "LOW"
        elif review_status == "APPROVED_WITH_SUGGESTIONS":
            recommended_action = "APPROVE_WITH_MONITORING"
            risk_level = "MEDIUM"
        else:
            recommended_action = "MANUAL_REVIEW_REQUIRED"
            risk_level = "HIGH"

        return {
            "confidence_level": "HIGH" if review_confidence > 0.8 else "MEDIUM" if review_confidence > 0.5 else "LOW",
            "risk_assessment": risk_level,
            "recommended_action": recommended_action,
            "deployment_recommendation": {
                "environment_sequence": ["dev", "staging", "production"],
                "validation_steps": [
                    "Run unit tests",
                    "Test with sample data",
                    "Monitor metrics for 24 hours in staging"
                ],
                "rollback_criteria": [
                    "Error rate increases by >10%",
                    "Data loss detected",
                    "Performance degradation >20%"
                ]
            }
        }

    def _update_jira_ticket(
        self,
        ticket_id: str,
        documentation: Dict,
        decision_support: Dict
    ) -> Dict:
        """
        Update Jira ticket with findings.

        Args:
            ticket_id: Jira ticket ID
            documentation: Generated documentation
            decision_support: Decision support info

        Returns:
            Update status
        """
        try:
            # Create comment
            comment = f"""
*Automated Analysis Complete*

{documentation.get('executive_summary', '')}

*Root Cause*: See full report below

*Recommendation*: {decision_support.get('recommended_action', 'Review required')}
*Risk Level*: {decision_support.get('risk_assessment', 'Medium')}

---
Full debugging report has been generated by the Pipeline Debugging Agent.
Please review the analysis and code changes before deploying.
"""

            # Add comment
            self.jira_client.update_ticket(ticket_id, comment)

            # Add labels
            self.jira_client.add_label(ticket_id, "auto-analyzed")

            if decision_support.get("recommended_action") == "APPROVE_AND_DEPLOY":
                self.jira_client.add_label(ticket_id, "fix-ready")

            logger.info(f"Updated Jira ticket {ticket_id}")

            return {
                "updated": True,
                "ticket_id": ticket_id,
                "comment_added": True,
                "labels_added": ["auto-analyzed"]
            }

        except Exception as e:
            logger.error(f"Failed to update Jira: {e}")
            return {
                "updated": False,
                "error": str(e)
            }

    def _create_summary(self, context: Dict) -> Dict:
        """
        Create a brief summary of the entire process.

        Args:
            context: Full context

        Returns:
            Summary dictionary
        """
        return {
            "ticket_id": context.get("ticket_summary", {}).get("ticket_id", "UNKNOWN"),
            "status": "COMPLETED",
            "root_cause_found": bool(context.get("root_cause_analysis", {}).get("primary_cause")),
            "solution_generated": bool(context.get("solution_summary")),
            "code_reviewed": bool(context.get("approval_decision")),
            "branch_created": context.get("gitlab_details", {}).get("branch_name"),
            "recommendation": context.get("decision_support", {}).get("recommended_action", "REVIEW")
        }

    def _format_ticket_info(self, ticket_summary: Dict) -> str:
        """Format ticket information for prompt."""
        return f"""
Ticket ID: {ticket_summary.get('ticket_id', 'N/A')}
Title: {ticket_summary.get('title', 'N/A')}
Priority: {ticket_summary.get('priority', 'N/A')}
Status: {ticket_summary.get('status', 'N/A')}
"""

    def _format_pipeline_info(self, pipeline_info: Dict) -> str:
        """Format pipeline information for prompt."""
        if not pipeline_info:
            return "Pipeline information not available"

        return f"""
Job: {pipeline_info.get('job_name', 'N/A')}
Run ID: {pipeline_info.get('run_id', 'N/A')}
Status: {pipeline_info.get('state_message', 'N/A')}
"""

    def _convert_to_markdown(self, doc: Dict) -> str:
        """
        Convert documentation dictionary to markdown.

        Args:
            doc: Documentation dictionary

        Returns:
            Markdown string
        """
        markdown = f"# {doc.get('title', 'Debugging Report')}\n\n"
        markdown += f"**Generated**: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}\n\n"
        markdown += f"## Executive Summary\n\n{doc.get('executive_summary', '')}\n\n"

        for section in doc.get("sections", []):
            markdown += f"## {section.get('heading', '')}\n\n"
            markdown += f"{section.get('content', '')}\n\n"

        return markdown

    def _get_system_prompt(self) -> str:
        """Get system prompt for this agent."""
        return """You are a technical writer creating debugging documentation for engineers.
Create clear, actionable reports that help engineers make informed decisions."""


# Example usage
if __name__ == "__main__":
    import os
    from dotenv import load_dotenv
    from src.integrations.llm_client import LLMClient

    logging.basicConfig(level=logging.INFO)
    load_dotenv()

    # Initialize clients
    llm_client = LLMClient()
    jira_client = JiraClient()

    # Initialize agent
    agent = DocumentationGeneratorAgent(
        llm_client=llm_client,
        jira_client=jira_client
    )

    # Test with mock data
    mock_input = {
        "ticket_summary": {
            "ticket_id": "PROJ-123",
            "title": "Pipeline failing",
            "priority": "High"
        },
        "llm_analysis": {
            "problem_summary": "Data validation failure in user_id column"
        },
        "root_cause_analysis": {
            "primary_cause": "Type mismatch",
            "explanation": "Pipeline expects INT but receives STRING"
        },
        "solution_summary": {
            "approach": "Add type casting in validation"
        },
        "approval_decision": {
            "status": "APPROVED",
            "confidence": 0.9
        }
    }

    try:
        result = agent.safe_execute(mock_input)

        print("\n" + "="*60)
        print("DOCUMENTATION GENERATION RESULT")
        print("="*60)

        print(f"\n📄 Title: {result['documentation']['title']}")
        print(f"\n📝 Summary: {result['documentation']['executive_summary'][:200]}...")
        print(f"\n✅ Jira Updated: {result['jira_update'].get('updated', False)}")

    except Exception as e:
        print(f"\n❌ Error: {e}")
