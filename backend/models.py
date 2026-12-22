"""Inputs for project, dashboard and connector operations."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]
Key = Annotated[str, StringConstraints(min_length=16, max_length=160)]
Mode = Literal["manual", "assisted", "mock", "codex", "claude", "antigravity"]
Failure = Literal["quota", "budget", "rate_limit", "authentication", "network_failure",
                  "service_failure", "process_crash", "provider_error", "unknown"]
Capability = Literal["frontend", "backend", "database", "testing", "review", "integration"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateProject(Input):
    name: Name
    prompt: Text
    deployment_key: Key
    participant: Name = "Host"
    repository: str = Field("", max_length=350)
    mode: Literal["team", "single_device"] = "team"
    team_size: int = Field(5, ge=1, le=6)
    demo: bool = False


class JoinProject(Input):
    invite: Key
    participant: Name


class Auth(Input):
    key: Key
    after: int | None = Field(None, ge=0)


class TaskInput(Input):
    title: Name
    description: Text
    acceptance: Text
    capabilities: list[Capability] = Field(min_length=1, max_length=6)
    dependencies: list[UUID] = Field(default_factory=list, max_length=24)
    priority: int = Field(2, ge=1, le=3)


class PlanTask(Input):
    key: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,31}$")]
    title: Name
    description: Text
    acceptance: Text
    capabilities: list[Capability] = Field(min_length=1, max_length=6)
    depends_on: list[str] = Field(default_factory=list, max_length=24)
    priority: int = Field(2, ge=1, le=3)


class Plan(Input):
    tasks: list[PlanTask] = Field(min_length=1, max_length=16)


class Decision(Input):
    text: Text


class AgentInput(Input):
    id: UUID
    name: Name
    provider: Name
    capabilities: list[Capability] = Field(min_length=1, max_length=6)
    mode: Mode
    host_worker: bool = False
    model: str = Field("", max_length=80)
    budget: int | None = Field(None, ge=1, le=10000)
    execution: Literal["workspace", "propose_files"] | None = None
    spend_limit_usd: float | None = Field(None, ge=0.01, le=1000, allow_inf_nan=False)

    @model_validator(mode="after")
    def check_provider_limits(self):
        if self.spend_limit_usd is not None and self.mode != "claude":
            raise ValueError("A monetary execution limit is supported only by the Claude adapter.")
        if self.execution == "propose_files" and self.mode != "codex":
            raise ValueError("Structured file proposals are supported only by the Codex adapter.")
        return self


class RegisterDevice(Input):
    device_id: UUID
    name: Name
    agents: list[AgentInput] = Field(min_length=1, max_length=12)


class Pulse(Input):
    agent_ids: list[UUID] = Field(default_factory=list, max_length=12)


class Progress(Input):
    agent_id: UUID
    task_id: UUID
    version: int = Field(ge=1)
    completed: str = Field("", max_length=3000)
    remaining: str = Field("", max_length=3000)
    branch: str = Field("", max_length=180)
    commit: str = Field("", pattern=r"^(?:[a-f0-9]{40})?$")
    commit_scope: Literal["", "local", "remote_tracking", "uncommitted"] = ""
    files: list[Annotated[str, StringConstraints(max_length=200)]] = Field(default_factory=list, max_length=25)
    tests: str = Field("", max_length=600)
    blockers: str = Field("", max_length=600)
    decisions: str = Field("", max_length=600)
    pull_request: str = Field("", max_length=350)
    input_tokens: int | None = Field(None, ge=0)
    output_tokens: int | None = Field(None, ge=0)
    cost_usd: float | None = Field(None, ge=0, le=1000000)


class ErrorReport(Input):
    agent_id: UUID
    reason: Failure
    task_id: UUID | None = None
    version: int | None = Field(None, ge=1)


class Message(Input):
    message_id: UUID
    sender_id: UUID
    recipient_id: UUID | None = None
    task_id: UUID | None = None
    correlation_id: UUID | None = None
    type: Literal["message", "information.request", "information.reply", "task.request", "dependency.request"] = "message"
    text: Text


class HostAction(Input):
    action: Literal["start", "pause", "resume", "cancel_project", "approve", "assign",
                    "cancel", "retry", "pause_task", "resume_task"]
    task_id: UUID | None = None
    agent_id: UUID | None = None


class DemoAction(Input):
    action: Literal["quota", "disconnect", "reconnect", "rate_limit", "failure", "step", "finish"]
