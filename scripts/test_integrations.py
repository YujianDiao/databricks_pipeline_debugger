#!/usr/bin/env python3
"""
Test script to validate all integrations
"""

import os
import sys
from dotenv import load_dotenv

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.integrations.jira_client import JiraClient
from src.integrations.gitlab_client import GitLabClient
from src.integrations.databricks_client import DatabricksClient
from src.integrations.llm_client import LLMClient

load_dotenv()


def test_jira():
    """Test Jira connection"""
    print("\n🔗 Testing Jira Connection...")
    try:
        client = JiraClient()
        print(f"   ✅ Connected to: {client.jira_url}")

        # Try to get current user
        current_user = client.client.current_user()
        print(f"   ✅ Logged in as: {current_user}")

        return True
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def test_gitlab():
    """Test GitLab connection"""
    print("\n🔗 Testing GitLab Connection...")
    try:
        client = GitLabClient()
        print(f"   ✅ Connected to project: {client.project.name}")
        print(f"   ✅ Project URL: {client.project.web_url}")

        # List some branches
        branches = client.project.branches.list(get_all=False)
        print(f"   ✅ Found {len(branches)} branches")

        return True
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def test_databricks():
    """Test Databricks connection"""
    print("\n🔗 Testing Databricks Connection...")
    try:
        client = DatabricksClient()
        print(f"   ✅ Connected to: {client.workspace_url}")

        # List some jobs
        jobs = list(client.client.jobs.list(limit=5))
        print(f"   ✅ Found {len(jobs)} jobs")

        return True
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def test_llm():
    """Test LLM connection"""
    print("\n🔗 Testing LLM Connection...")
    try:
        client = LLMClient()
        print(f"   ✅ Initialized LLM client: {client.provider}")
        print(f"   ✅ Model: {client.model}")

        # Test generation
        response = client.generate(
            prompt="Say 'Hello, I am working correctly!' and nothing else.",
            temperature=0.1,
            max_tokens=20
        )
        print(f"   ✅ LLM Response: {response.strip()}")

        return True
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("Testing All Integrations")
    print("="*60)

    results = {
        "Jira": test_jira(),
        "GitLab": test_gitlab(),
        "Databricks": test_databricks(),
        "LLM": test_llm()
    }

    print("\n" + "="*60)
    print("Test Results")
    print("="*60)

    all_passed = all(results.values())

    for service, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {service:15} {status}")

    print()

    if all_passed:
        print("🎉 All integrations working!")
        return 0
    else:
        print("⚠️  Some integrations failed. Check your credentials in .env file.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
