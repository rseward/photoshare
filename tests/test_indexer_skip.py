import os
import sys
import time
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import indexing


def _run(tmp_path, monkeypatch, db_paths, **kwargs):
    """Runs the indexer with a mocked DB/Pool and returns (jobs, photo_root)."""
    photo_root = tmp_path / "photos"
    monkeypatch.setenv("PHOTOSHARE_PHOTO_DIRS", str(photo_root))
    monkeypatch.delenv("PHOTOSHARE_PHOTO_IGNORE_PATS", raising=False)

    rows = [{'path': str(p), 'datetime_taken': None, 'metadata_extraction_attempts': 1} for p in db_paths]
    mock_conn = MagicMock()
    mock_conn.execute.side_effect = [rows, []]

    with patch('app.database.get_db_connection', return_value=mock_conn), \
         patch('app.indexing.Pool') as mock_pool:
        pool = mock_pool.return_value.__enter__.return_value
        pool.imap_unordered.return_value = []
        indexing.run_indexing(**kwargs)
        jobs = [j[0] for j in pool.imap_unordered.call_args[0][1]] if pool.imap_unordered.called else []
    return jobs, photo_root


def _setup(tmp_path):
    photo_root = tmp_path / "photos"
    photo_root.mkdir()
    old = photo_root / "old.jpg"
    new = photo_root / "new.jpg"
    old.touch()
    new.touch()
    now = time.time()
    os.utime(old, (now - 1000, now - 1000))
    os.utime(new, (now + 1000, now + 1000))
    return photo_root, old, new


def _set_last_index(photo_root, ts):
    meta = photo_root / ".photoshare"
    meta.mkdir(exist_ok=True)
    (meta / "last_index").write_text(f"{ts}\n")


def test_skips_unmodified_known_photos(tmp_path, monkeypatch):
    photo_root, old, new = _setup(tmp_path)
    _set_last_index(photo_root, time.time())
    jobs, _ = _run(tmp_path, monkeypatch, [old, new])
    assert jobs == [new]


def test_unknown_path_not_skipped_even_if_old(tmp_path, monkeypatch):
    photo_root, old, new = _setup(tmp_path)
    _set_last_index(photo_root, time.time())
    jobs, _ = _run(tmp_path, monkeypatch, [])  # nothing in DB
    assert sorted(jobs) == sorted([old, new])


def test_no_last_index_processes_everything(tmp_path, monkeypatch):
    photo_root, old, new = _setup(tmp_path)
    jobs, _ = _run(tmp_path, monkeypatch, [old, new])
    assert sorted(jobs) == sorted([old, new])


def test_full_ignores_last_index(tmp_path, monkeypatch):
    photo_root, old, new = _setup(tmp_path)
    _set_last_index(photo_root, time.time())
    jobs, _ = _run(tmp_path, monkeypatch, [old, new], full=True)
    assert sorted(jobs) == sorted([old, new])


def test_invalid_last_index_treated_as_missing(tmp_path, monkeypatch):
    photo_root, old, new = _setup(tmp_path)
    meta = photo_root / ".photoshare"
    meta.mkdir()
    (meta / "last_index").write_text("garbage")
    jobs, _ = _run(tmp_path, monkeypatch, [old, new])
    assert sorted(jobs) == sorted([old, new])


def test_records_start_time_after_run(tmp_path, monkeypatch):
    photo_root, old, new = _setup(tmp_path)
    before = time.time()
    _run(tmp_path, monkeypatch, [])
    recorded = float((photo_root / ".photoshare" / "last_index").read_text())
    assert before <= recorded <= time.time()


def test_records_time_even_when_nothing_to_process(tmp_path, monkeypatch):
    photo_root, old, new = _setup(tmp_path)
    os.utime(new, (time.time() - 500, time.time() - 500))
    _set_last_index(photo_root, 1.0)
    # Everything known and older than a later last_index -> nothing to do
    _set_last_index(photo_root, time.time())
    jobs, _ = _run(tmp_path, monkeypatch, [old, new])
    assert jobs == []
    assert float((photo_root / ".photoshare" / "last_index").read_text()) >= time.time() - 60


def test_full_run_also_records_time(tmp_path, monkeypatch):
    photo_root, old, new = _setup(tmp_path)
    _run(tmp_path, monkeypatch, [], full=True)
    assert (photo_root / ".photoshare" / "last_index").exists()


def test_unwritable_metadata_does_not_fail(tmp_path, monkeypatch):
    photo_root, old, new = _setup(tmp_path)
    (photo_root / ".photoshare").write_text("a file, not a dir")
    jobs, _ = _run(tmp_path, monkeypatch, [])
    assert sorted(jobs) == sorted([old, new])
