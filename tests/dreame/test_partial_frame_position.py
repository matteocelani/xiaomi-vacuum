"""A partial map frame carries the live robot pose in its cover object."""

from __future__ import annotations

import struct

from custom_components.xiaomi_robot_vacuum.dreame.map import (
    DreameMapVacuumMapManager,
    DreameVacuumMapDecoder,
)
from custom_components.xiaomi_robot_vacuum.dreame.types import (
    MapData,
    MapDataPartial,
    MapFrameType,
    Point,
)

_HEADER_ANGLE = 30


def _partial(
    robot_x: int,
    robot_y: int,
    cover: dict[str, object] | None = None,
) -> MapDataPartial:
    """Build a version-3 P frame whose header pose is independent of cover."""
    raw = bytearray(DreameVacuumMapDecoder.HEADER_SIZE)
    raw[4] = MapFrameType.P.value
    struct.pack_into("<h", raw, 5, robot_x)
    struct.pack_into("<h", raw, 7, robot_y)
    struct.pack_into("<h", raw, 9, _HEADER_ANGLE)
    partial = MapDataPartial()
    partial.version = 3
    partial.map_id = 1
    partial.frame_id = 2
    partial.frame_type = MapFrameType.P.value
    partial.raw = bytes(raw)
    partial.data_json = {} if cover is None else {"cover": cover}
    return partial


def _decoded(partial: MapDataPartial) -> MapData:
    decoded = DreameVacuumMapDecoder.decode_map_data_from_partial(partial)
    assert isinstance(decoded, tuple)
    current = decoded[0]
    assert isinstance(current, MapData)
    assert current.robot_position is not None
    return current


def test_p_frame_cover_moves_the_robot_and_keeps_the_header_angle() -> None:
    """The live pose is cover.robot; the heading stays the one in the header."""
    current = _decoded(_partial(10, 20, {"robot": [80, 90]}))

    assert current.robot_position is not None
    assert current.robot_position.x == 80
    assert current.robot_position.y == 90
    assert current.robot_position.a == _HEADER_ANGLE


def test_p_frame_without_cover_keeps_the_header_position() -> None:
    """A partial frame that has no cover still reports the header pose."""
    current = _decoded(_partial(10, 20))

    assert current.robot_position is not None
    assert current.robot_position.x == 10
    assert current.robot_position.y == 20
    assert current.robot_position.a == _HEADER_ANGLE


def test_invalid_cover_position_is_ignored() -> None:
    """32767 is the device sentinel for an unknown coordinate, not a real pose."""
    current = _decoded(_partial(10, 20, {"robot": [32767, 32767]}))

    assert current.robot_position is not None
    assert current.robot_position.x == 10
    assert current.robot_position.y == 20


def test_unchanged_partial_position_keeps_the_route_line() -> None:
    """A P frame that repeats the pose and omits l2r must not erase the route."""
    partial = _partial(10, 20, {"robot": [10, 20]})
    current = MapData()
    current.version = 3
    current.robot_position = Point(10, 20, _HEADER_ANGLE)
    current.line_to_robot = True

    updated = DreameVacuumMapDecoder.decode_p_map_data_from_partial(partial, current)

    assert updated is not None
    assert updated.line_to_robot is True
    assert updated.robot_position is not None
    assert updated.robot_position.x == 10
    assert updated.robot_position.y == 20


class _RecoveryCloud:
    def get_file(self, _url: str) -> bytes:
        return b"[]"


class _RecoveryProtocol:
    def __init__(self) -> None:
        self.cloud = _RecoveryCloud()


def test_unchanged_recovery_list_does_not_read_an_unbound_map_id() -> None:
    """An empty recovery list used to log map_id before any map had been seen."""
    manager = DreameMapVacuumMapManager.__new__(DreameMapVacuumMapManager)
    manager._recovery_map_list_object_name = "recovery-list"
    manager._capability = None
    manager._get_file_url = lambda _name: "https://files.example/recovery"
    manager._protocol = _RecoveryProtocol()
    manager._saved_map_data = {}
    manager._map_list = {}
    manager._connected = False

    manager.request_recovery_map_list()
