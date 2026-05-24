"""Tests for network protocol."""

import pytest
from omnimesh.network.protocol import MeshProtocol, MeshMessage, MessageType


class TestMeshProtocol:
    def test_create_and_serialize(self):
        proto = MeshProtocol("node-1")
        msg = proto.create_message(MessageType.PING, {"key": "value"})
        data = msg.serialize()
        restored = MeshMessage.deserialize(data)
        assert restored.msg_type == MessageType.PING
        assert restored.payload["key"] == "value"

    def test_dedup(self):
        proto = MeshProtocol("node-1")
        handler_calls = []
        proto.register_handler(MessageType.PING, lambda m: handler_calls.append(m))

        msg = proto.create_message(MessageType.PING, {})
        data = msg.serialize()

        proto.handle_message(data)
        proto.handle_message(data)  # Duplicate
        assert len(handler_calls) == 1

    def test_ping_pong(self):
        proto = MeshProtocol("node-1")
        proto.register_handler(MessageType.PING, lambda m: m.reply(MessageType.PONG, {}))
        ping = proto.make_ping()
        replies = proto.handle_message(ping.serialize())
        assert len(replies) == 1
        assert replies[0].msg_type == MessageType.PONG
