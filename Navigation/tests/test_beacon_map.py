import math

from beacon_map import BeaconMap


def _approx(a, b, tol=1e-9):
    return abs(a - b) < tol


def test_from_dict_converts_degrees_to_radians():
    data = {"beacons": [
        {"id": 3, "x": 1.5, "y": -2.0, "theta_deg": 90.0, "size_m": 0.15},
        {"id": 7, "x": 0.0, "y": 0.0, "theta_deg": 180.0, "size_m": 0.15},
    ]}
    m = BeaconMap.from_dict(data)
    assert len(m) == 2
    b3 = m.get(3)
    assert b3 is not None
    assert _approx(b3.pose.x, 1.5) and _approx(b3.pose.y, -2.0)
    assert _approx(b3.pose.theta, math.pi / 2)
    assert _approx(b3.size_m, 0.15)

    b7 = m.get(7)
    assert _approx(b7.pose.theta, math.pi)


def test_get_unknown_id_returns_none():
    m = BeaconMap.from_dict({"beacons": []})
    assert m.get(99) is None
    assert 99 not in m


def test_marker_ids_lists_all_known_ids():
    data = {"beacons": [
        {"id": 1, "x": 0, "y": 0, "theta_deg": 0, "size_m": 0.1},
        {"id": 2, "x": 1, "y": 1, "theta_deg": 0, "size_m": 0.1},
    ]}
    m = BeaconMap.from_dict(data)
    assert sorted(m.marker_ids()) == [1, 2]


def test_duplicate_marker_id_raises():
    data = {"beacons": [
        {"id": 5, "x": 0, "y": 0, "theta_deg": 0, "size_m": 0.1},
        {"id": 5, "x": 1, "y": 1, "theta_deg": 0, "size_m": 0.1},
    ]}
    raised = False
    try:
        BeaconMap.from_dict(data)
    except ValueError:
        raised = True
    assert raised
