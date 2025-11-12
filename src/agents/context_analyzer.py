"""
Context Analyzer Agent - Agent 1

Reads Jira tickets and linked Confluence documentation to understand the problem context.
"""

from typing import Dict, Any
import re
import logging
from src.agents.base_agent import LLMAgent
from src.integrations.jira_client import JiraClient

logger = logging.getLogger(__name__)


class ContextAnalyzerAgent(LLMAgent):
    """
    Agent that analyzes Jira tickets and Confluence docs to understand problem context.

    Responsibilities:
    1. Read Jira ticket content
    2. Extract Confluence links from ticket
    3. Read linked Confluence documentation
    4. Use LLM to analyze and summarize the issue
    5. Provide structured guidance for debugging
    """

    def __init__(self, llm_client, jira_client: JiraClient, config: Dict = None):
        """
        Initialize Context Analyzer Agent.

        Args:
            llm_client: LLM client instance
            jira_client: Jira client instance
            config: Agent configuration
        """
        super().__init__(
            name="ContextAnalyzerAgent",
            llm_client=llm_client,
            config=config
        )

        self.jira_client = jira_client

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute context analysis.

        Args:
            input_data: Must contain 'ticket_id'

        Returns:
            Dictionary with:
            - ticket_summary: Ticket information
            - issue_description: Detailed description
            - confluence_context: Relevant documentation (if found)
            - llm_analysis: LLM's analysis of the problem
            - debugging_guidance: Structured guidance for next agent
        """
        # Validate input
        self.validate_input(input_data, required_fields=["ticket_id"])

        ticket_id = input_data["ticket_id"]
        logger.info(f"Analyzing context for ticket: {ticket_id}")

        # Step 1: Fetch Jira ticket
        ticket_data = self.jira_client.get_ticket_by_id(ticket_id)

        if not ticket_data:
            raise ValueError(f"Ticket {ticket_id} not found")

        # Step 2: Extract Confluence links
        confluence_links = self._extract_confluence_links(ticket_data)

        # Step 3: Fetch Confluence documentation (placeholder for now)
        confluence_context = self._fetch_confluence_docs(confluence_links)

        # Step 4: Use LLM to analyze the problem
        llm_analysis = self._analyze_with_llm(ticket_data, confluence_context)

        # Step 5: Generate debugging guidance
        debugging_guidance = self._generate_guidance(ticket_data, llm_analysis)

        # Build output
        output = {
            "ticket_summary": {
                "ticket_id": ticket_data["ticket_id"],
                "title": ticket_data["summary"],
                "priority": ticket_data["priority"],
                "status": ticket_data["status"],
                "assignee": ticket_data["assignee"],
                "created": ticket_data["created"],
                "labels": ticket_data["labels"],
                "url": ticket_data["url"]
            },
            "issue_description": ticket_data["description"],
            "confluence_context": confluence_context,
            "llm_analysis": llm_analysis,
            "debugging_guidance": debugging_guidance
        }

        logger.info(f"Context analysis complete for {ticket_id}")

        return output

    def _extract_confluence_links(self, ticket_data: Dict) -> list:
        """
        Extract Confluence URLs from ticket description and comments.

        Args:
            ticket_data: Ticket dictionary

        Returns:
            List of Confluence URLs
        """
        confluence_links = []

        # Pattern for Confluence URLs
        # Examples:
        # - https://confluence.company.com/display/SPACE/Page+Title
        # - https://confluence.company.com/pages/viewpage.action?pageId=123456
        pattern = r'https?://[^/\s]+/(?:display|wiki|pages)/[^\s]+'

        # Search in description
        description = ticket_data.get("description", "")
        links_in_desc = re.findall(pattern, description)
        confluence_links.extend(links_in_desc)

        # Search in comments
        for comment in ticket_data.get("comments", []):
            links_in_comment = re.findall(pattern, comment["body"])
            confluence_links.extend(links_in_comment)

        # Remove duplicates
        confluence_links = list(set(confluence_links))

        logger.info(f"Found {len(confluence_links)} Confluence links")

        return confluence_links

    def _fetch_confluence_docs(self, confluence_links: list) -> Dict:
        """
        Fetch content from Confluence pages.

        Args:
            confluence_links: List of Confluence URLs

        Returns:
            Dictionary with Confluence context
        """
        # TODO: Implement actual Confluence API integration
        # For now, return placeholder

        if not confluence_links:
            return {
                "has_documentation": False,
                "pages": []
            }

        logger.info("Confluence integration not yet implemented, returning placeholder")

        return {
            "has_documentation": True,
            "pages": [
                {
                    "url": link,
                    "title": "Documentation (to be fetched)",
                    "content": "Confluence integration pending implementation"
                }
                for link in confluence_links[:5]  # Limit to 5 docs
            ]
        }

    def _analyze_with_llm(
        self,
        ticket_data: Dict,
        confluence_context: Dict
    ) -> Dict:
        """
        Use LLM to analyze the problem.

        Args:
            ticket_data: Jira ticket data
            confluence_context: Confluence documentation

        Returns:
            Dictionary with LLM analysis
        """
        # Build prompt
        user_prompt = f"""
