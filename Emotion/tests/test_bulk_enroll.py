"""Unit tests for tools/bulk_enroll.py's folder-scanning logic.

discover_people() is pure filesystem grouping -- no cv2, no models -- so it
is tested here against real temp directories rather than mocked, and the
image files inside are empty placeholders: grouping only looks at names.
"""

import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bulk_enroll import discover_people, _strip_counter_suffix  # noqa: E402


def _touch(*parts):
    path = os.path.join(*parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "a").close()
    return path


class TempFolder:
    def __enter__(self):
        self.path = tempfile.mkdtemp(prefix="bulk_enroll_test_")
        return self.path

    def __exit__(self, *exc):
        shutil.rmtree(self.path, ignore_errors=True)


def test_strip_counter_suffix_handles_common_patterns():
    assert _strip_counter_suffix("Alice_1") == "Alice"
    assert _strip_counter_suffix("Alice-2") == "Alice"
    assert _strip_counter_suffix("Alice (3)") == "Alice"
    assert _strip_counter_suffix("Alice") == "Alice"
    assert _strip_counter_suffix("Dr Sarika S") == "Dr Sarika S"


def test_subfolder_layout_groups_by_directory_name():
    with TempFolder() as root:
        _touch(root, "Alice", "front.jpg")
        _touch(root, "Alice", "left.jpg")
        _touch(root, "Bob", "photo.jpg")
        people = discover_people(root)
        assert set(people) == {"Alice", "Bob"}
        assert len(people["Alice"]) == 2
        assert len(people["Bob"]) == 1


def test_flat_layout_groups_by_stripped_stem():
    with TempFolder() as root:
        _touch(root, "Alice_1.jpg")
        _touch(root, "Alice_2.jpg")
        _touch(root, "Bob.jpg")
        people = discover_people(root)
        assert set(people) == {"Alice", "Bob"}
        assert len(people["Alice"]) == 2
        assert len(people["Bob"]) == 1


def test_non_image_files_are_ignored():
    with TempFolder() as root:
        _touch(root, "Alice.jpg")
        _touch(root, "notes.txt")
        _touch(root, "Alice.jpg.tmp")
        people = discover_people(root)
        assert people == {"Alice": [os.path.join(root, "Alice.jpg")]}


def test_empty_folder_yields_no_people():
    with TempFolder() as root:
        assert discover_people(root) == {}


def test_subfolder_and_flat_layouts_can_combine():
    """Not the recommended layout, but must not crash or silently drop
    either group -- --dry-run is what catches a confusing mix like this."""
    with TempFolder() as root:
        _touch(root, "Alice", "front.jpg")
        _touch(root, "Bob.jpg")
        people = discover_people(root)
        assert set(people) == {"Alice", "Bob"}


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all bulk_enroll tests passed")
