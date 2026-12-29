"""Database package: read-only SQLite connections."""

from .connection import get_read_only_connection, read_only_connection

__all__ = ["get_read_only_connection", "read_only_connection"]
