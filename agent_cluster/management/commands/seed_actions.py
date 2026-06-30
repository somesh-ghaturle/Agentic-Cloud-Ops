import uuid

from django.core.management.base import BaseCommand

from agent_cluster.models import AgentAction


class Command(BaseCommand):
    help = "Create a sample pending AgentAction for the dashboard."

    def handle(self, *args, **options) -> None:
        thread_id = str(uuid.uuid4())
        action = AgentAction.objects.create(
            thread_id=thread_id,
            status=AgentAction.STATUS_PENDING,
            suggested_fix=(
                "# Sample remediation\n"
                "import boto3\n"
                "client = boto3.client('glue')\n"
                "client.start_job_run(JobName='daily-etl')\n"
            ),
            estimated_cost=4.85,
            risk_score=0.42,
        )
        self.stdout.write(self.style.SUCCESS(f"Created AgentAction {action.thread_id}"))
