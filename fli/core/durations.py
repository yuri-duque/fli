"""Shared duration formatting for the CLI and the MCP server."""


def format_duration(minutes: int) -> str:
    """Format a duration in minutes as ``"14h 45m"``."""
    hours, mins = divmod(minutes, 60)
    return f"{hours}h {mins}m"
