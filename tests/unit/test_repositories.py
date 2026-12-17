import pytest

from dicom_copilot.repositories.local import RecordNotFound, RepositoryError, contained_path


@pytest.mark.parametrize(
    "reference",
    [
        "../secret",
        "/etc/passwd",
        "C:/secret",
        "\\\\host\\secret",
        "dir\\..\\secret",
        "file:secret",
        "",
    ],
)
def test_paths_cannot_escape(tmp_path, reference):
    with pytest.raises(ValueError):
        contained_path(tmp_path, reference)


def test_missing_records_and_corrupt_data(repository, tmp_path):
    with pytest.raises(RecordNotFound):
        repository.print_job("../../secret")
    with pytest.raises(RecordNotFound):
        repository.incident("INC-999")
    with pytest.raises(RepositoryError):
        repository.read_json("missing.json")


def test_symlink_escape(tmp_path):
    outside = tmp_path / "outside"
    root = tmp_path / "root"
    outside.mkdir()
    root.mkdir()
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Windows symlink privilege unavailable")
    with pytest.raises(ValueError):
        contained_path(root, "link/secret.json")
