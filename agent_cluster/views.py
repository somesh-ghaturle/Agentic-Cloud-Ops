from __future__ import annotations

import json
import uuid
from typing import Any, Dict

from django.http import HttpRequest, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

from .agent_logic import build_graph, create_initial_state
from .models import AgentAction


GRAPH_MODEL_ID = "amazon.titan-text-premier-v1"


def _graph_config(thread_id: str) -> dict:
	return {"configurable": {"thread_id": thread_id}}


def dashboard(request: HttpRequest):
	actions = AgentAction.objects.order_by("-created_at")[:20]
	return render(request, "dashboard.html", {"actions": actions})


@csrf_exempt
def start_workflow(request: HttpRequest) -> JsonResponse:
	if request.method != "POST":
		return JsonResponse({"error": "POST required"}, status=405)

	issue_description = ""
	if request.body:
		try:
			payload = json.loads(request.body.decode("utf-8"))
			issue_description = str(payload.get("issue_description", "")).strip()
		except json.JSONDecodeError:
			issue_description = ""

	if not issue_description:
		issue_description = request.POST.get("issue_description", "").strip()

	if not issue_description:
		return JsonResponse({"error": "issue_description required"}, status=400)

	thread_id = str(uuid.uuid4())
	action = AgentAction.objects.create(thread_id=thread_id)

	graph = build_graph(model_id=GRAPH_MODEL_ID)
	config = _graph_config(thread_id)
	initial_state = create_initial_state(issue_description)

	try:
		graph.invoke(initial_state, config=config)
	except Exception as exc:  # noqa: BLE001
		return JsonResponse({"error": f"Graph execution failed: {exc}"}, status=500)

	snapshot = graph.get_state(config)
	state: Dict[str, Any] = getattr(snapshot, "values", snapshot)
	action.suggested_fix = str(state.get("code_snippet", ""))
	action.estimated_cost = float(state.get("estimated_aws_cost", 0.0))
	action.save(update_fields=["suggested_fix", "estimated_cost", "updated_at"])

	return JsonResponse({"thread_id": thread_id, "state": state})


@csrf_exempt
def approve_action(request: HttpRequest, thread_id: str) -> JsonResponse:
	if request.method != "POST":
		return JsonResponse({"error": "POST required"}, status=405)

	action = AgentAction.objects.filter(thread_id=thread_id).first()
	if not action:
		return JsonResponse({"error": "Unknown thread_id"}, status=404)

	action.status = AgentAction.STATUS_APPROVED
	action.save(update_fields=["status", "updated_at"])

	graph = build_graph(model_id=GRAPH_MODEL_ID)
	config = _graph_config(thread_id)
	graph.update_state(config, {"requires_human": False})
	graph.resume(config)

	return JsonResponse({"status": "Approved", "thread_id": thread_id})


@csrf_exempt
def reject_action(request: HttpRequest, thread_id: str) -> JsonResponse:
	if request.method != "POST":
		return JsonResponse({"error": "POST required"}, status=405)

	action = AgentAction.objects.filter(thread_id=thread_id).first()
	if not action:
		return JsonResponse({"error": "Unknown thread_id"}, status=404)

	action.status = AgentAction.STATUS_REJECTED
	action.save(update_fields=["status", "updated_at"])

	return JsonResponse({"status": "Rejected", "thread_id": thread_id})
