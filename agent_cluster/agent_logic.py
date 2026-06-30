from __future__ import annotations

import json
import re
from typing import Any, Dict, List, TypedDict

from langchain_aws import ChatBedrock
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import interrupt


class AgentState(TypedDict):
    issue_description: str
    plan: List[str]
    code_snippet: str
    execution_logs: str
    retry_count: int
    requires_human: bool
    estimated_aws_cost: float
    total_tokens: int


MAX_RETRIES = 2
DESTRUCTIVE_PATTERNS = [
    r"\bdelete_bucket\b",
    r"\bdelete_object\b",
    r"\bdelete_database\b",
    r"\bdelete_table\b",
    r"\bterminate_instances\b",
]

SCALE_PATTERNS = [
    r"\brun_instances\b",
    r"\bcreate_bucket\b",
    r"\bcreate_job\b",
    r"\bcreate_crawler\b",
    r"\bcreate_cluster\b",
    r"\bstart_job_run\b",
]


class BedrockClientFactory:
    def __init__(self, model_id: str) -> None:
        self._model_id = model_id

    def create(self) -> ChatBedrock:
        return ChatBedrock(model_id=self._model_id)


class Strategist:
    def __init__(self, llm: ChatBedrock) -> None:
        self._llm = llm

    async def run(self, state: AgentState) -> AgentState:
        reflection_note = ""
        if state["retry_count"] > 0:
            reflection_note = (
                "You previously tried a fix and it failed. "
                "Reflect on why it failed and produce a refined plan."
            )

        prompt = (
            "You are an AWS incident strategist. Analyze the issue and produce a 3-6 step plan. "
            "Focus on Glue and S3 diagnostics and safe remediation. "
            f"Issue: {state['issue_description']}\n{reflection_note}"
        )

        response = await self._llm.ainvoke(prompt)
        plan_lines = [line.strip("- ") for line in response.content.splitlines() if line.strip()]

        return {
            **state,
            "plan": plan_lines,
        }


class Engineer:
    def __init__(self, llm: ChatBedrock) -> None:
        self._llm = llm

    async def run(self, state: AgentState) -> AgentState:
        prompt = (
            "Write a Python 3.10+ boto3 remediation script for the following plan. "
            "Only include safe operations and add comments for risky steps. "
            "Return only code.\nPlan:\n"
            + "\n".join(f"- {step}" for step in state["plan"])
        )

        response = await self._llm.ainvoke(prompt)
        code = response.content.strip()
        total_tokens = getattr(response, "usage_metadata", {}).get("total_tokens", 0)

        return {
            **state,
            "code_snippet": code,
            "total_tokens": state["total_tokens"] + int(total_tokens),
        }


class CostAwareAuditor:
    def __init__(self) -> None:
        self._destructive_regex = re.compile("|".join(DESTRUCTIVE_PATTERNS), re.IGNORECASE)
        self._scale_regex = re.compile("|".join(SCALE_PATTERNS), re.IGNORECASE)

    def _estimate_cost(self, code_snippet: str) -> float:
        base = 0.10
        scale_hits = len(self._scale_regex.findall(code_snippet))
        return base + (scale_hits * 0.50)

    async def run(self, state: AgentState) -> AgentState:
        destructive = bool(self._destructive_regex.search(state["code_snippet"]))
        scaling = bool(self._scale_regex.search(state["code_snippet"]))
        token_cap_exceeded = state["total_tokens"] > 50_000

        requires_human = destructive or scaling or token_cap_exceeded
        estimated_cost = self._estimate_cost(state["code_snippet"]) * (1.5 if scaling else 1.0)

        updated_state = {
            **state,
            "requires_human": requires_human,
            "estimated_aws_cost": estimated_cost,
        }

        if requires_human:
            interrupt(
                {
                    "reason": "Human approval required due to guardrails.",
                    "requires_human": True,
                    "estimated_aws_cost": estimated_cost,
                }
            )

        return updated_state


class Executor:
    async def run(self, state: AgentState) -> AgentState:
        if state["requires_human"]:
            return state

        logs = []
        try:
            exec_globals: Dict[str, Any] = {"__name__": "__main__"}
            exec(state["code_snippet"], exec_globals, {})
            logs.append("Execution completed.")
            new_retry_count = state["retry_count"]
        except Exception as exc:  # noqa: BLE001
            logs.append(f"ERROR: {exc}")
            new_retry_count = state["retry_count"] + 1

        return {
            **state,
            "execution_logs": "\n".join(logs),
            "retry_count": new_retry_count,
        }


def _needs_retry(state: AgentState) -> str:
    has_error = "ERROR:" in state["execution_logs"]
    if has_error and state["retry_count"] <= MAX_RETRIES:
        return "retry"
    return "done"


def build_graph(model_id: str) -> StateGraph:
    checkpointer = MemorySaver()
    llm = BedrockClientFactory(model_id=model_id).create()

    strategist = Strategist(llm)
    engineer = Engineer(llm)
    auditor = CostAwareAuditor()
    executor = Executor()

    graph = StateGraph(AgentState)
    graph.add_node("strategist", strategist.run)
    graph.add_node("engineer", engineer.run)
    graph.add_node("auditor", auditor.run)
    graph.add_node("executor", executor.run)

    graph.set_entry_point("strategist")
    graph.add_edge("strategist", "engineer")
    graph.add_edge("engineer", "auditor")
    graph.add_edge("auditor", "executor")
    graph.add_conditional_edges("executor", _needs_retry, {"retry": "strategist", "done": END})

    return graph.compile(checkpointer=checkpointer)


def create_initial_state(issue_description: str) -> AgentState:
    return {
        "issue_description": issue_description,
        "plan": [],
        "code_snippet": "",
        "execution_logs": "",
        "retry_count": 0,
        "requires_human": False,
        "estimated_aws_cost": 0.0,
        "total_tokens": 0,
    }


def serialize_state(state: AgentState) -> str:
    return json.dumps(state, indent=2)
