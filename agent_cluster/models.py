from django.db import models


class AgentAction(models.Model):
	STATUS_PENDING = "Pending"
	STATUS_APPROVED = "Approved"
	STATUS_REJECTED = "Rejected"

	STATUS_CHOICES = [
		(STATUS_PENDING, "Pending"),
		(STATUS_APPROVED, "Approved"),
		(STATUS_REJECTED, "Rejected"),
	]

	thread_id = models.CharField(max_length=128, unique=True)
	status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING)
	suggested_fix = models.TextField(blank=True)
	risk_score = models.FloatField(default=0.0)
	estimated_cost = models.FloatField(default=0.0)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	def __str__(self) -> str:
		return f"{self.thread_id} ({self.status})"
