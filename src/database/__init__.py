"""Reading from the database, without ever being able to change it."""

from .connection import get_read_only_connection, read_only_connection

__all__ = ["get_read_only_connection", "read_only_connection"]
