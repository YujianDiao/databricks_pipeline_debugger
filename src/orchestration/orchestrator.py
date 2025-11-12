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

        logger.info("Orchestrator initialized successfully")

    def run_pipeline(self, ticket_id: str) -> Dict[str, Any]:
        """
        Execute the complete debugging pipeline for a ticket.

        Args:
            ticket_id: Jira ticket ID

        Returns:
            Complete workflow results
        """
        # Initialize workflow state
        workflow = WorkflowState(ticket_id)
        workflow.status = "IN_PROGRESS"

        logger.info(f"Starting workflow {workflow.workflow_id} for ticket {ticket_id}")

        try:
            # Stage 1: Context Analysis
            context_result = self._execute_stage(
                workflow=workflow,
                stage_name="CONTEXT_ANALYSIS",
                agent=self.agents["context_analyzer"],
                input_data={"ticket_id": ticket_id}
            )

            # Store in context for next agents
            workflow.context_data["context_analysis"] = context_result
            workflow.context_data["ticket_summary"] = context_result.get("ticket_summary", {})

            # Stage 2: Pipeline Debugging
            debug_result = self._execute_stage(
                workflow=workflow,
                stage_name="PIPELINE_DEBUG",
                agent=self.agents["pipeline_debugger"],
                input_data={
                    **context_result,
                    "ticket_summary": workflow.context_data["ticket_summary"]
                }
            )

            workflow.context_data["pipeline_debug"] = debug_result

            # Stage 3: Solution Generation
            solution_result = self._execute_stage(
                workflow=workflow,
                stage_name="SOLUTION_GENERATION",
                agent=self.agents["solution_generator"],
                input_data={
                    **debug_result,
                    "ticket_summary": workflow.context_data["ticket_summary"]
                }
            )

            workflow.context_data["solution"] = solution_result

            # Stage 4: Code Review
            review_result = self._execute_stage(
                workflow=workflow,
                stage_name="CODE_REVIEW",
                agent=self.agents["code_reviewer"],
                input_data={
                    **solution_result,
                    "root_cause_analysis": debug_result.get("root_cause_analysis", {})
                }
            )

            workflow.context_data["code_review"] = review_result

            # Stage 5: Documentation
            doc_result = self._execute_stage(
                workflow=workflow,
                stage_name="DOCUMENTATION",
                agent=self.agents["documentation_generator"],
                input_data={
                    "ticket_summary": workflow.context_data["ticket_summary"],
                    "llm_analysis": context_result.get("llm_analysis", {}),
                    "pipeline_info": debug_result.get("pipeline_info", {}),
                    "root_cause_analysis": debug_result.get("root_cause_analysis", {}),
                    "solution_summary": solution_result.get("solution_summary", {}),
                    "gitlab_details": solution_result.get("gitlab_details", {}),
                    "approval_decision": review_result.get("approval_decision", {}),
                    "decision_support": review_result.get("approval_decision", {})
                }
            )

            workflow.context_data["documentation"] = doc_result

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
