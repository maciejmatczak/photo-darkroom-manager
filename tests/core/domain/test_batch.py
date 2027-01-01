"""Tests for the batch name format: dates, titles, renames."""

import unicodedata

import pytest

from photo_darkroom_manager.core.domain.batch import (
    Batch,
    BatchDate,
    InvalidName,
    NameChange,
)


@pytest.mark.parametrize(
    ("text", "date"),
    [
        ("2026-10", BatchDate(2026, 10)),
        ("2026-1", BatchDate(2026, 1)),
        (" 2026-04-15 ", BatchDate(2026, 4, 15)),
        ("2026-4-5", BatchDate(2026, 4, 5)),
    ],
)
def test_a_date_is_parsed(text: str, date: BatchDate) -> None:
    assert BatchDate.parse(text) == date


@pytest.mark.parametrize(
    ("text", "part"),
    [
        ("2026-13", "month"),
        ("2026-00", "month"),
        ("2026-10-32", "day"),
        ("2026", "date"),
        ("10-2026", "date"),
        ("2026-10-01 x", "date"),
    ],
)
def test_a_bad_date_names_its_part(text: str, part: str) -> None:
    with pytest.raises(InvalidName, match=part):
        BatchDate.parse(text)


def test_a_date_reads_as_its_folder_form() -> None:
    assert str(BatchDate(2026, 4)) == "2026-04"
    assert str(BatchDate(2026, 4, 5)) == "2026-04-05"


@pytest.mark.parametrize(
    ("name", "batch"),
    [
        ("2026-10 Walk", Batch("Camera", BatchDate(2026, 10), "Walk")),
        ("2026-10", Batch("Camera", BatchDate(2026, 10))),
        (
            "2026-04-15 Spring Outing",
            Batch("Camera", BatchDate(2026, 4, 15), "Spring Outing"),
        ),
        ("2026-10 Łąka", Batch("Camera", BatchDate(2026, 10), "Łąka")),
    ],
)
def test_a_folder_name_is_read_and_written_back(name: str, batch: Batch) -> None:
    assert Batch.named("Camera", name) == batch
    assert batch.name == name


@pytest.mark.parametrize(
    "name",
    [
        "2026-10Walk",
        "Undated",
        "2026-1 Walk",
        "2026-10 Trip & Co",
        "2026-13 Walk",
        "2026-00 Walk",
        "2026-01foo",
    ],
)
def test_a_name_that_is_not_a_batch_is_refused(name: str) -> None:
    with pytest.raises(InvalidName):
        Batch.named("Camera", name)


def test_a_batch_belongs_in_the_year_of_its_date() -> None:
    assert Batch("Camera", BatchDate(2026, 10)).year == "2026"


def test_new_strips_names_and_drops_an_empty_title() -> None:
    assert Batch.new(" Camera ", BatchDate(2026, 10), "  ") == Batch(
        "Camera", BatchDate(2026, 10)
    )


@pytest.mark.parametrize("device", ["", "a/b", "..", "CON", "dot."])
def test_an_unsafe_device_is_refused(device: str) -> None:
    with pytest.raises(InvalidName, match="device"):
        Batch.new(device, BatchDate(2026, 10))


def test_a_batch_built_directly_is_checked_too() -> None:
    with pytest.raises(InvalidName):
        Batch("Camera", BatchDate(2026, 10), " padded ")


def test_a_rename_keeps_what_it_does_not_change() -> None:
    batch = Batch("Camera", BatchDate(2026, 10), "Walk")
    assert batch.renamed(NameChange(title="Hike")).name == "2026-10 Hike"
    assert batch.renamed(NameChange(BatchDate(2025, 1, 3))).name == "2025-01-03 Walk"
    assert batch.renamed(NameChange(drop_title=True)).name == "2026-10"
    assert batch.renamed(NameChange()).device == "Camera"


@pytest.mark.parametrize(
    "title", ["Zażółć gęślą jaźń", "Zoé", "Übung_1", "Łódź-2", "Прогулка", "散歩"]
)
def test_a_title_may_use_letters_of_any_language(title: str) -> None:
    assert Batch.new("Camera", BatchDate(2026, 10), title).title == title


@pytest.mark.parametrize("title", ["a.b", "a/b", "a\tb", "a\u200bb", "½", "😀"])
def test_a_title_may_hold_nothing_but_letters_and_digits(title: str) -> None:
    with pytest.raises(InvalidName, match="only letters"):
        Batch.new("Camera", BatchDate(2026, 10), title)


def test_a_typed_title_is_composed_and_a_folders_is_kept() -> None:
    composed = unicodedata.normalize("NFC", "Zażółć")
    decomposed = unicodedata.normalize("NFD", composed)
    plain = Batch("Camera", BatchDate(2026, 10))
    on_disk = Batch.named("Camera", f"2026-10 {decomposed}")

    assert Batch.new("Camera", plain.date, decomposed).title == composed
    assert plain.renamed(NameChange(title=decomposed)).title == composed
    assert on_disk.name == f"2026-10 {decomposed}"
    assert on_disk.renamed(NameChange(title=composed)) == on_disk


def test_a_title_cannot_be_given_and_dropped() -> None:
    with pytest.raises(ValueError, match="dropped"):
        NameChange(title="x", drop_title=True)


@pytest.mark.parametrize(
    ("device", "date", "title", "part"),
    [
        ("Camera", "2026-13", "", "date"),
        ("Camera", "2026-10", "Łąka & Co", "title"),
        ("Camera", "2026-10", "x" * 260, "title"),
        ("", "2026-10", "", "device"),
        ("a/b", "2026-10", "", "device"),
    ],
)
def test_a_refused_name_says_which_part_is_wrong(
    device: str, date: str, title: str, part: str
) -> None:
    with pytest.raises(InvalidName) as refusal:
        Batch.new(device, BatchDate.parse(date), title)

    assert refusal.value.part == part