Analyze the following Jira bug ticket to understand the problem:

TICKET ID: {ticket_data['ticket_id']}
TITLE: {ticket_data['summary']}
PRIORITY: {ticket_data['priority']}
STATUS: {ticket_data['status']}

DESCRIPTION:
{ticket_data['description'][:2000]}

COMMENTS ({len(ticket_data.get('comments', []))} total):
{self._format_comments(ticket_data.get('comments', [])[:5])}

LABELS: {', '.join(ticket_data.get('labels', []))}

CONFLUENCE DOCUMENTATION:
{self._format_confluence_context(confluence_context)}

Your task:
1. Summarize the core problem in 2-3 sentences
2. Identify likely Databricks components involved (job IDs, cluster names, notebook paths)
3. Extract key technical details and error indicators
4. Suggest what to look for in pipeline logs
5. Identify any mentioned data issues or schema problems

Provide your analysis in JSON format with the following structure:
{{
    "problem_summary": "...",
    "likely_components": ["component1", "component2"],
    "technical_keywords": ["keyword1", "keyword2"],
    "error_indicators": ["error1", "error2"],
    "suggested_log_focus": "...",
    "data_issues": ["issue1", "issue2"]
}}
"""

        system_prompt = """You are an expert bug analyzer specializing in Databricks pipelines and PySpark.
You excel at reading bug reports and identifying the key information needed for debugging.
Focus on extracting specific technical details like job IDs, error messages, and data issues."""

        # Generate structured response
        analysis = self.generate_structured(
            user_prompt=user_prompt,
            system_prompt=system_prompt
        )

        return analysis

    def _generate_guidance(
        self,
        ticket_data: Dict,
        llm_analysis: Dict
    ) -> Dict:
        """
        Generate structured debugging guidance for next agent.

        Args:
            ticket_data: Ticket data
            llm_analysis: LLM analysis

        Returns:
            Debugging guidance dictionary
        """
        guidance = {
            "priority_actions": [
                "Check pipeline logs for mentioned error indicators",
                "Verify data schema if schema issues are mentioned",
                "Review recent code changes if regression is suspected"
            ],
            "search_keywords": llm_analysis.get("technical_keywords", []),
            "expected_components": llm_analysis.get("likely_components", []),
            "context_notes": llm_analysis.get("problem_summary", ""),
            "suggested_log_level": "ERROR" if ticket_data.get("priority") == "High" else "WARN"
        }

        # Add custom field hints if available
        if ticket_data.get("custom_fields", {}).get("pipeline_job_id"):
            guidance["databricks_job_id"] = ticket_data["custom_fields"]["pipeline_job_id"]

        return guidance

    def _format_comments(self, comments: list) -> str:
        """Format comments for LLM prompt."""
        if not comments:
            return "No comments"

        formatted = []
        for comment in comments:
            formatted.append(f"- {comment['author']}: {comment['body'][:200]}...")

        return "\n".join(formatted)

    def _format_confluence_context(self, confluence_context: Dict) -> str:
        """Format Confluence context for LLM prompt."""
        if not confluence_context.get("has_documentation"):
            return "No Confluence documentation linked"

        pages = confluence_context.get("pages", [])
        if not pages:
            return "No Confluence pages found"

        formatted = []
        for page in pages:
            formatted.append(f"- {page['title']}: {page['url']}")

        return "\n".join(formatted)

    def _get_system_prompt(self) -> str:
        """Get system prompt for this agent."""
        return """You are an expert bug analyzer specializing in Databricks pipeline debugging.
Your role is to read Jira tickets, understand the problem context, and provide structured guidance
for debugging. You excel at extracting key technical details from bug reports."""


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
    agent = ContextAnalyzerAgent(
        llm_client=llm_client,
        jira_client=jira_client
    )

    # Test with a real ticket (replace with your ticket ID)
    ticket_id = os.getenv("TEST_JIRA_TICKET_ID", "PROJ-123")

    try:
        result = agent.safe_execute({"ticket_id": ticket_id})

        print("\n" + "="*60)
        print("CONTEXT ANALYSIS RESULT")
        print("="*60)

        print(f"\n📋 Ticket: {result['ticket_summary']['ticket_id']}")
        print(f"Title: {result['ticket_summary']['title']}")
        print(f"Priority: {result['ticket_summary']['priority']}")

        print(f"\n🤖 LLM Analysis:")
        print(f"Problem: {result['llm_analysis'].get('problem_summary', 'N/A')}")

        print(f"\n🎯 Debugging Guidance:")
        print(f"Priority Actions: {result['debugging_guidance']['priority_actions']}")

    except Exception as e:
        print(f"\n❌ Error: {e}")
