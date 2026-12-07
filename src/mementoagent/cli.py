"""Entry point for the Memento command-line interface."""

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import typer

from mementoagent.cli_chat import run_chat
from mementoagent.schema import ACHIEVEMENT_SCHEMA_VERSION, AchievementItem
from mementoagent.validation import validate_record
from mementoagent.workspace import find_workspace, init_workspace, load_record

app = typer.Typer(
    help="Manage a Memento workspace and chat with its Agent.",
    add_completion=False,
    context_settings={"help_option_names": ["-h", "--help"]},
    pretty_exceptions_show_locals=False,
)


@app.command("init")
def init(path: Path) -> int:
    """Initialize a new Memento workspace."""
    try:
        workspace_root = init_workspace(path)
    except (FileExistsError, OSError, ValueError) as error:
        typer.echo(f"error: {error}", err=True)
        return 1

    typer.echo(f"Initialized Memento workspace: {workspace_root}")
    return 0


@app.command("check")
def check(record_path: Path) -> int:
    """Validate one achievement record."""
    record_path = record_path.expanduser().resolve()
    try:
        workspace_root = find_workspace(record_path)
        record = load_record(record_path, AchievementItem)
        if record.schema_version != ACHIEVEMENT_SCHEMA_VERSION:
            raise ValueError(f"unsupported achievement schema: {record.schema_version}")
    except (OSError, ValueError) as error:
        typer.echo(f"error: {error}", err=True)
        return 1

    errors = validate_record(workspace_root, record)
    if errors:
        typer.echo(f"error: {'; '.join(errors)}", err=True)
        return 1

    typer.echo("OK")
    return 0


@app.command("chat")
def chat(
    workspace: Annotated[
        Path, typer.Option("--workspace", help="Workspace directory.")
    ],
    no_stream: Annotated[
        bool,
        typer.Option("--no-stream", help="Print complete replies without streaming."),
    ] = False,
) -> int:
    """Start an interactive Memento Agent conversation."""
    return run_chat(workspace.expanduser().resolve(), stream=not no_stream)


def main(argv: Sequence[str] | None = None) -> int:
    """Run a Memento command and return its exit code.

    Args:
        argv: Command-line arguments, or `None` to use the process arguments.

    Returns:
        The selected command's exit code.

    Raises:
        SystemExit: If the command-line arguments are invalid.
    """
    try:
        return app(args=argv, prog_name="memento", standalone_mode=False)
    except typer.TyperException as error:
        typer.echo(f"error: {error.format_message()}", err=True)
        raise SystemExit(error.exit_code) from None
