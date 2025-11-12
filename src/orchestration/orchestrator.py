"""
Orchestrator for coordinating the 5-agent pipeline
"""

from typing import Dict, Any, Optional
import logging
from datetime import datetime
import json

from src.agents.context_analyzer import ContextAnalyzerAgent
from src.agents.pipeline_debugger import PipelineDebuggerAgent
from src.agents.solution_generator import SolutionGeneratorAgent
from src.agents.code_reviewer import CodeReviewAgent
from src.agents.documentation_generator import DocumentationGeneratorAgent
from src.agents.decision_agent import DecisionAgent

from src.integrations.jira_client import JiraClient
from src.integrations.gitlab_client import GitLabClient
from src.integrations.databricks_client import DatabricksClient
from src.integrations.llm_client import LLMClient

logger = logging.getLogger(__name__)


class WorkflowState:
    """Represents the state of a workflow execution"""

    def __init__(self, ticket_id: str):
        self.ticket_id = ticket_id
        self.workflow_id = f"wf-{ticket_id}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        self.status = "INITIALIZED"
        self.current_stage = None
        self.stages = {}
        self.context_data = {}
        self.created_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
        self.error_message = None

    def update_stage(self, stage_name: str, status: str, data: Optional[Dict] = None, error: Optional[str] = None):
        """Update stage status"""
        self.current_stage = stage_name
        self.updated_at = datetime.utcnow()

        self.stages[stage_name] = {
            "status": status,
            "started_at": self.stages.get(stage_name, {}).get("started_at", datetime.utcnow()),
            "completed_at": datetime.utcnow() if status == "COMPLETED" else None,
            "data": data,
            "error": error
        }

        if status == "FAILED":
            self.error_message = error

    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            "workflow_id": self.workflow_id,
            "ticket_id": self.ticket_id,
            "status": self.status,
            "current_stage": self.current_stage,
            "stages": self.stages,
            "context_data": self.context_data,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "error_message": self.error_message
        }


