"""
Decision Agent - Determines which agents to execute based on ticket requirements
"""

from typing import Dict, Any, List, Optional
import logging
import json
from .base_agent import LLMAgent

logger = logging.getLogger(__name__)


class DecisionAgent(LLMAgent):
    """
    LLM-based agent that intelligently determines which agents to execute
    based on ticket context and workflow requirements.

    This agent analyzes the ticket information and makes intelligent routing
    decisions to execute only the necessary agents, optimizing for:
    - Resource efficiency (don't run unnecessary agents)
    - Context awareness (adapt to ticket type and available information)
    - User intent (respect explicit requests in ticket)
    """

    def __init__(self, llm_client, config: Optional[Dict] = None):
        """
        Initialize Decision Agent.

        Args:
            llm_client: LLM client instance
            config: Agent configuration including workflow_requirements
        """
        super().__init__("DecisionAgent", llm_client, config)

        # Load workflow requirements from config
        self.workflow_requirements = self.get_config("workflow_requirements", {})
        self.templates = self.workflow_requirements.get("templates", {})
        self.decision_criteria = self.workflow_requirements.get("decision_criteria", {})
        self.custom_workflows = self.workflow_requirements.get("custom_workflows", {})

        logger.info(f"DecisionAgent initialized with {len(self.templates)} workflow templates")

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze ticket and determine which agents should be executed.

        Args:
            input_data: Dictionary containing:
                - ticket_summary: Ticket information from context analyzer
                - ticket_type: Type of ticket (Bug, Task, etc.)
                - ticket_description: Full description
                - has_pipeline_id: Whether pipeline/job ID is available
                - has_merge_request: Whether MR/PR exists
                - error_logs_available: Whether error logs are accessible
                - explicit_request: Any explicit agent requests from user

        Returns:
            Dictionary containing:
                - selected_workflow: Name of selected workflow template
                - agents_to_execute: Ordered list of agent names to execute
                - rationale: Explanation of the decision
                - execution_plan: Detailed plan for each agent
                - skip_conditions_met: List of conditions that caused agents to be skipped
        """
        logger.info("DecisionAgent analyzing ticket to determine execution plan...")

        # Validate input
        self.validate_input(input_data, required_fields=["ticket_summary"])

        # Extract context
        ticket_context = self._extract_ticket_context(input_data)

        # Use LLM to make decision
        decision = self._make_intelligent_decision(ticket_context)

        # Validate the decision
        validated_decision = self._validate_and_enhance_decision(decision, ticket_context)

        logger.info(f"DecisionAgent selected workflow: {validated_decision['selected_workflow']}")
        logger.info(f"Agents to execute: {validated_decision['agents_to_execute']}")

        return validated_decision

    def _extract_ticket_context(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract and structure ticket context for decision making.

        Args:
            input_data: Raw input data

        Returns:
            Structured ticket context
        """
        ticket_summary = input_data.get("ticket_summary", {})

        context = {
            "ticket_id": ticket_summary.get("ticket_id", "UNKNOWN"),
            "ticket_type": ticket_summary.get("type", "Bug"),
            "title": ticket_summary.get("title", ""),
            "description": ticket_summary.get("description", ""),
            "priority": ticket_summary.get("priority", "Medium"),
            "labels": ticket_summary.get("labels", []),
            "has_pipeline_id": input_data.get("has_pipeline_id", False),
            "pipeline_id": ticket_summary.get("pipeline_id"),
            "has_merge_request": input_data.get("has_merge_request", False),
            "merge_request_url": ticket_summary.get("merge_request_url"),
            "error_logs_available": input_data.get("error_logs_available", False),
            "explicit_request": input_data.get("explicit_request", ""),
            "assignee": ticket_summary.get("assignee", ""),
            "comments": ticket_summary.get("comments", []),
            "linked_documentation": ticket_summary.get("linked_docs", []),
        }

        return context

    def _make_intelligent_decision(self, ticket_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Use LLM to make intelligent routing decision.

        Args:
            ticket_context: Structured ticket context

        Returns:
            LLM decision with selected workflow and rationale
        """
        # Build the decision prompt
        user_prompt = self._build_decision_prompt(ticket_context)
        system_prompt = self._get_system_prompt()

        # Get structured response from LLM
        try:
            decision = self.generate_structured(
                user_prompt=user_prompt,
                system_prompt=system_prompt
            )
            return decision
        except Exception as e:
            logger.error(f"LLM decision generation failed: {e}")
            # Fallback to default workflow
            return self._get_fallback_decision(ticket_context)

    def _build_decision_prompt(self, ticket_context: Dict[str, Any]) -> str:
        """
        Build prompt for LLM to make routing decision.

        Args:
            ticket_context: Ticket context information

        Returns:
            Formatted prompt string
        """
        # Format available workflows
        workflows_desc = self._format_workflow_descriptions()

        # Format decision criteria
        criteria_desc = self._format_decision_criteria()

        prompt = f"""
Analyze the following Jira ticket and determine the optimal workflow to execute.

# Ticket Information
- Ticket ID: {ticket_context['ticket_id']}
- Type: {ticket_context['ticket_type']}
- Priority: {ticket_context['priority']}
- Title: {ticket_context['title']}
- Description: {ticket_context['description'][:500]}
- Labels: {', '.join(ticket_context['labels']) if ticket_context['labels'] else 'None'}

# Available Context
- Pipeline/Job ID Available: {ticket_context['has_pipeline_id']}
- Pipeline ID: {ticket_context.get('pipeline_id', 'N/A')}
- Merge Request Exists: {ticket_context['has_merge_request']}
- MR URL: {ticket_context.get('merge_request_url', 'N/A')}
- Error Logs Available: {ticket_context['error_logs_available']}
- Explicit Request: {ticket_context['explicit_request'] or 'None'}

# Available Workflows
{workflows_desc}

# Decision Criteria
{criteria_desc}

# Task
Based on the ticket information and available context, select the most appropriate workflow.
Consider:
1. What is the user trying to accomplish?
2. What information is available to work with?
3. Which agents are actually needed vs unnecessary?
4. What is the most efficient path to resolution?

Return your decision in the following JSON format:
{{
    "selected_workflow": "workflow_name",
    "agents_to_execute": ["agent1", "agent2", ...],
    "rationale": "Explanation of why this workflow was chosen",
    "skip_reasons": {{
        "agent_name": "reason for skipping this agent"
    }},
    "confidence": 0.95
}}

Make sure to choose the workflow that provides the best balance of thoroughness and efficiency.
"""
        return prompt

    def _format_workflow_descriptions(self) -> str:
        """
        Format workflow templates for prompt.

        Returns:
            Formatted workflow descriptions
        """
        descriptions = []

        for workflow_name, workflow_config in self.templates.items():
            desc = f"\n## {workflow_name}"
            desc += f"\nDescription: {workflow_config.get('description', 'N/A')}"
            desc += f"\nAgents: {', '.join(workflow_config.get('required_agents', []))}"
            desc += f"\nConditions:"
            for condition in workflow_config.get('conditions', []):
                desc += f"\n  - {condition}"
            descriptions.append(desc)

        # Add custom workflows
        for workflow_name, workflow_config in self.custom_workflows.items():
            desc = f"\n## {workflow_name} (Custom)"
            desc += f"\nDescription: {workflow_config.get('description', 'N/A')}"
            desc += f"\nAgents: {', '.join(workflow_config.get('required_agents', []))}"
            desc += f"\nConditions:"
            for condition in workflow_config.get('conditions', []):
                desc += f"\n  - {condition}"
            descriptions.append(desc)

        return '\n'.join(descriptions)

    def _format_decision_criteria(self) -> str:
        """
        Format decision criteria for prompt.

        Returns:
            Formatted criteria
        """
        criteria_parts = []

        # Context analysis factors
        if "context_analysis" in self.decision_criteria:
            criteria_parts.append("\n## Context Analysis Factors")
            for factor in self.decision_criteria["context_analysis"]:
                criteria_parts.append(f"  - {factor}")

        # Resource optimization
        if "resource_optimization" in self.decision_criteria:
            criteria_parts.append("\n## Resource Optimization")
            for factor in self.decision_criteria["resource_optimization"]:
                criteria_parts.append(f"  - {factor}")

        # Conditional execution rules
        if "conditional_execution" in self.decision_criteria:
            criteria_parts.append("\n## Skip Agent Conditions")
            conditional = self.decision_criteria["conditional_execution"]

            for skip_key, reasons in conditional.items():
                if skip_key.startswith("skip_"):
                    agent_name = skip_key.replace("skip_", "").replace("_if", "")
                    criteria_parts.append(f"\n  Skip {agent_name} if:")
                    for reason in reasons:
                        criteria_parts.append(f"    - {reason}")

        return '\n'.join(criteria_parts)

    def _validate_and_enhance_decision(
        self,
        decision: Dict[str, Any],
        ticket_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validate LLM decision and enhance with additional metadata.

        Args:
            decision: Raw decision from LLM
            ticket_context: Ticket context

        Returns:
            Validated and enhanced decision
        """
        # Ensure required fields exist
        if "selected_workflow" not in decision:
            logger.warning("Decision missing selected_workflow, using fallback")
            return self._get_fallback_decision(ticket_context)

        if "agents_to_execute" not in decision:
            # Try to get agents from workflow template
            workflow_name = decision["selected_workflow"]
            if workflow_name in self.templates:
                decision["agents_to_execute"] = self.templates[workflow_name]["required_agents"]
            elif workflow_name in self.custom_workflows:
                decision["agents_to_execute"] = self.custom_workflows[workflow_name]["required_agents"]
            else:
                logger.warning(f"Unknown workflow: {workflow_name}, using fallback")
                return self._get_fallback_decision(ticket_context)

        # Validate agent names
        valid_agents = [
            "context_analyzer",
            "pipeline_debugger",
            "solution_generator",
            "code_reviewer",
            "documentation_generator"
        ]

        decision["agents_to_execute"] = [
            agent for agent in decision["agents_to_execute"]
            if agent in valid_agents
        ]

        # Add execution plan metadata
        decision["execution_plan"] = self._create_execution_plan(
            decision["agents_to_execute"],
            ticket_context
        )

        # Add skip conditions
        if "skip_reasons" not in decision:
            decision["skip_reasons"] = {}

        # Add all agents with their skip status
        decision["skip_conditions_met"] = self._identify_skip_conditions(
            ticket_context,
            decision["agents_to_execute"]
        )

        return decision

    def _create_execution_plan(
        self,
        agents: List[str],
        ticket_context: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Create detailed execution plan for each agent.

        Args:
            agents: List of agents to execute
            ticket_context: Ticket context

        Returns:
            List of execution plan steps
        """
        plan = []

        for agent_name in agents:
            step = {
                "agent": agent_name,
                "order": len(plan) + 1,
                "purpose": self._get_agent_purpose(agent_name, ticket_context),
                "inputs": self._get_agent_inputs(agent_name, plan),
                "expected_outputs": self._get_expected_outputs(agent_name)
            }
            plan.append(step)

        return plan

    def _get_agent_purpose(self, agent_name: str, context: Dict[str, Any]) -> str:
        """Get purpose description for agent."""
        purposes = {
            "context_analyzer": "Gather and analyze ticket context, related documentation, and initial investigation",
            "pipeline_debugger": f"Debug pipeline {context.get('pipeline_id', 'TBD')} and identify root cause",
            "solution_generator": "Generate code fix and create merge request",
            "code_reviewer": "Review generated code or existing MR for quality and security",
            "documentation_generator": "Create comprehensive documentation and update ticket"
        }
        return purposes.get(agent_name, f"Execute {agent_name}")

    def _get_agent_inputs(self, agent_name: str, previous_steps: List[Dict]) -> List[str]:
        """Get required inputs for agent."""
        inputs_map = {
            "context_analyzer": ["ticket_summary", "jira_metadata"],
            "pipeline_debugger": ["ticket_summary", "context_data", "pipeline_id"],
            "solution_generator": ["ticket_summary", "context_data", "debug_analysis", "root_cause"],
            "code_reviewer": ["generated_code", "merge_request_url"],
            "documentation_generator": ["all_previous_results", "final_outputs"]
        }
        return inputs_map.get(agent_name, [])

    def _get_expected_outputs(self, agent_name: str) -> List[str]:
        """Get expected outputs for agent."""
        outputs_map = {
            "context_analyzer": ["ticket_summary", "related_docs", "context_data"],
            "pipeline_debugger": ["root_cause", "error_analysis", "debug_findings"],
            "solution_generator": ["generated_code", "merge_request_url", "branch_name"],
            "code_reviewer": ["review_comments", "approval_status", "issues_found"],
            "documentation_generator": ["confluence_page", "ticket_updates", "notifications"]
        }
        return outputs_map.get(agent_name, [])

    def _identify_skip_conditions(
        self,
        ticket_context: Dict[str, Any],
        agents_to_execute: List[str]
    ) -> Dict[str, List[str]]:
        """
        Identify which skip conditions were met for skipped agents.

        Args:
            ticket_context: Ticket context
            agents_to_execute: Agents that will be executed

        Returns:
            Dictionary of skipped agents and reasons
        """
        all_agents = [
            "context_analyzer",
            "pipeline_debugger",
            "solution_generator",
            "code_reviewer",
            "documentation_generator"
        ]

        skipped = {}

        for agent in all_agents:
            if agent not in agents_to_execute:
                reasons = self._get_skip_reasons(agent, ticket_context)
                if reasons:
                    skipped[agent] = reasons

        return skipped

    def _get_skip_reasons(self, agent_name: str, context: Dict[str, Any]) -> List[str]:
        """Get reasons why an agent was skipped."""
        reasons = []

        # Check conditional execution rules
        conditional = self.decision_criteria.get("conditional_execution", {})
        skip_key = f"skip_{agent_name}_if"

        if skip_key in conditional:
            # Evaluate skip conditions
            if agent_name == "pipeline_debugger" and not context.get("has_pipeline_id"):
                reasons.append("No pipeline/job ID available")
            elif agent_name == "solution_generator" and context.get("has_merge_request"):
                reasons.append("Merge request already exists")
            elif agent_name == "code_reviewer" and not context.get("has_merge_request"):
                reasons.append("No code to review")

        return reasons

    def _get_fallback_decision(self, ticket_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get fallback decision when LLM fails or returns invalid response.

        Args:
            ticket_context: Ticket context

        Returns:
            Safe fallback decision
        """
        logger.warning("Using fallback decision: pipeline_debug_with_fix workflow")

        # Use the most comprehensive workflow as fallback
        return {
            "selected_workflow": "pipeline_debug_with_fix",
            "agents_to_execute": [
                "context_analyzer",
                "pipeline_debugger",
                "solution_generator",
                "code_reviewer",
                "documentation_generator"
            ],
            "rationale": "Fallback to full workflow due to decision error",
            "skip_reasons": {},
            "confidence": 0.5,
            "execution_plan": [],
            "skip_conditions_met": {}
        }

    def _get_system_prompt(self) -> str:
        """
        Get system prompt for decision agent.

        Returns:
            System prompt string
        """
        return """You are an intelligent workflow orchestration agent for a pipeline debugging system.

Your role is to analyze Jira tickets and determine the optimal sequence of agents to execute.

Key Principles:
1. EFFICIENCY: Only run agents that are necessary for the specific ticket
2. CONTEXT-AWARE: Adapt workflow based on available information (pipeline ID, logs, MR, etc.)
3. USER INTENT: Respect explicit requests in the ticket description or comments
4. RESOURCE OPTIMIZATION: Skip agents when prerequisites are not met
5. COMPREHENSIVE: Ensure the selected workflow can fully address the ticket

You have access to multiple workflow templates and must choose the best fit.
Always provide clear rationale for your decisions.

Return decisions in valid JSON format with:
- selected_workflow: Name of the chosen workflow template
- agents_to_execute: Ordered list of agents to run
- rationale: Clear explanation of the decision
- skip_reasons: Agents not executed and why
- confidence: Your confidence in this decision (0.0 to 1.0)
"""


# Example usage and testing
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Mock LLM client for testing
    class MockLLMClient:
        def generate_structured(self, prompt, system_prompt, temperature, max_tokens):
            return {
                "selected_workflow": "pipeline_debug_with_fix",
                "agents_to_execute": ["context_analyzer", "pipeline_debugger", "solution_generator"],
                "rationale": "Full debugging workflow needed",
                "skip_reasons": {
                    "code_reviewer": "Not needed for initial analysis"
                },
                "confidence": 0.9
            }

    # Test config
    test_config = {
        "workflow_requirements": {
            "templates": {
                "pipeline_debug_with_fix": {
                    "description": "Full workflow",
                    "required_agents": ["context_analyzer", "pipeline_debugger", "solution_generator"],
                    "conditions": ["Pipeline failure"]
                }
            },
            "decision_criteria": {
                "context_analysis": ["Ticket type"],
                "resource_optimization": ["Skip if not needed"]
            }
        },
        "temperature": 0.1,
        "max_tokens": 1000
    }

    # Create and test agent
    agent = DecisionAgent(MockLLMClient(), test_config)

    test_input = {
        "ticket_summary": {
            "ticket_id": "PROJ-123",
            "type": "Bug",
            "title": "Pipeline failure",
            "description": "Pipeline job_123 failed",
            "pipeline_id": "job_123"
        },
        "has_pipeline_id": True,
        "error_logs_available": True
    }

    result = agent.safe_execute(test_input)
    print(f"\nDecision: {json.dumps(result, indent=2)}")
