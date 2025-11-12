# Reading Jira Tickets: Local vs Databricks

This guide shows you exactly how to read Jira tickets in both environments with working code examples.

## Table of Contents
1. [Prerequisites](#prerequisites)
2. [Local Environment](#local-environment)
3. [Databricks Environment](#databricks-environment)
4. [Common Patterns](#common-patterns)
5. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### Get Jira API Credentials

1. **Generate API Token**:
   - Go to: https://id.atlassian.com/manage-profile/security/api-tokens
   - Click "Create API token"
   - Give it a name (e.g., "Pipeline Debugger")
   - Copy the token immediately (you won't see it again)

2. **Find Your Jira URL**:
   - Cloud: `https://your-company.atlassian.net`
   - Server: `https://jira.your-company.com`

3. **Get Your Email** (used as username for Atlassian Cloud):
   - The email associated with your Jira account

---

## Local Environment

### Option 1: Using the `jira` Python Library (Recommended)

#### Installation
```bash
pip install jira
```

#### Basic Usage

**Create a Jira client module**: `src/integrations/jira_client.py`

```python
"""
Jira Client for reading tickets
"""

import os
from typing import List, Dict, Optional
from jira import JIRA
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class JiraClient:
    """Client for interacting with Jira API"""

    def __init__(self):
        """Initialize Jira client with credentials from environment"""
        self.jira_url = os.getenv("JIRA_URL")
        self.jira_username = os.getenv("JIRA_USERNAME")  # Email for cloud
        self.jira_token = os.getenv("JIRA_API_TOKEN")

        if not all([self.jira_url, self.jira_username, self.jira_token]):
            raise ValueError("Missing Jira credentials in environment variables")

        # Initialize JIRA client
        self.client = JIRA(
            server=self.jira_url,
            basic_auth=(self.jira_username, self.jira_token)
        )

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
            created >= -{lookback_hours}h
        """

        # Search for issues
        issues = self.client.search_issues(
            jql,
            maxResults=50,  # Adjust as needed
            fields='summary,description,status,assignee,created,labels,comment'
        )

        # Convert to dictionary format
        tickets = []
        for issue in issues:
            ticket_data = self._parse_issue(issue)
            tickets.append(ticket_data)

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
            print(f"Error fetching ticket {ticket_id}: {e}")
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
            return True
        except Exception as e:
            print(f"Error updating ticket {ticket_id}: {e}")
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
            return True
        except Exception as e:
            print(f"Error adding label to {ticket_id}: {e}")
            return False


# Example usage
if __name__ == "__main__":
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

    # Get specific ticket
    if tickets:
        ticket_id = tickets[0]['ticket_id']
        print(f"\n\nFetching details for {ticket_id}...")
        ticket = client.get_ticket_by_id(ticket_id)
        print(f"Description: {ticket['description'][:200]}...")
        print(f"Comments: {len(ticket['comments'])}")
```

#### Configuration (.env)

```bash
# .env
JIRA_URL=https://your-company.atlassian.net
JIRA_USERNAME=your-email@company.com
JIRA_API_TOKEN=your_jira_api_token_here
```

#### Test the Connection

**Create**: `scripts/test_jira.py`

```python
"""
Test script for Jira connection
"""

from src.integrations.jira_client import JiraClient


def test_connection():
    """Test Jira connection and print some tickets"""
    try:
        print("🔗 Connecting to Jira...")
        client = JiraClient()

        print("✅ Connected successfully!\n")

        # Test: Get current user
        current_user = client.client.current_user()
        print(f"👤 Logged in as: {current_user}")

        # Test: Search for recent bugs
        print("\n🔍 Searching for recent bugs...")
        jql = "type = Bug AND created >= -7d ORDER BY created DESC"
        issues = client.client.search_issues(jql, maxResults=5)

        print(f"\n📋 Found {len(issues)} recent bugs:")
        for issue in issues:
            print(f"   - {issue.key}: {issue.fields.summary}")

        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


if __name__ == "__main__":
    test_connection()
```

Run it:
```bash
python scripts/test_jira.py
```

### Option 2: Using Direct REST API

If you prefer raw HTTP requests:

```python
"""
Jira client using direct REST API calls
"""

import os
import requests
from typing import List, Dict
from dotenv import load_dotenv

load_dotenv()


class JiraRestClient:
    """Jira client using REST API"""

    def __init__(self):
        self.jira_url = os.getenv("JIRA_URL")
        self.jira_username = os.getenv("JIRA_USERNAME")
        self.jira_token = os.getenv("JIRA_API_TOKEN")

        # Base API URL
        self.api_url = f"{self.jira_url}/rest/api/3"

        # Session with authentication
        self.session = requests.Session()
        self.session.auth = (self.jira_username, self.jira_token)
        self.session.headers.update({
            "Accept": "application/json",
            "Content-Type": "application/json"
        })

    def search_issues(self, jql: str, max_results: int = 50) -> List[Dict]:
        """Search issues using JQL"""
        url = f"{self.api_url}/search"

        params = {
            "jql": jql,
            "maxResults": max_results,
            "fields": "summary,description,status,assignee,created,labels"
        }

        response = self.session.get(url, params=params)
        response.raise_for_status()

        data = response.json()
        return data.get("issues", [])

    def get_issue(self, issue_key: str) -> Dict:
        """Get a single issue by key"""
        url = f"{self.api_url}/issue/{issue_key}"

        response = self.session.get(url)
        response.raise_for_status()

        return response.json()


# Example usage
if __name__ == "__main__":
    client = JiraRestClient()

    # Search for bugs
    jql = 'type = Bug AND status = Open'
    issues = client.search_issues(jql, max_results=10)

    print(f"Found {len(issues)} issues:")
    for issue in issues:
        print(f"- {issue['key']}: {issue['fields']['summary']}")
```

---

## Databricks Environment

### Option 1: Using Databricks Secrets + jira Library

**Step 1: Store secrets in Databricks**

```bash
# From your terminal (requires Databricks CLI)
databricks secrets create-scope --scope pipeline-debugger

databricks secrets put --scope pipeline-debugger --key jira-url
# Enter: https://your-company.atlassian.net

databricks secrets put --scope pipeline-debugger --key jira-username
# Enter: your-email@company.com

databricks secrets put --scope pipeline-debugger --key jira-token
# Enter: your_jira_api_token
```

**Step 2: Install library on cluster**

In Databricks:
1. Go to your cluster
2. Click "Libraries" tab
3. Click "Install New"
4. Select "PyPI"
5. Enter: `jira`
6. Click "Install"

**Step 3: Create Jira client notebook**

**Notebook**: `notebooks/utils/jira_client.py`

```python
# Databricks notebook source

"""
Jira Client for Databricks
"""

from jira import JIRA
from typing import List, Dict


class DatabricksJiraClient:
    """Jira client that uses Databricks secrets"""

    def __init__(self):
        """Initialize with Databricks secrets"""
        # Get secrets from Databricks
        self.jira_url = dbutils.secrets.get(
            scope="pipeline-debugger",
            key="jira-url"
        )
        self.jira_username = dbutils.secrets.get(
            scope="pipeline-debugger",
            key="jira-username"
        )
        self.jira_token = dbutils.secrets.get(
            scope="pipeline-debugger",
            key="jira-token"
        )

        # Initialize JIRA client
        self.client = JIRA(
            server=self.jira_url,
            basic_auth=(self.jira_username, self.jira_token)
        )

        print(f"✅ Connected to Jira: {self.jira_url}")

    def get_bugs_for_engineer(self, engineer_email: str) -> List[Dict]:
        """Get bugs assigned to engineer"""
        jql = f"""
            type = Bug AND
            assignee = "{engineer_email}" AND
            status in (Open, "In Progress") AND
            created >= -24h
        """

        issues = self.client.search_issues(jql, maxResults=50)

        tickets = []
        for issue in issues:
            tickets.append({
                "ticket_id": issue.key,
                "summary": issue.fields.summary,
                "description": issue.fields.description or "",
                "status": issue.fields.status.name,
                "assignee": issue.fields.assignee.emailAddress if issue.fields.assignee else None,
                "created": issue.fields.created,
                "url": f"{self.jira_url}/browse/{issue.key}"
            })

        return tickets

    def get_ticket(self, ticket_id: str) -> Dict:
        """Get specific ticket"""
        issue = self.client.issue(ticket_id)

        # Get comments
        comments = []
        for comment in issue.fields.comment.comments:
            comments.append({
                "author": comment.author.displayName,
                "body": comment.body,
                "created": comment.created
            })

        return {
            "ticket_id": issue.key,
            "summary": issue.fields.summary,
            "description": issue.fields.description or "",
            "status": issue.fields.status.name,
            "priority": issue.fields.priority.name if issue.fields.priority else "None",
            "assignee": issue.fields.assignee.emailAddress if issue.fields.assignee else None,
            "reporter": issue.fields.reporter.displayName,
            "created": issue.fields.created,
            "labels": issue.fields.labels,
            "comments": comments,
            "url": f"{self.jira_url}/browse/{issue.key}"
        }

# COMMAND ----------

# Test the client
if __name__ == "__main__":
    client = DatabricksJiraClient()

    # Test: get bugs for an engineer
    tickets = client.get_bugs_for_engineer("engineer@company.com")

    print(f"\n📋 Found {len(tickets)} tickets:")
    for ticket in tickets:
        print(f"   {ticket['ticket_id']}: {ticket['summary']}")
```

**Step 4: Use in your main notebook**

**Notebook**: `notebooks/ticket_poller.py`

```python
# Databricks notebook source

"""
Ticket Poller - Runs every 5 minutes
"""

# COMMAND ----------

# Import the Jira client
from utils.jira_client import DatabricksJiraClient

# COMMAND ----------

# Configuration
MONITORED_ENGINEERS = [
    "engineer1@company.com",
    "engineer2@company.com"
]

# COMMAND ----------

# Initialize client
jira_client = DatabricksJiraClient()

# COMMAND ----------

# Poll for tickets
new_tickets = []

for engineer_email in MONITORED_ENGINEERS:
    print(f"🔍 Checking tickets for {engineer_email}...")

    tickets = jira_client.get_bugs_for_engineer(engineer_email)

    for ticket in tickets:
        # Check if we've already processed this ticket
        existing = spark.sql(f"""
            SELECT COUNT(*) as count
            FROM pipeline_debugger.workflows
            WHERE ticket_id = '{ticket['ticket_id']}'
        """).collect()[0]['count']

        if existing == 0:
            new_tickets.append(ticket)
            print(f"   📋 New ticket: {ticket['ticket_id']}")

# COMMAND ----------

# Store new tickets
if new_tickets:
    # Convert to DataFrame
    from pyspark.sql.types import StructType, StructField, StringType

    schema = StructType([
        StructField("ticket_id", StringType(), True),
        StructField("summary", StringType(), True),
        StructField("engineer_email", StringType(), True),
        StructField("created", StringType(), True)
    ])

    ticket_rows = [(t['ticket_id'], t['summary'], t['assignee'], t['created'])
                   for t in new_tickets]

    df = spark.createDataFrame(ticket_rows, schema)

    # Save to Delta table
    df.write.format("delta").mode("append").saveAsTable("pipeline_debugger.pending_tickets")

    print(f"\n✅ Queued {len(new_tickets)} tickets for processing")
else:
    print("\nℹ️  No new tickets found")
```

### Option 2: Databricks Community Edition (No Secrets API)

If using Community Edition, store credentials as environment variables:

**Step 1: Set environment variables on cluster**

1. Go to cluster configuration
2. Click "Advanced Options"
3. Click "Spark" tab
4. Add environment variables:

```
JIRA_URL=https://your-company.atlassian.net
JIRA_USERNAME=your-email@company.com
JIRA_API_TOKEN=your_token_here
```

**Step 2: Read from environment in notebook**

```python
# Databricks notebook source

import os
from jira import JIRA

# Get from environment variables
jira_url = os.getenv("JIRA_URL")
jira_username = os.getenv("JIRA_USERNAME")
jira_token = os.getenv("JIRA_API_TOKEN")

# Initialize client
jira_client = JIRA(
    server=jira_url,
    basic_auth=(jira_username, jira_token)
)

# Use it
jql = 'type = Bug AND status = Open'
issues = jira_client.search_issues(jql)

for issue in issues:
    print(f"{issue.key}: {issue.fields.summary}")
```

---

## Common Patterns

### Pattern 1: Find Tickets with Specific Labels

```python
# Local or Databricks
jql = """
    type = Bug AND
    labels in ("databricks", "pipeline") AND
    status = Open
"""

issues = jira_client.search_issues(jql)
```

### Pattern 2: Find Tickets with Confluence Links

```python
def find_confluence_links(ticket: Dict) -> List[str]:
    """Extract Confluence URLs from ticket description"""
    import re

    description = ticket.get('description', '')

    # Pattern for Confluence URLs
    pattern = r'https?://[^/]+/wiki/spaces/[^\s]+'

    links = re.findall(pattern, description)
    return links


# Usage
ticket = jira_client.get_ticket("PROJ-123")
confluence_links = find_confluence_links(ticket)

print(f"Found {len(confluence_links)} Confluence links:")
for link in confluence_links:
    print(f"  - {link}")
```

### Pattern 3: Get Custom Fields

```python
# If you have custom fields (e.g., pipeline_job_id)

# Local
issue = jira_client.client.issue("PROJ-123")
pipeline_job_id = getattr(issue.fields, 'customfield_10001', None)

# Or more robust:
def get_custom_field(issue, field_name: str):
    """Get custom field by name or ID"""
    # Get all fields
    all_fields = jira_client.client.fields()

    # Find field ID by name
    field_id = None
    for field in all_fields:
        if field['name'] == field_name:
            field_id = field['id']
            break

    if field_id:
        return getattr(issue.fields, field_id, None)

    return None


# Usage
issue = jira_client.client.issue("PROJ-123")
pipeline_job_id = get_custom_field(issue, "Pipeline Job ID")
```

### Pattern 4: Filter Already Processed Tickets

```python
def get_unprocessed_tickets(jira_client, engineer_email: str) -> List[Dict]:
    """Get tickets that haven't been processed yet"""

    # Get all bug tickets
    tickets = jira_client.get_bugs_for_engineer(engineer_email)

    # Filter out tickets with "auto-analyzed" label
    unprocessed = [
        t for t in tickets
        if "auto-analyzed" not in t.get('labels', [])
    ]

    return unprocessed
```

---

## Troubleshooting

### Issue: Authentication Failed

**Error**: `401 Unauthorized`

**Solutions**:
1. Verify your API token is correct
2. For Atlassian Cloud, username must be email address
3. Check if API token has expired (regenerate if needed)
4. Verify Jira URL is correct

**Test authentication**:
```python
import requests

url = "https://your-company.atlassian.net/rest/api/3/myself"
auth = ("your-email@company.com", "your_token")

response = requests.get(url, auth=auth)
print(f"Status: {response.status_code}")
print(response.json())
```

### Issue: JQL Query Returns No Results

**Debug JQL query**:
```python
# Print the exact JQL being used
jql = f'type = Bug AND assignee = "{email}"'
print(f"JQL: {jql}")

# Test in Jira UI: Jira → Filters → Advanced Search
# Copy/paste your JQL to see what results it returns
```

### Issue: Custom Fields Not Found

**List all custom fields**:
```python
# Local
all_fields = jira_client.client.fields()

print("Custom Fields:")
for field in all_fields:
    if field['custom']:
        print(f"  {field['name']}: {field['id']}")
```

### Issue: Rate Limiting

**Error**: `429 Too Many Requests`

**Solutions**:
```python
import time
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=60)
)
def search_with_retry(jira_client, jql):
    """Search with automatic retry on rate limits"""
    return jira_client.search_issues(jql)
```

### Issue: Databricks Can't Reach Jira

**Check network connectivity**:
```python
# Databricks notebook
import requests

try:
    response = requests.get("https://your-company.atlassian.net")
    print(f"✅ Can reach Jira: {response.status_code}")
except Exception as e:
    print(f"❌ Cannot reach Jira: {e}")
    print("Check: Network security groups, VPC settings")
```

---

## Complete Example: Ticket Poller

**Local version**: `src/ticket_poller.py`

```python
"""
Ticket poller - checks for new bugs every 5 minutes
"""

import time
from datetime import datetime
from src.integrations.jira_client import JiraClient


def poll_and_process():
    """Poll Jira for new tickets and trigger processing"""

    client = JiraClient()

    MONITORED_ENGINEERS = [
        "engineer1@company.com",
        "engineer2@company.com"
    ]

    while True:
        print(f"\n🔍 Polling Jira at {datetime.now()}")

        for engineer_email in MONITORED_ENGINEERS:
            try:
                tickets = client.get_bugs_for_engineer(engineer_email)

                print(f"   Found {len(tickets)} tickets for {engineer_email}")

                for ticket in tickets:
                    # Check if already processed (has label)
                    if "auto-analyzed" not in ticket['labels']:
                        print(f"   📋 Processing {ticket['ticket_id']}")

                        # TODO: Trigger orchestrator
                        # orchestrator.run_pipeline(ticket['ticket_id'])

            except Exception as e:
                print(f"   ❌ Error polling for {engineer_email}: {e}")

        # Wait 5 minutes
        print(f"\n⏳ Sleeping for 5 minutes...")
        time.sleep(300)


if __name__ == "__main__":
    poll_and_process()
```

**Databricks version**: See notebook examples above

---

## Summary

| Feature | Local | Databricks |
|---------|-------|------------|
| **Library** | `pip install jira` | Install on cluster |
| **Auth** | .env file | dbutils.secrets or env vars |
| **Code** | Nearly identical | Nearly identical |
| **Testing** | `python script.py` | Run notebook |

**Key Takeaway**: The Jira API works the same way from both environments! The only differences are:
- How you store credentials (`.env` vs `dbutils.secrets`)
- How you run the code (Python script vs notebook)

Need help with the next step? Let me know!
