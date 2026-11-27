"""Spec workspaces: R-FUNC-IMP-014."""

from datetime import UTC, datetime

from servemi.importing.workspace import create_workspace, prune_failed, runs, set_latest


def at(second):
    return datetime(2026, 11, 27, 10, 2, second, tzinfo=UTC)


def test_a_workspace_is_named_by_the_utc_timestamp_and_a_second_run_in_the_same_second_gets_a_suffix(
    tmp_path,
):
    first = create_workspace(tmp_path / "specs", "knn", at(11))
    second = create_workspace(tmp_path / "specs", "knn", at(11))
    third = create_workspace(tmp_path / "specs", "knn", at(11))
    assert [p.name for p in (first, second, third)] == [
        "20261127T100211Z",
        "20261127T100211Z-2",
        "20261127T100211Z-3",
    ]
    assert [p.name for p in runs(first.parent)] == [p.name for p in (first, second, third)]


def test_specs_gets_a_gitignore_that_ignores_everything(tmp_path):
    create_workspace(tmp_path / "specs", "knn", at(1))
    assert (tmp_path / "specs" / ".gitignore").read_text() == "*\n"


def test_latest_is_a_relative_symlink_that_moves(tmp_path):
    first = create_workspace(tmp_path / "specs", "knn", at(1))
    set_latest(first)
    link = first.parent / "latest"
    assert link.is_symlink() and link.readlink().as_posix() == first.name
    second = create_workspace(tmp_path / "specs", "knn", at(2))
    set_latest(second)
    assert link.readlink().as_posix() == second.name


def test_failed_workspaces_are_pruned_oldest_first_and_successful_ones_never(tmp_path):
    made = [create_workspace(tmp_path / "specs", "knn", at(s)) for s in range(1, 9)]
    for index in (1, 4):  # two successful runs
        (made[index] / "spec.yaml").write_text("x")
    set_latest(made[-1])
    removed = prune_failed(made[0].parent, keep=3)
    assert [p.name for p in removed] == [made[0].name, made[2].name, made[3].name]
    left = [p.name for p in runs(made[0].parent)]
    assert made[1].name in left and made[4].name in left  # successful
    failed_left = [n for n in left if n not in (made[1].name, made[4].name)]
    assert failed_left == [made[5].name, made[6].name, made[7].name]


def test_the_workspace_latest_points_to_is_never_pruned(tmp_path):
    made = [create_workspace(tmp_path / "specs", "knn", at(s)) for s in range(1, 5)]
    set_latest(made[0])  # an old failed run is the latest
    prune_failed(made[0].parent, keep=1)
    left = [p.name for p in runs(made[0].parent)]
    assert made[0].name in left


def test_a_pruned_name_is_not_reused_within_the_second(tmp_path):
    made = [create_workspace(tmp_path / "specs", "knn", at(5)) for _ in range(4)]
    prune_failed(made[0].parent, keep=1)
    again = create_workspace(tmp_path / "specs", "knn", at(5))
    assert again.name == "20261127T100205Z-5"
    assert runs(again.parent)[-1] == again