class AgentOrchestrator:
    """
    Orchestrates the execution of all 5 agents in sequence.

    Workflow:
    1. Context Analyzer - Read Jira ticket
    2. Pipeline Debugger - Analyze Databricks pipeline
    3. Solution Generator - Generate and commit fix
    4. Code Reviewer - Review the fix
    5. Documentation Generator - Create documentation and update Jira
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize orchestrator with all clients and agents.

        Args:
            config: Configuration dictionary
        """
        self.config = config or {}

        # Check if intelligent routing is enabled
        orchestration_config = self.config.get("orchestration", {})
        intelligent_routing = orchestration_config.get("intelligent_routing", {})
        self.use_intelligent_routing = intelligent_routing.get("enabled", True)

        # Initialize clients
        logger.info("Initializing clients...")
        self.jira_client = JiraClient()
        self.gitlab_client = GitLabClient()
        self.databricks_client = DatabricksClient()
        self.llm_client = LLMClient()

        # Initialize agents
        logger.info("Initializing agents...")
        self.agents = {
            "context_analyzer": ContextAnalyzerAgent(
                llm_client=self.llm_client,
                jira_client=self.jira_client,
                config=self.config.get("context_analyzer", {})
            ),
            "pipeline_debugger": PipelineDebuggerAgent(
                llm_client=self.llm_client,
                databricks_client=self.databricks_client,
                config=self.config.get("pipeline_debugger", {})
            ),
            "solution_generator": SolutionGeneratorAgent(
                llm_client=self.llm_client,
                gitlab_client=self.gitlab_client,
                config=self.config.get("solution_generator", {})
            ),
            "code_reviewer": CodeReviewAgent(
                llm_client=self.llm_client,
                gitlab_client=self.gitlab_client,
                config=self.config.get("code_reviewer", {})
            ),
            "documentation_generator": DocumentationGeneratorAgent(
                llm_client=self.llm_client,
                jira_client=self.jira_client,
                config=self.config.get("documentation_generator", {})
            )
        }

        # Initialize Decision Agent if intelligent routing is enabled
        if self.use_intelligent_routing:
            logger.info("Initializing Decision Agent for intelligent routing...")
            decision_agent_config = intelligent_routing.get("decision_agent", {})
            decision_agent_config["workflow_requirements"] = self.config.get("workflow_requirements", {})

            self.decision_agent = DecisionAgent(
                llm_client=self.llm_client,
                config=decision_agent_config
            )
            logger.info("Decision Agent initialized - intelligent routing enabled")
        else:
            self.decision_agent = None
            logger.info("Intelligent routing disabled - using fixed agent sequence")

        logger.info("Orchestrator initialized successfully")

    def run_pipeline(self, ticket_id: str) -> Dict[str, Any]:
        """
        Execute the debugging pipeline for a ticket using intelligent routing.

        If intelligent routing is enabled, the Decision Agent will determine
        which agents to run. Otherwise, all agents run in fixed sequence.

        Args:
            ticket_id: Jira ticket ID

        Returns:
            Complete workflow results
        """
        # Initialize workflow state
        workflow = WorkflowState(ticket_id)
        workflow.status = "IN_PROGRESS"

        logger.info(f"Starting workflow {workflow.workflow_id} for ticket {ticket_id}")
        logger.info(f"Intelligent routing: {'ENABLED' if self.use_intelligent_routing else 'DISABLED'}")

        try:
            # Stage 1: Always run Context Analysis first
            # This provides the information needed for routing decisions
            context_result = self._execute_stage(
                workflow=workflow,
                stage_name="CONTEXT_ANALYSIS",
                agent=self.agents["context_analyzer"],
                input_data={"ticket_id": ticket_id}
            )

            # Store in context for next agents
            workflow.context_data["context_analysis"] = context_result
            workflow.context_data["ticket_summary"] = context_result.get("ticket_summary", {})

            # Determine which agents to execute
            if self.use_intelligent_routing and self.decision_agent:
                # Use Decision Agent to select workflow
                agents_to_execute = self._get_intelligent_execution_plan(workflow, context_result)
            else:
                # Use fixed sequence (all agents)
                agents_to_execute = self._get_fixed_execution_plan()

            logger.info(f"Execution plan: {[a['agent'] for a in agents_to_execute]}")

            # Execute selected agents dynamically
            self._execute_dynamic_workflow(workflow, agents_to_execute, context_result)

            # Mark workflow as complete
            workflow.status = "COMPLETED"
            logger.info(f"Workflow {workflow.workflow_id} completed successfully")

            return {
                "status": "SUCCESS",
                "workflow": workflow.to_dict(),
                "summary": self._create_summary(workflow)
            }

        except Exception as e:
            workflow.status = "FAILED"
            workflow.error_message = str(e)
            logger.error(f"Workflow {workflow.workflow_id} failed: {e}", exc_info=True)

            return {
                "status": "FAILED",
                "workflow": workflow.to_dict(),
                "error": str(e)
            }

    def _get_intelligent_execution_plan(
        self,
        workflow: WorkflowState,
        context_result: Dict[str, Any]
    ) -> list:
        """
        Use Decision Agent to determine which agents to execute.

        Args:
            workflow: Workflow state
            context_result: Results from context analyzer

        Returns:
            List of agent execution steps
        """
        logger.info("Using Decision Agent to determine execution plan...")

        ticket_summary = context_result.get("ticket_summary", {})

        # Prepare decision input
        decision_input = {
            "ticket_summary": ticket_summary,
            "has_pipeline_id": bool(ticket_summary.get("pipeline_id")),
            "has_merge_request": bool(ticket_summary.get("merge_request_url")),
            "error_logs_available": bool(ticket_summary.get("pipeline_id")),
            "explicit_request": ticket_summary.get("description", "")
        }

        # Get decision from Decision Agent
        decision_result = self.decision_agent.safe_execute(decision_input)

        # Store decision in workflow
        workflow.context_data["routing_decision"] = decision_result

        logger.info(f"Selected workflow: {decision_result.get('selected_workflow')}")
        logger.info(f"Rationale: {decision_result.get('rationale')}")

        # Convert agent names to execution plan
        execution_plan = []
        agents_list = decision_result.get("agents_to_execute", [])

        # Remove context_analyzer if present (already executed)
        if "context_analyzer" in agents_list:
            agents_list.remove("context_analyzer")

        for agent_name in agents_list:
            execution_plan.append({
                "agent": agent_name,
                "stage_name": self._get_stage_name(agent_name),
                "purpose": decision_result.get("execution_plan", [{}])[0].get("purpose", "")
            })

        return execution_plan

    def _get_fixed_execution_plan(self) -> list:
        """
        Get fixed execution plan (all agents in sequence).

        Returns:
            List of all agent execution steps
        """
        logger.info("Using fixed execution plan (all agents)")

        return [
            {"agent": "pipeline_debugger", "stage_name": "PIPELINE_DEBUG", "purpose": "Debug pipeline"},
            {"agent": "solution_generator", "stage_name": "SOLUTION_GENERATION", "purpose": "Generate solution"},
            {"agent": "code_reviewer", "stage_name": "CODE_REVIEW", "purpose": "Review code"},
            {"agent": "documentation_generator", "stage_name": "DOCUMENTATION", "purpose": "Generate documentation"}
        ]

    def _get_stage_name(self, agent_name: str) -> str:
        """Map agent name to stage name."""
        stage_map = {
            "context_analyzer": "CONTEXT_ANALYSIS",
            "pipeline_debugger": "PIPELINE_DEBUG",
            "solution_generator": "SOLUTION_GENERATION",
            "code_reviewer": "CODE_REVIEW",
            "documentation_generator": "DOCUMENTATION"
        }
        return stage_map.get(agent_name, agent_name.upper())

    def _execute_dynamic_workflow(
        self,
        workflow: WorkflowState,
        execution_plan: list,
        context_result: Dict[str, Any]
    ):
        """
        Execute workflow dynamically based on execution plan.

        Args:
            workflow: Workflow state
            execution_plan: List of agents to execute
            context_result: Initial context from context analyzer
        """
        # Build cumulative context for each agent
        cumulative_data = {
            **context_result,
            "ticket_summary": workflow.context_data["ticket_summary"]
        }

        for step in execution_plan:
            agent_name = step["agent"]
            stage_name = step["stage_name"]

            logger.info(f"Executing dynamic stage: {stage_name} ({agent_name})")

            # Prepare input based on agent type
            input_data = self._prepare_agent_input(
                agent_name,
                cumulative_data,
                workflow
            )

            # Execute agent
            result = self._execute_stage(
                workflow=workflow,
                stage_name=stage_name,
                agent=self.agents[agent_name],
                input_data=input_data
            )

            # Store result in workflow context
            workflow.context_data[agent_name] = result

            # Update cumulative data for next agent
            cumulative_data.update(result)

    def _prepare_agent_input(
        self,
        agent_name: str,
        cumulative_data: Dict[str, Any],
        workflow: WorkflowState
    ) -> Dict[str, Any]:
        """
        Prepare input data for specific agent.

        Args:
            agent_name: Name of the agent
            cumulative_data: Cumulative results from previous agents
            workflow: Workflow state

        Returns:
            Input dictionary for the agent
        """
        # Base input from cumulative data
        input_data = {**cumulative_data}

        # Agent-specific input preparation
        if agent_name == "pipeline_debugger":
            input_data["ticket_summary"] = workflow.context_data["ticket_summary"]

        elif agent_name == "solution_generator":
            debug_result = workflow.context_data.get("pipeline_debugger", {})
            input_data.update(debug_result)
            input_data["ticket_summary"] = workflow.context_data["ticket_summary"]

        elif agent_name == "code_reviewer":
            solution_result = workflow.context_data.get("solution_generator", {})
            debug_result = workflow.context_data.get("pipeline_debugger", {})
            input_data.update(solution_result)
            input_data["root_cause_analysis"] = debug_result.get("root_cause_analysis", {})

        elif agent_name == "documentation_generator":
            context_result = workflow.context_data.get("context_analysis", {})
            debug_result = workflow.context_data.get("pipeline_debugger", {})
            solution_result = workflow.context_data.get("solution_generator", {})
            review_result = workflow.context_data.get("code_reviewer", {})

            input_data = {
                "ticket_summary": workflow.context_data["ticket_summary"],
                "llm_analysis": context_result.get("llm_analysis", {}),
                "pipeline_info": debug_result.get("pipeline_info", {}),
                "root_cause_analysis": debug_result.get("root_cause_analysis", {}),
                "solution_summary": solution_result.get("solution_summary", {}),
                "gitlab_details": solution_result.get("gitlab_details", {}),
                "approval_decision": review_result.get("approval_decision", {}),
                "decision_support": review_result.get("approval_decision", {})
            }

        return input_data

    def _execute_stage(
        self,
        workflow: WorkflowState,
        stage_name: str,
        agent,
        input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute a single agent stage with error handling.

        Args:
            workflow: Workflow state
            stage_name: Name of the stage
            agent: Agent to execute
            input_data: Input data for the agent

        Returns:
            Agent output

        Raises:
            Exception: If agent execution fails
        """
        logger.info(f"Executing stage: {stage_name}")
        workflow.update_stage(stage_name, "IN_PROGRESS")

        try:
            result = agent.safe_execute(input_data)
            workflow.update_stage(stage_name, "COMPLETED", data=result)
            logger.info(f"Stage {stage_name} completed successfully")
            return result

        except Exception as e:
            workflow.update_stage(stage_name, "FAILED", error=str(e))
            logger.error(f"Stage {stage_name} failed: {e}")
            raise

    def _create_summary(self, workflow: WorkflowState) -> Dict[str, Any]:
        """
        Create a summary of the workflow execution.

        Args:
            workflow: Completed workflow

        Returns:
            Summary dictionary
        """
        doc_data = workflow.context_data.get("documentation", {})
        summary_data = doc_data.get("summary", {})

        return {
            "workflow_id": workflow.workflow_id,
            "ticket_id": workflow.ticket_id,
            "status": workflow.status,
            "duration_seconds": (workflow.updated_at - workflow.created_at).total_seconds(),
            "stages_completed": len([s for s in workflow.stages.values() if s["status"] == "COMPLETED"]),
            "stages_total": len(workflow.stages),
            "root_cause_found": summary_data.get("root_cause_found", False),
            "solution_generated": summary_data.get("solution_generated", False),
            "code_reviewed": summary_data.get("code_reviewed", False),
            "branch_created": summary_data.get("branch_created"),
            "recommendation": summary_data.get("recommendation", "REVIEW"),
            "jira_updated": doc_data.get("jira_update", {}).get("updated", False)
        }


# Example usage
if __name__ == "__main__":
    import os
    from dotenv import load_dotenv

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    load_dotenv()

    # Initialize orchestrator
    orchestrator = AgentOrchestrator()

    # Test with a ticket
    ticket_id = os.getenv("TEST_JIRA_TICKET_ID", "PROJ-123")

    print(f"\n{'='*60}")
    print(f"Starting Pipeline Debugging Workflow")
    print(f"{'='*60}\n")
    print(f"Ticket: {ticket_id}\n")

    try:
        result = orchestrator.run_pipeline(ticket_id)

        print(f"\n{'='*60}")
        print(f"Workflow Complete")
        print(f"{'='*60}\n")

        print(f"Status: {result['status']}")

        if result['status'] == "SUCCESS":
            summary = result['summary']
            print(f"\nWorkflow ID: {summary['workflow_id']}")
            print(f"Duration: {summary['duration_seconds']:.1f}s")
            print(f"Stages: {summary['stages_completed']}/{summary['stages_total']}")
            print(f"\nResults:")
            print(f"  - Root cause found: {summary['root_cause_found']}")
            print(f"  - Solution generated: {summary['solution_generated']}")
            print(f"  - Code reviewed: {summary['code_reviewed']}")
            print(f"  - Branch created: {summary.get('branch_created', 'N/A')}")
            print(f"  - Jira updated: {summary['jira_updated']}")
            print(f"\nRecommendation: {summary['recommendation']}")
        else:
            print(f"\nError: {result.get('error', 'Unknown error')}")

    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
