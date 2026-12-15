# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import json
from typing import Any, Dict

import frappe


class ConnectionManager:
    """Handles HTTP connections for the assistant server."""

    def __init__(self):
        self.connections = {}

    def add_connection(self, client_id: str, connection: Any) -> None:
        """Add a new connection to the manager."""
        self.connections[client_id] = connection
        frappe.log(f"Connection added: {client_id}")

    def remove_connection(self, client_id: str) -> None:
        """Remove a connection from the manager."""
        if client_id in self.connections:
            del self.connections[client_id]
            frappe.log(f"Connection removed: {client_id}")

    def get_connection(self, client_id: str) -> Any:
        """Get a connection by client ID."""
        return self.connections.get(client_id)

    def broadcast(self, message: Dict[str, Any]) -> None:
        """Send a message to all connected clients."""
        for client_id, connection in self.connections.items():
            try:
                connection.send(json.dumps(message))
            except Exception as e:
                frappe.log_error(f"Error sending message to {client_id}: {str(e)}")

    def cleanup(self) -> None:
        """Clean up closed connections."""
        closed_connections = [
            client_id for client_id, connection in self.connections.items() if not connection.is_open()
        ]
        for client_id in closed_connections:
            self.remove_connection(client_id)
