# Working with GitLab: Local vs Databricks

This guide shows you how to interact with GitLab repositories from both environments.

## Table of Contents
1. [Prerequisites](#prerequisites)
2. [Local Environment](#local-environment)
3. [Databricks Environment](#databricks-environment)
4. [Common Operations](#common-operations)
5. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### Get GitLab API Token

1. **Generate Personal Access Token**:
   - Go to GitLab: Settings → Access Tokens
   - Name: "Pipeline Debugger"
   - Scopes: `api`, `read_repository`, `write_repository`
   - Click "Create personal access token"
   - Copy the token immediately

2. **Find Your Project ID**:
   - Navigate to your project in GitLab
   - Look under the project name, or
   - Go to Settings → General → Project ID

3. **Note Your GitLab URL**:
   - Cloud: `https://gitlab.com`
   - Self-hosted: `https://gitlab.your-company.com`

---

## Local Environment

### Installation

```bash
pip install python-gitlab
```

### Basic GitLab Client

**Create**: `src/integrations/gitlab_client.py`

```python
"""
GitLab Client for repository operations
"""

import os
import gitlab
from typing import List, Dict, Optional
from dotenv import load_dotenv

load_dotenv()


class GitLabClient:
    """Client for interacting with GitLab API"""

    def __init__(self):
        """Initialize GitLab client with credentials"""
        self.gitlab_url = os.getenv("GITLAB_URL")
        self.gitlab_token = os.getenv("GITLAB_TOKEN")
        self.project_id = os.getenv("GITLAB_PROJECT_ID")

        if not all([self.gitlab_url, self.gitlab_token, self.project_id]):
            raise ValueError("Missing GitLab credentials in environment")

        # Initialize GitLab client
        self.gl = gitlab.Gitlab(
            url=self.gitlab_url,
            private_token=self.gitlab_token
        )

        # Authenticate
        self.gl.auth()

        # Get project
        self.project = self.gl.projects.get(self.project_id)

        print(f"✅ Connected to GitLab project: {self.project.name}")

    def create_branch(
        self,
        branch_name: str,
        ref: str = "main"
    ) -> Dict:
        """
        Create a new branch.

        Args:
            branch_name: Name of the new branch
            ref: Base branch to branch from (default: main)

        Returns:
            Branch information
        """
        try:
            branch = self.project.branches.create({
                'branch': branch_name,
                'ref': ref
            })

            return {
                "name": branch.name,
                "commit": branch.commit['id'],
                "web_url": f"{self.project.web_url}/-/tree/{branch_name}"
            }

        except gitlab.exceptions.GitlabCreateError as e:
            if "already exists" in str(e):
                print(f"ℹ️  Branch {branch_name} already exists")
                branch = self.project.branches.get(branch_name)
                return {
                    "name": branch.name,
                    "commit": branch.commit['id'],
                    "web_url": f"{self.project.web_url}/-/tree/{branch_name}"
                }
            raise

    def get_file_content(
        self,
        file_path: str,
        ref: str = "main"
    ) -> str:
        """
        Get content of a file from repository.

        Args:
            file_path: Path to file in repo
            ref: Branch/tag/commit to read from

        Returns:
            File content as string
        """
        try:
            file_data = self.project.files.get(
                file_path=file_path,
                ref=ref
            )
            # Decode from base64
            import base64
            content = base64.b64decode(file_data.content).decode('utf-8')
            return content

        except gitlab.exceptions.GitlabGetError:
            print(f"⚠️  File not found: {file_path}")
            return None

    def create_or_update_file(
        self,
        file_path: str,
        content: str,
        commit_message: str,
        branch: str
    ) -> Dict:
        """
        Create or update a file in the repository.

        Args:
            file_path: Path where to create/update file
            content: File content
            commit_message: Commit message
            branch: Branch to commit to

        Returns:
            Commit information
        """
        try:
            # Try to get existing file
            existing_file = self.project.files.get(
                file_path=file_path,
                ref=branch
            )

            # File exists, update it
            existing_file.content = content
            existing_file.save(
                branch=branch,
                commit_message=commit_message
            )

            action = "updated"

        except gitlab.exceptions.GitlabGetError:
            # File doesn't exist, create it
            file_data = self.project.files.create({
                'file_path': file_path,
                'branch': branch,
                'content': content,
                'commit_message': commit_message
            })

            action = "created"

        return {
            "action": action,
            "file_path": file_path,
            "branch": branch,
            "commit_message": commit_message
        }

    def create_commit_with_multiple_files(
        self,
        branch: str,
        commit_message: str,
        actions: List[Dict]
    ) -> Dict:
        """
        Create a commit with multiple file changes.

        Args:
            branch: Branch to commit to
            commit_message: Commit message
            actions: List of actions, each like:
                {
                    'action': 'create' | 'update' | 'delete',
                    'file_path': 'path/to/file.py',
                    'content': 'file content'
                }

        Returns:
            Commit information
        """
        commit_data = {
            'branch': branch,
            'commit_message': commit_message,
            'actions': actions
        }

        commit = self.project.commits.create(commit_data)

        return {
            "commit_id": commit.id,
            "commit_message": commit.message,
            "author": commit.author_name,
            "web_url": commit.web_url
        }

    def create_merge_request(
        self,
        source_branch: str,
        target_branch: str,
        title: str,
        description: str
    ) -> Dict:
        """
        Create a merge request.

        Args:
            source_branch: Branch with changes
            target_branch: Branch to merge into
            title: MR title
            description: MR description

        Returns:
            Merge request information
        """
        mr = self.project.mergerequests.create({
            'source_branch': source_branch,
            'target_branch': target_branch,
            'title': title,
            'description': description
        })

        return {
            "mr_id": mr.iid,
            "title": mr.title,
            "web_url": mr.web_url,
            "state": mr.state
        }

    def search_code(
        self,
        search_term: str,
        ref: str = "main"
    ) -> List[Dict]:
        """
        Search for code in repository.

        Args:
            search_term: Term to search for
            ref: Branch to search in

        Returns:
            List of matching files
        """
        results = self.project.search('blobs', search_term, ref=ref)

        matches = []
        for result in results:
            matches.append({
                "filename": result['filename'],
                "path": result['path'],
                "ref": result['ref'],
                "data": result['data'][:500]  # First 500 chars
            })

        return matches


# Example usage
if __name__ == "__main__":
    client = GitLabClient()

    # Create a branch
    print("\n📌 Creating branch...")
    branch_info = client.create_branch(
        branch_name="fix/test-branch",
        ref="main"
    )
    print(f"   Created: {branch_info['name']}")
    print(f"   URL: {branch_info['web_url']}")

    # Get file content
    print("\n📄 Reading README...")
    content = client.get_file_content("README.md")
    if content:
        print(f"   First 100 chars: {content[:100]}...")

    # Create/update file
    print("\n✏️  Creating file...")
    file_info = client.create_or_update_file(
        file_path="test/sample.py",
        content="print('Hello from automated agent!')",
        commit_message="Add sample file",
        branch="fix/test-branch"
    )
    print(f"   {file_info['action'].title()}: {file_info['file_path']}")
```

### Configuration (.env)

```bash
# .env
GITLAB_URL=https://gitlab.com
GITLAB_TOKEN=glpat-your-gitlab-token-here
GITLAB_PROJECT_ID=12345
```

### Test GitLab Connection

**Create**: `scripts/test_gitlab.py`

```python
"""
Test script for GitLab connection
"""

from src.integrations.gitlab_client import GitLabClient


def test_connection():
    """Test GitLab connection"""
    try:
        print("🔗 Connecting to GitLab...")
        client = GitLabClient()

        print(f"✅ Connected to project: {client.project.name}")
        print(f"   Project URL: {client.project.web_url}")

        # List branches
        print("\n🌿 Branches:")
        branches = client.project.branches.list(get_all=False)
        for branch in branches[:5]:
            print(f"   - {branch.name}")

        # List recent commits
        print("\n💾 Recent commits:")
        commits = client.project.commits.list(get_all=False)
        for commit in commits[:5]:
            print(f"   - {commit.short_id}: {commit.title}")

        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


if __name__ == "__main__":
    test_connection()
```

Run it:
```bash
python scripts/test_gitlab.py
```

---

## Databricks Environment

### Setup Secrets

```bash
# Store GitLab credentials in Databricks secrets
databricks secrets put --scope pipeline-debugger --key gitlab-url
# Enter: https://gitlab.com

databricks secrets put --scope pipeline-debugger --key gitlab-token
# Enter: glpat-your-token

databricks secrets put --scope pipeline-debugger --key gitlab-project-id
# Enter: 12345
```

### Install Library on Cluster

1. Go to your Databricks cluster
2. Click "Libraries" → "Install New"
3. Select "PyPI"
4. Enter: `python-gitlab`
5. Click "Install"

### GitLab Client Notebook

**Notebook**: `notebooks/utils/gitlab_client.py`

```python
# Databricks notebook source

"""
GitLab Client for Databricks
"""

import gitlab
from typing import List, Dict


class DatabricksGitLabClient:
    """GitLab client that uses Databricks secrets"""

    def __init__(self):
        """Initialize with Databricks secrets"""
        # Get secrets
        self.gitlab_url = dbutils.secrets.get(
            scope="pipeline-debugger",
            key="gitlab-url"
        )
        self.gitlab_token = dbutils.secrets.get(
            scope="pipeline-debugger",
            key="gitlab-token"
        )
        self.project_id = dbutils.secrets.get(
            scope="pipeline-debugger",
            key="gitlab-project-id"
        )

        # Initialize GitLab client
        self.gl = gitlab.Gitlab(
            url=self.gitlab_url,
            private_token=self.gitlab_token
        )

        self.gl.auth()
        self.project = self.gl.projects.get(self.project_id)

        print(f"✅ Connected to GitLab: {self.project.name}")

    def create_branch(self, branch_name: str, ref: str = "main") -> Dict:
        """Create a new branch"""
        try:
            branch = self.project.branches.create({
                'branch': branch_name,
                'ref': ref
            })

            return {
                "name": branch.name,
                "commit": branch.commit['id'],
                "web_url": f"{self.project.web_url}/-/tree/{branch_name}"
            }

        except gitlab.exceptions.GitlabCreateError as e:
            if "already exists" in str(e):
                branch = self.project.branches.get(branch_name)
                return {
                    "name": branch.name,
                    "commit": branch.commit['id'],
                    "web_url": f"{self.project.web_url}/-/tree/{branch_name}"
                }
            raise

    def commit_file(
        self,
        file_path: str,
        content: str,
        commit_message: str,
        branch: str
    ) -> Dict:
        """Create or update a file"""
        try:
            # Try to get existing file
            existing = self.project.files.get(
                file_path=file_path,
                ref=branch
            )
            existing.content = content
            existing.save(branch=branch, commit_message=commit_message)
            action = "updated"

        except gitlab.exceptions.GitlabGetError:
            # Create new file
            self.project.files.create({
                'file_path': file_path,
                'branch': branch,
                'content': content,
                'commit_message': commit_message
            })
            action = "created"

        return {
            "action": action,
            "file_path": file_path,
            "branch": branch
        }

    def create_merge_request(
        self,
        source_branch: str,
        target_branch: str,
        title: str,
        description: str
    ) -> Dict:
        """Create a merge request"""
        mr = self.project.mergerequests.create({
            'source_branch': source_branch,
            'target_branch': target_branch,
            'title': title,
            'description': description
        })

        return {
            "mr_id": mr.iid,
            "title": mr.title,
            "web_url": mr.web_url
        }


# COMMAND ----------

# Test the client
if __name__ == "__main__":
    client = DatabricksGitLabClient()

    print(f"Project: {client.project.name}")
    print(f"URL: {client.project.web_url}")

    # List branches
    branches = client.project.branches.list(get_all=False)
    print(f"\nBranches: {[b.name for b in branches[:5]]}")
```

### Usage in Main Notebook

**Notebook**: `notebooks/agents/solution_generator.py`

```python
# Databricks notebook source

"""
Solution Generator Agent - Creates code fixes and commits to GitLab
"""

# COMMAND ----------

from utils.gitlab_client import DatabricksGitLabClient

# COMMAND ----------

# Get ticket information (passed as parameter)
dbutils.widgets.text("ticket_id", "")
ticket_id = dbutils.widgets.get("ticket_id")

# COMMAND ----------

# Initialize GitLab client
gitlab_client = DatabricksGitLabClient()

# COMMAND ----------

# Generate solution (placeholder - would use LLM here)
def generate_solution(root_cause_analysis):
    """Generate code fix based on root cause"""

    # TODO: Use LLM to generate actual fix

    return {
        "file_path": "src/pipelines/data_validation.py",
        "content": """
def validate_schema(df):
    # Fixed: Cast user_id to integer to handle string inputs
    from pyspark.sql.functions import col
    from pyspark.sql.types import IntegerType

    df = df.withColumn('user_id', col('user_id').cast(IntegerType()))

    # Validate no nulls after casting
    null_count = df.filter(col('user_id').isNull()).count()
    if null_count > 0:
        raise ValueError(f"Found {null_count} invalid user_id values")

    return df
""",
        "commit_message": f"Fix {ticket_id}: Handle string user_id in validation"
    }

# COMMAND ----------

# Create fix branch
branch_name = f"fix/{ticket_id.lower()}-auto-fix"

print(f"📌 Creating branch: {branch_name}")
branch_info = gitlab_client.create_branch(
    branch_name=branch_name,
    ref="main"
)

print(f"✅ Branch created: {branch_info['web_url']}")

# COMMAND ----------

# Generate and commit fix
solution = generate_solution({})  # Would pass actual root cause

print(f"✏️  Committing fix to {solution['file_path']}")

commit_info = gitlab_client.commit_file(
    file_path=solution['file_path'],
    content=solution['content'],
    commit_message=solution['commit_message'],
    branch=branch_name
)

print(f"✅ File {commit_info['action']}: {commit_info['file_path']}")

# COMMAND ----------

# Create merge request
print(f"🔀 Creating merge request...")

mr_info = gitlab_client.create_merge_request(
    source_branch=branch_name,
    target_branch="main",
    title=f"Fix: {ticket_id} - Auto-generated pipeline fix",
    description=f"""
## Auto-Generated Fix for {ticket_id}

This merge request was automatically generated by the Pipeline Debugging Agent.

### Changes
- Fixed user_id validation to handle string inputs

### Testing
- [ ] Review code changes
- [ ] Run unit tests
- [ ] Test with sample data

**⚠️ Please review carefully before merging**
"""
)

print(f"✅ Merge request created: {mr_info['web_url']}")
print(f"   MR #{mr_info['mr_id']}: {mr_info['title']}")
```

---

## Common Operations

### Operation 1: Create Branch and Commit Multiple Files

```python
def create_fix_with_tests(
    client: GitLabClient,
    ticket_id: str,
    fix_content: str,
    test_content: str
) -> Dict:
    """Create a branch with fix and tests"""

    # Create branch
    branch_name = f"fix/{ticket_id.lower()}"
    client.create_branch(branch_name, ref="main")

    # Commit multiple files
    actions = [
        {
            'action': 'update',
            'file_path': 'src/pipeline.py',
            'content': fix_content
        },
        {
            'action': 'create',
            'file_path': f'tests/test_{ticket_id.lower()}.py',
            'content': test_content
        }
    ]

    commit_info = client.create_commit_with_multiple_files(
        branch=branch_name,
        commit_message=f"Fix {ticket_id}: Pipeline validation issue",
        actions=actions
    )

    return {
        "branch": branch_name,
        "commit_id": commit_info['commit_id'],
        "web_url": commit_info['web_url']
    }
```

### Operation 2: Search for Code Patterns

```python
def find_validation_functions(client: GitLabClient) -> List[str]:
    """Find all validation functions in the codebase"""

    results = client.search_code("def validate_")

    functions = []
    for result in results:
        functions.append({
            "file": result['path'],
            "snippet": result['data'][:200]
        })

    return functions
```

### Operation 3: Read Current Code Before Fixing

```python
def get_code_to_fix(client: GitLabClient, file_path: str) -> str:
    """Read current code that needs to be fixed"""

    current_code = client.get_file_content(file_path, ref="main")

    if not current_code:
        raise FileNotFoundError(f"File not found: {file_path}")

    return current_code


# Use in LLM prompt
current_code = get_code_to_fix(client, "src/pipeline.py")

llm_prompt = f"""
Fix the following code to handle string user_id values:

```python
{current_code}
```

Generate the fixed version:
"""
```

---

## Troubleshooting

### Issue: Authentication Failed

**Error**: `401 Unauthorized`

**Solutions**:
1. Verify token is correct and hasn't expired
2. Check token has required scopes (`api`, `read_repository`, `write_repository`)
3. Verify GitLab URL is correct

**Test token**:
```bash
curl --header "PRIVATE-TOKEN: your-token" "https://gitlab.com/api/v4/user"
```

### Issue: Project Not Found

**Error**: `404 Project Not Found`

**Solutions**:
1. Verify project ID is correct
2. Check token has access to the project
3. For private projects, ensure token has correct permissions

**Find project ID**:
```python
# List all accessible projects
gl = gitlab.Gitlab("https://gitlab.com", private_token="token")
gl.auth()

projects = gl.projects.list(get_all=True)
for project in projects:
    print(f"{project.id}: {project.name}")
```

### Issue: Branch Already Exists

Handle gracefully:
```python
try:
    branch = client.create_branch("fix/test")
except gitlab.exceptions.GitlabCreateError as e:
    if "already exists" in str(e):
        print("Branch exists, using existing branch")
        branch = client.project.branches.get("fix/test")
    else:
        raise
```

### Issue: Databricks Can't Reach GitLab

**Test connectivity**:
```python
# Databricks notebook
import requests

try:
    response = requests.get("https://gitlab.com")
    print(f"✅ Can reach GitLab: {response.status_code}")
except Exception as e:
    print(f"❌ Cannot reach GitLab: {e}")
```

---

## Complete Example: Solution Generator

**Local version**: `src/agents/solution_generator.py`

```python
"""
Solution Generator Agent
"""

from src.integrations.gitlab_client import GitLabClient


class SolutionGeneratorAgent:
    """Agent that generates code fixes and commits them"""

    def __init__(self):
        self.gitlab_client = GitLabClient()

    def execute(self, root_cause_analysis: dict) -> dict:
        """
        Generate and commit a solution.

        Args:
            root_cause_analysis: Output from pipeline debugger agent

        Returns:
            Solution information
        """
        ticket_id = root_cause_analysis['ticket_id']

        # Step 1: Create branch
        branch_name = f"fix/{ticket_id.lower()}-auto-fix"
        branch_info = self.gitlab_client.create_branch(branch_name)

        # Step 2: Generate fix (would use LLM here)
        fix_content = self._generate_fix(root_cause_analysis)

        # Step 3: Commit fix
        commit_info = self.gitlab_client.create_or_update_file(
            file_path=root_cause_analysis['affected_file'],
            content=fix_content,
            commit_message=f"Fix {ticket_id}: {root_cause_analysis['summary']}",
            branch=branch_name
        )

        # Step 4: Create MR
        mr_info = self.gitlab_client.create_merge_request(
            source_branch=branch_name,
            target_branch="main",
            title=f"Fix: {ticket_id} - Auto-generated fix",
            description=self._generate_mr_description(root_cause_analysis)
        )

        return {
            "branch": branch_info,
            "commit": commit_info,
            "merge_request": mr_info
        }

    def _generate_fix(self, root_cause: dict) -> str:
        """Generate fix code (placeholder for LLM)"""
        # TODO: Implement LLM-based code generation
        return "# Fixed code here"

    def _generate_mr_description(self, root_cause: dict) -> str:
        """Generate MR description"""
        return f"""
## Auto-Generated Fix

**Root Cause**: {root_cause['summary']}

**Changes**:
- Fixed validation logic

**Testing**:
- [ ] Review code
- [ ] Run tests
"""
```

---

## Summary

| Feature | Local | Databricks |
|---------|-------|------------|
| **Library** | `pip install python-gitlab` | Install on cluster |
| **Auth** | .env file | dbutils.secrets or env vars |
| **Code** | Identical | Identical |
| **Testing** | `python script.py` | Run notebook |

**Key Takeaway**: GitLab API works identically in both environments! Only difference is credential storage.

Ready to implement the agents? Let me know which part you'd like to tackle first!
