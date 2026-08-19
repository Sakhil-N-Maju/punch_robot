"""Unit tests for the IoU tracker and the gaze normalisation."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scrfd import Detection   # noqa: E402
from tracker import IoUTracker, bbox_center_normalised, iou  # noqa: E402


def box(x, y, w=80, h=100, score=0.9):
    return Detection(float(x), float(y), float(x + w), float(y + h), score)


def test_iou_basics():
    assert abs(iou((0, 0, 10, 10), (0, 0, 10, 10)) - 1.0) < 1e-6
    assert iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0
    assert 0.1 < iou((0, 0, 10, 10), (5, 0, 15, 10)) < 0.5


def test_new_face_gets_a_track_id():
    tr = IoUTracker()
    tracks, new = tr.update([box(100, 100)])
    assert len(tracks) == 1 and len(new) == 1
    assert tracks[0].id == new[0]


def test_id_is_stable_while_the_face_moves_slowly():
    tr = IoUTracker()
    tracks, _ = tr.update([box(100, 100)])
    first = tracks[0].id
    for dx in range(1, 20):
        tracks, new = tr.update([box(100 + dx * 3, 100)])
        assert not new, "a slowly moving face must not spawn a second track"
        assert tracks[0].id == first
    assert tracks[0].hits == 20


def test_brief_occlusion_keeps_the_track():
    tr = IoUTracker(max_missed=8)
    tracks, _ = tr.update([box(100, 100)])
    first = tracks[0].id
    for _ in range(5):                      # face lost for 5 frames
        tracks, new = tr.update([])
        assert not new
    tracks, new = tr.update([box(100, 100)])
    assert not new, "reappearing inside max_missed must reuse the track"
    assert tracks[0].id == first


def test_long_absence_drops_the_track():
    tr = IoUTracker(max_missed=3)
    tr.update([box(100, 100)])
    for _ in range(5):
        tr.update([])
    tracks, new = tr.update([box(100, 100)])
    assert new, "after max_missed the next face is a NEW person, not the old one"
    assert tracks[0].id != 1


def test_two_faces_keep_separate_ids():
    tr = IoUTracker()
    tr.update([box(50, 100), box(400, 100)])
    tracks, new = tr.update([box(55, 100), box(405, 100)])
    assert not new
    assert len({t.id for t in tracks}) == 2


def test_primary_is_the_largest_visible_face():
    tr = IoUTracker()
    tr.update([box(50, 100, w=60, h=70), box(300, 100, w=160, h=200)])
    p = tr.primary()
    assert p.det.width == 160


def test_primary_respects_min_px():
    tr = IoUTracker()
    tr.update([box(50, 100, w=30, h=40)])
    assert tr.primary(min_px=48) is None


def test_gaze_normalisation_centre_and_edges():
    centre = Detection(300, 220, 340, 260, 0.9)      # centre of 640x480
    x, y = bbox_center_normalised(centre, 640, 480)
    assert abs(x) < 1e-6 and abs(y) < 1e-6

    left = Detection(0, 220, 40, 260, 0.9)
    x, _ = bbox_center_normalised(left, 640, 480)
    assert x < -0.9

    right = Detection(600, 220, 640, 260, 0.9)
    x, _ = bbox_center_normalised(right, 640, 480)
    assert x > 0.9


def test_gaze_deadzone_stops_jitter():
    nearly_centre = Detection(305, 225, 345, 265, 0.9)
    x, y = bbox_center_normalised(nearly_centre, 640, 480, deadzone=0.1)
    assert x == 0.0 and y == 0.0


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all tracker tests passed")
