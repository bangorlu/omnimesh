"""Mesh protocol — message types and serialization for P2P communication."""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class MessageType(Enum):
    """Protocol message types."""
    # Discovery
    PING = "ping"
    PONG = "pong"
    FIND_NODE = "find_node"
    NODE_LIST = "node_list"

    # Task management
    TASK_SUBMIT = "task_submit"
    TASK_ASSIGN = "task_assign"
    TASK_RESULT = "task_result"
    TASK_STATUS = "task_status"
    TASK_CANCEL = "task_cancel"

    # Node management
    HEARTBEAT = "heartbeat"
    NODE_JOIN = "node_join"
    NODE_LEAVE = "node_leave"
    CAPABILITY_ADVERTISE = "capability_advertise"

    # Marketplace
    BID_REQUEST = "bid_request"
    BID_RESPONSE = "bid_response"
    PAYMENT = "payment"


@dataclass
class MeshMessage:
    """A message in the OmniMesh P2P protocol."""
    msg_type: MessageType
    sender_id: str
    payload: dict[str, Any] = field(default_factory=dict)
    msg_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: float = field(default_factory=time.time)
    ttl: int = 60  # Time to live in seconds

    def serialize(self) -> bytes:
        """Serialize message to bytes."""
        data = {
            "msg_type": self.msg_type.value,
            "sender_id": self.sender_id,
            "payload": self.payload,
            "msg_id": self.msg_id,
            "timestamp": self.timestamp,
            "ttl": self.ttl,
        }
        return json.dumps(data).encode()

    @classmethod
    def deserialize(cls, data: bytes) -> "MeshMessage":
        """Deserialize message from bytes."""
        d = json.loads(data)
        return cls(
            msg_type=MessageType(d["msg_type"]),
            sender_id=d["sender_id"],
            payload=d.get("payload", {}),
            msg_id=d.get("msg_id", str(uuid.uuid4())),
            timestamp=d.get("timestamp", time.time()),
            ttl=d.get("ttl", 60),
        )

    @property
    def is_expired(self) -> bool:
        """Check if message has expired."""
        return time.time() - self.timestamp > self.ttl

    def reply(self, msg_type: MessageType, payload: dict[str, Any]) -> "MeshMessage":
        """Create a reply message."""
        return MeshMessage(
            msg_type=msg_type,
            sender_id=self.sender_id,
            payload=payload,
        )


class MeshProtocol:
    """Protocol handler for OmniMesh P2P communication.

    Handles message serialization, routing, and protocol state.
    """

    def __init__(self, node_id: str):
        self.node_id = node_id
        self._handlers: dict[MessageType, list] = {}
        self._seen_messages: set[str] = set()

    def register_handler(self, msg_type: MessageType, handler) -> None:
        """Register a handler for a message type."""
        if msg_type not in self._handlers:
            self._handlers[msg_type] = []
        self._handlers[msg_type].append(handler)

    def create_message(self, msg_type: MessageType, payload: dict[str, Any]) -> MeshMessage:
        """Create a new outbound message."""
        return MeshMessage(
            msg_type=msg_type,
            sender_id=self.node_id,
            payload=payload,
        )

    def handle_message(self, data: bytes) -> list[MeshMessage]:
        """Process an incoming message and return any replies.

        Args:
            data: Raw message bytes.

        Returns:
            List of reply messages to send.
        """
        try:
            msg = MeshMessage.deserialize(data)
        except Exception:
            return []

        # Dedup
        if msg.msg_id in self._seen_messages:
            return []
        self._seen_messages.add(msg.msg_id)

        # Skip expired
        if msg.is_expired:
            return []

        # Route to handlers
        replies = []
        for handler in self._handlers.get(msg.msg_type, []):
            reply = handler(msg)
            if reply:
                replies.append(reply)

        return replies

    def make_ping(self) -> MeshMessage:
        """Create a ping message."""
        return self.create_message(MessageType.PING, {
            "node_id": self.node_id,
            "timestamp": time.time(),
        })

    def make_heartbeat(self, resources: dict[str, Any]) -> MeshMessage:
        """Create a heartbeat message with resource info."""
        return self.create_message(MessageType.HEARTBEAT, {
            "node_id": self.node_id,
            "resources": resources,
            "timestamp": time.time(),
        })

    def make_task_submit(self, task_data: dict[str, Any]) -> MeshMessage:
        """Create a task submission message."""
        return self.create_message(MessageType.TASK_SUBMIT, task_data)

    def make_task_result(self, task_id: str, result: dict[str, Any]) -> MeshMessage:
        """Create a task result message."""
        return self.create_message(MessageType.TASK_RESULT, {
            "task_id": task_id,
            "result": result,
        })
