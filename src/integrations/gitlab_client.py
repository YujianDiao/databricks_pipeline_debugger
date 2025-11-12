"""
GitLab Client for repository operations
"""

import os
import gitlab
from typing import List, Dict, Optional
from dotenv import load_dotenv
import logging

load_dotenv()

logger = logging.getLogger(__name__)


class GitLabClient:
    """Client for interacting with GitLab API"""

    def __init__(self):
        """Initialize GitLab client with credentials"""
        self.gitlab_url = os.getenv("GITLAB_URL")
        self.gitlab_token = os.getenv("GITLAB_TOKEN")
        self.project_id = os.getenv("GITLAB_PROJECT_ID")

        if not all([self.gitlab_url, self.gitlab_token, self.project_id]):
            raise ValueError(
                "Missing GitLab credentials. Required: GITLAB_URL, GITLAB_TOKEN, GITLAB_PROJECT_ID"
            )

        # Initialize GitLab client
        self.gl = gitlab.Gitlab(
            url=self.gitlab_url,
            private_token=self.gitlab_token
        )

        # Authenticate
        self.gl.auth()

        # Get project
        self.project = self.gl.projects.get(self.project_id)

        logger.info(f"Connected to GitLab project: {self.project.name}")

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

            logger.info(f"Created branch: {branch_name}")

            return {
                "name": branch.name,
                "commit": branch.commit['id'],
                "web_url": f"{self.project.web_url}/-/tree/{branch_name}"
            }

        except gitlab.exceptions.GitlabCreateError as e:
            if "already exists" in str(e):
                logger.info(f"Branch {branch_name} already exists, using existing")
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
    ) -> Optional[str]:
        """
        Get content of a file from repository.

        Args:
            file_path: Path to file in repo
            ref: Branch/tag/commit to read from

        Returns:
            File content as string or None if not found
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
            logger.warning(f"File not found: {file_path}")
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
            logger.info(f"Updated file: {file_path} on {branch}")

        except gitlab.exceptions.GitlabGetError:
            # File doesn't exist, create it
            file_data = self.project.files.create({
                'file_path': file_path,
                'branch': branch,
                'content': content,
                'commit_message': commit_message
            })

            action = "created"
            logger.info(f"Created file: {file_path} on {branch}")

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

        logger.info(f"Created commit {commit.id[:8]} on {branch} with {len(actions)} files")

        return {
            "commit_id": commit.id,
            "short_id": commit.short_id,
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

        logger.info(f"Created merge request !{mr.iid}: {title}")

        return {
            "mr_id": mr.iid,
            "title": mr.title,
            "web_url": mr.web_url,
            "state": mr.state,
            "source_branch": source_branch,
            "target_branch": target_branch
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

        logger.info(f"Found {len(matches)} files matching '{search_term}'")
        return matches


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    client = GitLabClient()

    # Create a branch
    print("\n📌 Creating branch...")
    branch_info = client.create_branch(
        branch_name="fix/test-branch",
        ref="main"
    )
    print(f"   Created: {branch_info['name']}")
    print(f"   URL: {branch_info['web_url']}")
