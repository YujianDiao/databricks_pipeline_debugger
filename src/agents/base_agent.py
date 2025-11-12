"""
Base Agent class that all specialized agents inherit from
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import logging
from datetime import datetime
import json

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """
    Abstract base class for all LLM agents.

    All specialized agents must inherit from this class and implement
    the execute() method.
    """

    def __init__(self, name: str, config: Optional[Dict] = None):
        """
        Initialize base agent.

        Args:
            name: Agent name
            config: Agent configuration dictionary
        """
        self.name = name
        self.config = config or {}
        self.execution_history = []

        logger.info(f"Initialized agent: {self.name}")

    @abstractmethod
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the agent's main logic.

        This method must be implemented by all subclasses.

        Args:
            input_data: Input data for the agent

        Returns:
            Output data from the agent
        """
        pass

    def _record_execution(
        self,
        input_data: Dict[str, Any],
        output_data: Dict[str, Any],
        status: str,
        error: Optional[str] = None
    ):
        """
        Record execution details for debugging and monitoring.

        Args:
            input_data: Input provided to agent
            output_data: Output produced by agent
            status: Execution status (success/failed)
            error: Error message if failed
        """
        execution_record = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "status": status,
            "input_summary": self._summarize_data(input_data),
            "output_summary": self._summarize_data(output_data),
            "error": error
        }

        self.execution_history.append(execution_record)

        if status == "failed":
            logger.error(f"Agent {self.name} failed: {error}")
        else:
            logger.info(f"Agent {self.name} completed successfully")

    def _summarize_data(self, data: Any, max_length: int = 200) -> str:
        """
        Create a summary of data for logging.

        Args:
            data: Data to summarize
            max_length: Maximum length of summary

        Returns:
            Summary string
        """
        try:
            data_str = json.dumps(data, default=str)
            if len(data_str) > max_length:
                return data_str[:max_length] + "..."
            return data_str
        except:
            return str(data)[:max_length]

    def get_config(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value.

        Args:
            key: Configuration key
            default: Default value if key not found

        Returns:
            Configuration value
        """
        return self.config.get(key, default)

    def validate_input(self, input_data: Dict[str, Any], required_fields: list) -> None:
        """
        Validate that input contains all required fields.

        Args:
            input_data: Input data to validate
            required_fields: List of required field names

        Raises:
            ValueError: If required fields are missing
        """
        missing_fields = [field for field in required_fields if field not in input_data]

        if missing_fields:
            raise ValueError(
                f"Missing required fields for {self.name}: {', '.join(missing_fields)}"
            )

    def safe_execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute agent with error handling and logging.

        Args:
            input_data: Input data for the agent

        Returns:
            Output data from the agent

        Raises:
            Exception: If execution fails
        """
        logger.info(f"Starting agent: {self.name}")
        start_time = datetime.utcnow()

        try:
            # Execute agent logic
            output_data = self.execute(input_data)

            # Record successful execution
            self._record_execution(
                input_data=input_data,
                output_data=output_data,
                status="success"
            )

            execution_time = (datetime.utcnow() - start_time).total_seconds()
            logger.info(f"Agent {self.name} completed in {execution_time:.2f}s")

            return output_data

        except Exception as e:
            # Record failed execution
            self._record_execution(
                input_data=input_data,
                output_data={},
                status="failed",
                error=str(e)
            )

            logger.error(f"Agent {self.name} failed after {(datetime.utcnow() - start_time).total_seconds():.2f}s")
            raise


class LLMAgent(BaseAgent):
    """
    Base class for agents that use LLM capabilities.

    Extends BaseAgent with LLM-specific functionality.
    """

    def __init__(
        self,
        name: str,
        llm_client,
        config: Optional[Dict] = None
    ):
        """
        Initialize LLM agent.

        Args:
            name: Agent name
            llm_client: LLM client instance
            config: Agent configuration
        """
        super().__init__(name, config)
        self.llm = llm_client

        # LLM configuration
        self.temperature = self.get_config("temperature", 0.2)
        self.max_tokens = self.get_config("max_tokens", 4000)

    def generate_with_prompt(
        self,
        user_prompt: str,
        system_prompt: Optional[str] = None,
        json_mode: bool = False
    ) -> str:
        """
        Generate LLM response with prompt templates.

        Args:
            user_prompt: User prompt
            system_prompt: System prompt
            json_mode: Whether to request JSON output

        Returns:
            LLM response
        """
        logger.debug(f"Generating LLM response for {self.name}")

        response = self.llm.generate(
            prompt=user_prompt,
            system_prompt=system_prompt or self._get_system_prompt(),
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            json_mode=json_mode
        )

        return response

    def generate_structured(
        self,
        user_prompt: str,
        system_prompt: Optional[str] = None
    ) -> Dict:
        """
        Generate structured JSON response from LLM.

        Args:
            user_prompt: User prompt
            system_prompt: System prompt

        Returns:
            Parsed JSON dictionary
        """
        logger.debug(f"Generating structured response for {self.name}")

        response = self.llm.generate_structured(
            prompt=user_prompt,
            system_prompt=system_prompt or self._get_system_prompt(),
            temperature=self.temperature,
            max_tokens=self.max_tokens
        )

        return response

    def _get_system_prompt(self) -> str:
        """
        Get default system prompt for this agent.

        Override in subclasses to provide agent-specific prompts.

        Returns:
            System prompt string
        """
        return f"You are an expert AI assistant specialized in {self.name}."


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Example concrete agent implementation
    class ExampleAgent(BaseAgent):
        """Example agent for testing"""

        def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
            """Process input and return output"""
            self.validate_input(input_data, required_fields=["message"])

            message = input_data["message"]

            return {
                "processed": True,
                "original_message": message,
                "response": f"Processed: {message}"
            }

    # Test the agent
    agent = ExampleAgent("test-agent")

    result = agent.safe_execute({"message": "Hello World"})

    print(f"\nResult: {result}")
    print(f"\nExecution history: {agent.execution_history}")
