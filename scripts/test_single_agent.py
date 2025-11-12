#!/usr/bin/env python3
"""
Test a single agent in isolation
"""

import os
import sys
import argparse
import json
from dotenv import load_dotenv

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.agents.context_analyzer import ContextAnalyzerAgent
from src.agents.pipeline_debugger import PipelineDebuggerAgent
from src.agents.solution_generator import SolutionGeneratorAgent
from src.agents.code_reviewer import CodeReviewAgent
from src.agents.documentation_generator import DocumentationGeneratorAgent

from src.integrations.jira_client import JiraClient
from src.integrations.gitlab_client import GitLabClient
from src.integrations.databricks_client import DatabricksClient
from src.integrations.llm_client import LLMClient

load_dotenv()


def test_context_analyzer(ticket_id: str):
    """Test Context Analyzer agent"""
    print(f"\n🧪 Testing Context Analyzer Agent...")
    print(f"Ticket: {ticket_id}\n")

    llm_client = LLMClient()
    jira_client = JiraClient()

    agent = ContextAnalyzerAgent(
        llm_client=llm_client,
        jira_client=jira_client
    )

    result = agent.safe_execute({"ticket_id": ticket_id})

    print("\n📋 Result:")
    print(f"  Ticket: {result['ticket_summary']['ticket_id']}")
    print(f"  Title: {result['ticket_summary']['title']}")
    print(f"  Problem: {result['llm_analysis'].get('problem_summary', 'N/A')[:100]}...")

    return result


def test_pipeline_debugger(context_result: dict):
    """Test Pipeline Debugger agent"""
    print(f"\n🧪 Testing Pipeline Debugger Agent...\n")

    llm_client = LLMClient()
    databricks_client = DatabricksClient()

    agent = PipelineDebuggerAgent(
        llm_client=llm_client,
        databricks_client=databricks_client
    )

    result = agent.safe_execute(context_result)

    print("\n🔍 Result:")
    print(f"  Pipeline: {result['pipeline_info'].get('job_name', 'N/A')}")
    print(f"  Root Cause: {result['root_cause_analysis'].get('primary_cause', 'N/A')[:100]}...")

    return result


def test_solution_generator(debug_result: dict, ticket_summary: dict):
    """Test Solution Generator agent"""
    print(f"\n🧪 Testing Solution Generator Agent...\n")

    llm_client = LLMClient()
    gitlab_client = GitLabClient()

    agent = SolutionGeneratorAgent(
        llm_client=llm_client,
        gitlab_client=gitlab_client
    )

    input_data = {
        **debug_result,
        "ticket_summary": ticket_summary
    }

    result = agent.safe_execute(input_data)

    print("\n💡 Result:")
    print(f"  Branch: {result['gitlab_details']['branch_name']}")
    print(f"  Files Modified: {result['solution_summary']['files_modified']}")

    return result


def test_code_reviewer(solution_result: dict, root_cause: dict):
    """Test Code Reviewer agent"""
    print(f"\n🧪 Testing Code Reviewer Agent...\n")

    llm_client = LLMClient()
    gitlab_client = GitLabClient()

    agent = CodeReviewAgent(
        llm_client=llm_client,
        gitlab_client=gitlab_client
    )

    input_data = {
        **solution_result,
        "root_cause_analysis": root_cause
    }

    result = agent.safe_execute(input_data)

    print("\n✅ Result:")
    print(f"  Status: {result['approval_decision']['status']}")
    print(f"  Confidence: {result['approval_decision']['confidence']:.0%}")

    return result


def test_documentation_generator(all_results: dict):
    """Test Documentation Generator agent"""
    print(f"\n🧪 Testing Documentation Generator Agent...\n")

    llm_client = LLMClient()
    jira_client = JiraClient()

    agent = DocumentationGeneratorAgent(
        llm_client=llm_client,
        jira_client=jira_client,
        config={"auto_update_jira": False}  # Don't actually update for test
    )

    result = agent.safe_execute(all_results)

    print("\n📄 Result:")
    print(f"  Title: {result['documentation']['title']}")
    print(f"  Summary: {result['documentation']['executive_summary'][:100]}...")

    return result


def main():
    parser = argparse.ArgumentParser(description="Test a single agent")
    parser.add_argument("--agent", required=True, choices=[
        "context",
        "debugger",
        "solution",
        "reviewer",
        "documentation"
    ], help="Agent to test")
    parser.add_argument("--ticket", required=True, help="Jira ticket ID")

    args = parser.parse_args()

    print("\n" + "="*60)
    print(f"Testing Agent: {args.agent}")
    print("="*60)

    try:
        if args.agent == "context":
            result = test_context_analyzer(args.ticket)

        else:
            # For other agents, we need context from previous agent
            # For simplicity, always start with context analyzer
            print("\nFirst, running Context Analyzer to get context...\n")
            context_result = test_context_analyzer(args.ticket)

            if args.agent == "debugger":
                result = test_pipeline_debugger(context_result)

            elif args.agent == "solution":
                debug_result = test_pipeline_debugger(context_result)
                result = test_solution_generator(debug_result, context_result['ticket_summary'])

            elif args.agent == "reviewer":
                debug_result = test_pipeline_debugger(context_result)
                solution_result = test_solution_generator(debug_result, context_result['ticket_summary'])
                result = test_code_reviewer(solution_result, debug_result['root_cause_analysis'])

            elif args.agent == "documentation":
                debug_result = test_pipeline_debugger(context_result)
                solution_result = test_solution_generator(debug_result, context_result['ticket_summary'])
                review_result = test_code_reviewer(solution_result, debug_result['root_cause_analysis'])

                all_results = {
                    "ticket_summary": context_result['ticket_summary'],
                    "llm_analysis": context_result['llm_analysis'],
                    "pipeline_info": debug_result['pipeline_info'],
                    "root_cause_analysis": debug_result['root_cause_analysis'],
                    "solution_summary": solution_result['solution_summary'],
                    "gitlab_details": solution_result['gitlab_details'],
                    "approval_decision": review_result['approval_decision']
                }

                result = test_documentation_generator(all_results)

        print("\n" + "="*60)
        print("✅ Agent test completed successfully!")
        print("="*60 + "\n")

        return 0

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
