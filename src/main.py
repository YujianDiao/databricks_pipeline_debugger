"""
Main entry point for the Pipeline Debugging System
"""

import os
import sys
import time
import logging
import argparse
from datetime import datetime
from typing import List, Set
from dotenv import load_dotenv

from src.orchestration.orchestrator import AgentOrchestrator
from src.integrations.jira_client import JiraClient

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('logs/application.log', mode='a')
    ]
)

logger = logging.getLogger(__name__)


class PipelineDebuggerApp:
    """
    Main application that polls Jira tickets and triggers the debugging pipeline.
    """

    def __init__(self, config: dict = None):
        """
        Initialize the application.

        Args:
            config: Configuration dictionary
        """
        self.config = config or {}

        # Initialize clients
        self.jira_client = JiraClient()
        self.orchestrator = AgentOrchestrator(config=self.config)

        # Tracking
        self.processed_tickets: Set[str] = set()

        # Configuration
        self.monitored_engineers = self.config.get("monitored_engineers", [
            os.getenv("ENGINEER_EMAIL", "engineer@company.com")
        ])
        self.poll_interval_seconds = self.config.get("poll_interval_minutes", 5) * 60
        self.lookback_hours = self.config.get("lookback_hours", 24)

        logger.info(f"Application initialized")
        logger.info(f"Monitoring engineers: {self.monitored_engineers}")
        logger.info(f"Poll interval: {self.poll_interval_seconds}s")

    def run_continuous(self):
        """
        Run continuous polling loop.
        """
        logger.info("Starting continuous polling mode...")
        print(f"\n{'='*60}")
        print("Pipeline Debugging System - Running")
        print(f"{'='*60}")
        print(f"\nMonitoring: {', '.join(self.monitored_engineers)}")
        print(f"Poll interval: {self.poll_interval_seconds/60:.0f} minutes")
        print(f"\nPress Ctrl+C to stop\n")

        try:
            while True:
                try:
                    self._poll_and_process()
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    logger.error(f"Error in polling cycle: {e}", exc_info=True)
                    print(f"\n⚠️  Error in polling cycle: {e}")

                # Wait before next poll
                logger.info(f"Sleeping for {self.poll_interval_seconds}s")
                time.sleep(self.poll_interval_seconds)

        except KeyboardInterrupt:
            logger.info("Received shutdown signal")
            print("\n\n👋 Shutting down...")
            sys.exit(0)

    def run_single_ticket(self, ticket_id: str):
        """
        Process a single ticket (for testing).

        Args:
            ticket_id: Jira ticket ID
        """
        logger.info(f"Processing single ticket: {ticket_id}")
        print(f"\n{'='*60}")
        print(f"Processing Ticket: {ticket_id}")
        print(f"{'='*60}\n")

        result = self.orchestrator.run_pipeline(ticket_id)

        self._print_result(result)

        return result

    def _poll_and_process(self):
        """
        Poll Jira for new tickets and process them.
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        logger.info(f"Polling Jira at {timestamp}")
        print(f"\n🔍 Polling Jira... ({timestamp})")

        new_tickets = self._find_new_tickets()

        if not new_tickets:
            print("   No new tickets found")
            return

        print(f"   Found {len(new_tickets)} new ticket(s):")
        for ticket in new_tickets:
            print(f"     - {ticket['ticket_id']}: {ticket['summary'][:60]}")

        # Process each new ticket
        for ticket in new_tickets:
            self._process_ticket(ticket)

    def _find_new_tickets(self) -> List[dict]:
        """
        Find new tickets that haven't been processed yet.

        Returns:
            List of new tickets
        """
        new_tickets = []

        for engineer_email in self.monitored_engineers:
            try:
                tickets = self.jira_client.get_bugs_for_engineer(
                    engineer_email=engineer_email,
                    lookback_hours=self.lookback_hours
                )

                # Filter out already processed tickets
                for ticket in tickets:
                    ticket_id = ticket["ticket_id"]
                    if ticket_id not in self.processed_tickets:
                        new_tickets.append(ticket)

            except Exception as e:
                logger.error(f"Error getting tickets for {engineer_email}: {e}")

        return new_tickets

    def _process_ticket(self, ticket: dict):
        """
        Process a single ticket through the debugging pipeline.

        Args:
            ticket: Ticket dictionary
        """
        ticket_id = ticket["ticket_id"]

        print(f"\n{'='*60}")
        print(f"🚀 Processing: {ticket_id}")
        print(f"{'='*60}")
        print(f"Title: {ticket['summary']}")
        print(f"Priority: {ticket['priority']}")
        print(f"Assignee: {ticket['assignee']}")
        print()

        try:
            # Run the pipeline
            result = self.orchestrator.run_pipeline(ticket_id)

            # Print results
            self._print_result(result)

            # Mark as processed
            self.processed_tickets.add(ticket_id)

            logger.info(f"Successfully processed ticket {ticket_id}")

        except Exception as e:
            logger.error(f"Failed to process ticket {ticket_id}: {e}", exc_info=True)
            print(f"\n❌ Error processing {ticket_id}: {e}")

    def _print_result(self, result: dict):
        """
        Print workflow results in a user-friendly format.

        Args:
            result: Workflow result dictionary
        """
        print(f"\n{'='*60}")
        print("Workflow Results")
        print(f"{'='*60}\n")

        if result['status'] == "SUCCESS":
            summary = result['summary']

            print(f"✅ Status: {result['status']}")
            print(f"⏱️  Duration: {summary['duration_seconds']:.1f}s")
            print(f"📊 Stages: {summary['stages_completed']}/{summary['stages_total']} completed")

            print(f"\n📋 Analysis Results:")
            print(f"  ✓ Root cause identified: {'Yes' if summary['root_cause_found'] else 'No'}")
            print(f"  ✓ Solution generated: {'Yes' if summary['solution_generated'] else 'No'}")
            print(f"  ✓ Code reviewed: {'Yes' if summary['code_reviewed'] else 'No'}")

            if summary.get('branch_created'):
                print(f"\n🌿 Branch: {summary['branch_created']}")

            print(f"\n💡 Recommendation: {summary['recommendation']}")

            if summary['jira_updated']:
                print(f"📝 Jira ticket updated with findings")

        else:
            print(f"❌ Status: {result['status']}")
            print(f"Error: {result.get('error', 'Unknown error')}")

        print(f"\n{'='*60}\n")


def main():
    """Main entry point"""

    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="Pipeline Debugging System - LLM-based automated debugging"
    )
    parser.add_argument(
        "--ticket",
        type=str,
        help="Process a single ticket (for testing)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )

    args = parser.parse_args()

    # Configure debug logging if requested
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Debug logging enabled")

    # Create logs directory if it doesn't exist
    os.makedirs("logs", exist_ok=True)

    # Initialize application
    try:
        app = PipelineDebuggerApp()

        # Single ticket mode or continuous mode
        if args.ticket:
            app.run_single_ticket(args.ticket)
        else:
            app.run_continuous()

    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        print(f"\n❌ Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
