"""Tests for the user's devices as one line of text."""

import pytest

from photo_darkroom_manager.core.domain.batch import InvalidName
from photo_darkroom_manager.core.domain.device_names import DeviceNames


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ("Camera", ("Camera",)),
        ("Phone, Camera,Drone", ("Phone", "Camera", "Drone")),
        ("  My camera ,, Phone, ", ("My camera", "Phone")),
        ("Żółty aparat", ("Żółty aparat",)),
        ("", ()),
        (" , ", ()),
    ],
)
def test_names_are_read_in_the_order_given(text: str, names: tuple[str, ...]) -> None:
    assert DeviceNames(text).names == names


@pytest.mark.parametrize("wrong", ["a:b", "a/b", "..", "dot.", "CON", "publish"])
def test_a_name_that_cannot_be_a_folder_is_quoted(wrong: str) -> None:
    with pytest.raises(InvalidName, match="cannot be used") as refused:
        _ = DeviceNames(f"Camera, {wrong}").names
    assert str(refused.value).startswith(f'"{wrong}"')


def test_one_device_twice_is_refused_ignoring_case() -> None:
    with pytest.raises(InvalidName, match='"Camera" and "camera"'):
        _ = DeviceNames("Camera, Phone, camera").names


def test_added_devices_come_last_and_none_twice() -> None:
    names = DeviceNames("Camera,Phone,")
    assert names.with_added(["Drone", "camera"]).text == "Camera, Phone, Drone"


@pytest.mark.parametrize("name", ["a, b", "a:b", "PHOTOS"])
def test_a_device_that_cannot_be_read_back_is_not_added(name: str) -> None:
    with pytest.raises(InvalidName):
        DeviceNames("Camera").with_added([name])


def test_a_problem_is_told_without_raising() -> None:
    assert DeviceNames("Camera, Phone").problem() is None
    assert "PHOTOS" in (DeviceNames("PHOTOS").problem() or "")
