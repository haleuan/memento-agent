"""Line-oriented terminal adapter for the Memento Agent."""

from pathlib import Path

from openai import OpenAI, OpenAIError
from pydantic import ValidationError
from rich.console import Console

from mementoagent.agents import AgentEvent
from mementoagent.config import ChatSettings
from mementoagent.parsers import MineruParser
from mementoagent.workflows.harness import MementoAgent


def run_chat(workspace_root: Path, *, stream: bool = True) -> int:
    """Run one Memento conversation and render progress in the terminal."""
    console = Console(highlight=False)
    progress = Console(stderr=True, highlight=False)
    if not (workspace_root / ".memento").is_dir():
        progress.out(f"error: not a Memento workspace: {workspace_root}", style="red")
        return 1

    try:
        # BaseSettings reads the required fields from the environment and .env.
        settings = ChatSettings()  # pyright: ignore[reportCallIssue]
    except ValidationError as error:
        for issue in error.errors(include_input=False, include_context=False):
            location = ".".join(str(part) for part in issue["loc"])
            progress.out(f"error: {location}: {issue['msg']}", style="red")
        return 1

    model_calls = 0
    tool_calls = 0
    reply_started = False
    text_line_open = False

    def end_text_line() -> None:
        nonlocal text_line_open
        if text_line_open:
            console.out()
            text_line_open = False

    def render_event(event: AgentEvent) -> None:
        nonlocal model_calls, tool_calls, reply_started, text_line_open
        if event.kind == "text_delta":
            if event.delta:
                if not reply_started:
                    console.out("Agent: ", end="")
                    reply_started = True
                console.out(event.delta, end="")
                text_line_open = not event.delta.endswith("\n")
            return

        end_text_line()
        if event.kind == "model_request":
            model_calls += 1
            reply_started = False
            progress.out(
                f"[model] request {model_calls}/{settings.memento.max_model_calls}",
                style="dim",
            )
        elif event.kind == "tool_call":
            tool_calls += 1
            progress.out(f"[tool {tool_calls}] {event.tool_name}: started", style="dim")
        elif event.kind == "tool_result":
            progress.out(
                f"[tool {tool_calls}] {event.tool_name}: returned", style="dim"
            )

    with (
        OpenAI(
            api_key=settings.openai.api_key.get_secret_value(),
            base_url=str(settings.openai.base_url),
        ) as client,
        MineruParser(
            settings.mineru.api_key.get_secret_value(),
            api_base_url=str(settings.mineru.api_base_url),
        ) as parser,
    ):
        agent = MementoAgent(
            client=client,
            model=settings.openai.model,
            workspace_root=workspace_root,
            parser=parser,
            max_model_calls=settings.memento.max_model_calls,
        )
        while True:
            try:
                user_input = console.input("You: ").strip()
                if user_input.lower() in {"exit", "quit"}:
                    return 0
                if not user_input:
                    continue

                model_calls = tool_calls = 0
                reply_started = False
                reply = agent.send(user_input, stream=stream, on_event=render_event)
            except (EOFError, KeyboardInterrupt):
                console.out()
                return 0
            except (OpenAIError, RuntimeError):
                end_text_line()
                progress.out(
                    "error: Agent run failed. Completed steps remain in this session.",
                    style="red",
                )
            else:
                end_text_line()
                if not reply_started:
                    console.out(f"Agent: {reply}")
