"""The Dreamehome device client connects to the broker that delivers pushes."""

from __future__ import annotations

import base64
import json
import zlib

from custom_components.xiaomi_robot_vacuum.dreame.protocol import (
    DREAME_STRINGS,
    DreameVacuumDreameHomeCloudProtocol,
)


def _strings() -> list[str]:
    decoded = json.loads(
        zlib.decompress(base64.b64decode(DREAME_STRINGS), zlib.MAX_WBITS | 32)
    )
    assert isinstance(decoded, list)
    return [item if isinstance(item, str) else "" for item in decoded]


class _BrokerClient:
    def __init__(self, *_args: object, **_kwargs: object) -> None:
        self.host = ""
        self.port = 0

    def reconnect_delay_set(self, *_args: object) -> None:
        return None

    def disable_logger(self) -> None:
        return None

    def username_pw_set(self, *_args: object) -> None:
        return None

    def connect(self, host: str, port: int, keepalive: int) -> None:
        self.host = host
        self.port = port
        assert keepalive == 60

    def loop_start(self) -> None:
        return None


def test_device_client_connects_to_the_country_broker() -> None:
    """Pushes arrive on app.mt.{country}.iot.dreame.tech, not the API host."""
    protocol = DreameVacuumDreameHomeCloudProtocol.__new__(
        DreameVacuumDreameHomeCloudProtocol
    )
    protocol._logged_in = True
    protocol._strings = _strings()
    protocol._country = "eu"
    protocol._host = "old.example:8883"
    protocol._client = None
    protocol._client_thread = object()
    protocol._client_established = False
    protocol._client_key = None
    protocol._key = "key"
    protocol._uuid = "uuid"
    protocol._did = "did"
    protocol._vs = "1"
    protocol.DreameClient = _BrokerClient
    protocol.get_device_info = lambda: {"did": "did"}

    assert protocol.connect(message_callback=lambda _data: None) == {"did": "did"}
    client = protocol._client
    assert isinstance(client, _BrokerClient)
    assert client.host == "app.mt.eu.iot.dreame.tech"
    assert client.port == 8883


def test_korean_device_client_subscribes_on_the_connected_client() -> None:
    """The Korea topic is subscribed on the client that just connected."""
    callback_topics: list[str] = []
    stored_topics: list[str] = []

    class _CallbackClient:
        def subscribe(self, topic: str) -> None:
            callback_topics.append(topic)

    class _StoredClient:
        def subscribe(self, topic: str) -> None:
            stored_topics.append(topic)

    protocol = DreameVacuumDreameHomeCloudProtocol.__new__(
        DreameVacuumDreameHomeCloudProtocol
    )
    protocol._client_connecting = True
    protocol._client_established = False
    protocol._client_connected = False
    protocol._country = "kr"
    protocol._strings = _strings()
    protocol._did = "did"
    protocol._uid = "uid"
    protocol._model = "dreame.vacuum.example"
    protocol._connected_callback = None
    protocol._client = _StoredClient()
    protocol._reconnect_timer = None

    DreameVacuumDreameHomeCloudProtocol._on_client_connect(
        _CallbackClient(), protocol, {}, 0
    )

    topic = protocol._strings[6]
    assert callback_topics == [
        f"/{topic}/did/uid/dreame.vacuum.example/sg/",
        f"/{topic}/did/uid/dreame.vacuum.example/kr/",
    ]
    assert stored_topics == []
