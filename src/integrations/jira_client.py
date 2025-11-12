"""
Jira Client for reading and updating tickets
"""

import os
from typing import List, Dict, Optional
from jira import JIRA
from dotenv import load_dotenv
import logging

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


class JiraClient:
    """Client for interacting with Jira API"""

    def __init__(self):
        """Initialize Jira client with credentials from environment"""
        self.jira_url = os.getenv("JIRA_URL")
        self.jira_username = os.getenv("JIRA_USERNAME")
        self.jira_token = os.getenv("JIRA_API_TOKEN")

        if not all([self.jira_url, self.jira_username, self.jira_token]):
            raise ValueError(
                "Missing Jira credentials. Required: JIRA_URL, JIRA_USERNAME, JIRA_API_TOKEN"
            )

        # Initialize JIRA client
        self.client = JIRA(
            server=self.jira_url,
            basic_auth=(self.jira_username, self.jira_token)
        )

        logger.info(f"Connected to Jira: {self.jira_url}")

    def get_bugs_for_engineer(
        self,
        engineer_email: str,
        lookback_hours: int = 24
    ) -> List[Dict]:
        """
        Get bug tickets assigned to a specific engineer.

        Args:
            engineer_email: Engineer's email address
            lookback_hours: How far back to look for tickets

        Returns:
            List of ticket dictionaries
        """
        # Build JQL query
        jql = f"""
            type = Bug AND
            assignee = "{engineer_email}" AND
            status in (Open, "In Progress") AND
            created >= -{lookback_hours}h AND
            labels not in ("auto-analyzed")
        """

        logger.info(f"Searching Jira with JQL: {jql.strip()}")

        # Search for issues
        issues = self.client.search_issues(
            jql,
            maxResults=50,
            fields='summary,description,status,assignee,created,labels,comment,priority'
        )

        # Convert to dictionary format
        tickets = []
        for issue in issues:
            ticket_data = self._parse_issue(issue)
            tickets.append(ticket_data)

        logger.info(f"Found {len(tickets)} tickets for {engineer_email}")
        return tickets

    def get_ticket_by_id(self, ticket_id: str) -> Optional[Dict]:
        """
        Get a specific ticket by ID.

        Args:
            ticket_id: Jira ticket ID (e.g., "PROJ-123")

        Returns:
            Ticket dictionary or None if not found
        """
        try:
            issue = self.client.issue(ticket_id)
            return self._parse_issue(issue)
        except Exception as e:
            logger.error(f"Error fetching ticket {ticket_id}: {e}")
            return None

    def _parse_issue(self, issue) -> Dict:
        """
        Parse Jira issue object into a dictionary.

        Args:
            issue: JIRA issue object

        Returns:
            Dictionary with ticket information
        """
        # Get comments
        comments = []
        for comment in issue.fields.comment.comments:
            comments.append({
                "author": comment.author.displayName,
                "body": comment.body,
                "created": comment.created
            })

        # Get custom fields (if configured)
        custom_fields = {}
        try:
            # Example: pipeline_job_id might be in customfield_10001
            custom_fields['pipeline_job_id'] = getattr(
                issue.fields,
                'customfield_10001',
                None
            )
            custom_fields['databricks_workspace'] = getattr(
                issue.fields,
                'customfield_10002',
                None
            )
        except:
            pass

        # Build ticket dictionary
        ticket = {
            "ticket_id": issue.key,
            "summary": issue.fields.summary,
            "description": issue.fields.description or "",
            "status": issue.fields.status.name,
            "priority": issue.fields.priority.name if issue.fields.priority else "None",
            "assignee": issue.fields.assignee.emailAddress if issue.fields.assignee else None,
            "reporter": issue.fields.reporter.displayName,
            "created": issue.fields.created,
            "updated": issue.fields.updated,
            "labels": issue.fields.labels,
            "comments": comments,
            "custom_fields": custom_fields,
            "url": f"{self.jira_url}/browse/{issue.key}"
        }

        return ticket

    def update_ticket(self, ticket_id: str, comment: str) -> bool:
        """
        Add a comment to a ticket.

        Args:
            ticket_id: Jira ticket ID
            comment: Comment text to add

        Returns:
            True if successful
        """
        try:
            issue = self.client.issue(ticket_id)
            self.client.add_comment(issue, comment)
            logger.info(f"Added comment to {ticket_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating ticket {ticket_id}: {e}")
            return False

    def add_label(self, ticket_id: str, label: str) -> bool:
        """
        Add a label to a ticket.

        Args:
            ticket_id: Jira ticket ID
            label: Label to add

        Returns:
            True if successful
        """
        try:
            issue = self.client.issue(ticket_id)
            current_labels = issue.fields.labels
            if label not in current_labels:
                current_labels.append(label)
                issue.update(fields={"labels": current_labels})
                logger.info(f"Added label '{label}' to {ticket_id}")
            return True
        except Exception as e:
            logger.error(f"Error adding label to {ticket_id}: {e}")
            return False

    def transition_ticket(self, ticket_id: str, transition_name: str) -> bool:
        """
        Transition a ticket to a new status.

        Args:
            ticket_id: Jira ticket ID
            transition_name: Name of transition (e.g., "In Review")

        Returns:
            True if successful
        """
        try:
            issue = self.client.issue(ticket_id)
            transitions = self.client.transitions(issue)

            # Find transition ID by name
            transition_id = None
            for t in transitions:
                if t['name'].lower() == transition_name.lower():
                    transition_id = t['id']
                    break

            if transition_id:
                self.client.transition_issue(issue, transition_id)
                logger.info(f"Transitioned {ticket_id} to {transition_name}")
                return True
            else:
                logger.warning(f"Transition '{transition_name}' not found for {ticket_id}")
                return False

        except Exception as e:
            logger.error(f"Error transitioning {ticket_id}: {e}")
            return False


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Initialize client
    client = JiraClient()

    # Get bugs for an engineer
    print("Fetching bugs for engineer...")
    tickets = client.get_bugs_for_engineer(
        engineer_email="engineer@company.com",
        lookback_hours=24
    )

    print(f"\nFound {len(tickets)} tickets:")
    for ticket in tickets:
        print(f"\n📋 {ticket['ticket_id']}: {ticket['summary']}")
        print(f"   Status: {ticket['status']}")
        print(f"   Priority: {ticket['priority']}")
        print(f"   URL: {ticket['url']}")
