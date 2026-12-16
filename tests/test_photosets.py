import importlib
import os
import sqlite3
import sys

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import database, main, photosets

HEADERS = {"Authorization": "Client-ID test_key"}

# (path, tags, deleted)
PHOTOS = [
    ("a.jpg", "family, Beach", False),
    ("b.jpg", "family, work", False),
    ("c.jpg", "dana", False),
    ("d.jpg", "dan, new york", False),
    ("e.jpg", "Family,beach ,kids", False),
    ("f.jpg", "50%_off", False),
    ("g.jpg", "family", True),   # deleted: never shown
    ("h.jpg", "", False),        # untagged
    ("i.jpg", None, False),      # untagged
]


@pytest.fixture
def client(monkeypatch, tmp_path):
    empty_photo_dir = tmp_path / "photos"
    empty_photo_dir.mkdir()
    monkeypatch.setenv("PHOTOSHARE_DATABASE_FILE", str(tmp_path / "test.db"))
    monkeypatch.setenv("PHOTOSHARE_API_KEY", "test_key")
    monkeypatch.setenv("PHOTOSHARE_PHOTO_DIRS", str(empty_photo_dir))
    monkeypatch.setenv("PHOTOSHARE_PHOTO_IGNORE_PATS", "")
    importlib.reload(database)
    importlib.reload(photosets)
    importlib.reload(main)
    database.init_db()
    conn = database.get_db_connection()
    for path, tags, deleted in PHOTOS:
        conn.execute(
            "INSERT INTO photos (path, width, height, tags, datetime_added, datetime_deleted, md5sum) "
            "VALUES (?, 100, 100, ?, '2024-01-01T00:00:00', ?, ?)",
            (path, tags, "2024-02-01T00:00:00" if deleted else None, path),
        )
    conn.commit()
    conn.close()
    with TestClient(main.app) as c:
        yield c


def member_paths(*photoset_defs):
    sets = [{"name": "", "include_tags": i, "exclude_tags": e} for i, e in photoset_defs]
    where, params = photosets.photoset_filter(sets)
    conn = database.get_db_connection()
    try:
        return sorted(r["path"] for r in conn.execute(f"SELECT path FROM photos WHERE {where}", params))
    finally:
        conn.close()


# ---- matching logic ---------------------------------------------------------

def test_normalize_tags():
    assert photosets.normalize_tags(" Family, beach ,, FAMILY") == ["family", "beach"]
    assert photosets.normalize_tags(["A", " a ", "b"]) == ["a", "b"]
    assert photosets.normalize_tags(None) == []


def test_include_matches_any_tag_case_insensitive(client):
    assert member_paths((["family"], [])) == ["a.jpg", "b.jpg", "e.jpg"]
    assert member_paths((["beach"], [])) == ["a.jpg", "e.jpg"]
    assert member_paths((["kids", "work"], [])) == ["b.jpg", "e.jpg"]


def test_tags_match_whole_tags_only(client):
    assert member_paths((["dan"], [])) == ["d.jpg"]       # not 'dana'
    assert member_paths((["dana"], [])) == ["c.jpg"]
    assert member_paths((["york"], [])) == []              # part of 'new york'
    assert member_paths((["new york"], [])) == ["d.jpg"]


def test_exclude_removes_photos(client):
    assert member_paths((["family"], ["beach"])) == ["b.jpg"]


def test_empty_include_means_all_tagged_photos(client):
    assert member_paths(([], [])) == ["a.jpg", "b.jpg", "c.jpg", "d.jpg", "e.jpg", "f.jpg"]
    assert member_paths(([], ["family"])) == ["c.jpg", "d.jpg", "f.jpg"]


def test_multiple_photosets_are_unioned(client):
    assert member_paths((["dan"], []), (["work"], [])) == ["b.jpg", "d.jpg"]


def test_deleted_and_untagged_photos_never_match(client):
    assert "g.jpg" not in member_paths((["family"], []))
    assert "h.jpg" not in member_paths(([], []))
    assert "i.jpg" not in member_paths(([], []))


def test_like_wildcards_in_tags_are_literal(client):
    assert member_paths((["50%_off"], [])) == ["f.jpg"]
    assert member_paths((["%"], [])) == []
    assert member_paths((["_"], [])) == []


# ---- CRUD -------------------------------------------------------------------

def test_save_normalizes_and_lists(client):
    saved = photosets.save_photoset("Family", "Family, Beach", ["Work"])
    assert saved["name"] == "Family"
    assert saved["include_tags"] == ["family", "beach"]
    assert saved["exclude_tags"] == ["work"]
    assert [p["name"] for p in photosets.list_photosets()] == ["Family"]


def test_names_are_unique_case_insensitively(client):
    photosets.save_photoset("Family", ["family"], [])
    with pytest.raises(photosets.PhotosetError, match="already exists"):
        photosets.save_photoset("FAMILY", ["x"], [])


@pytest.mark.parametrize("name", ["", "   ", "x" * 65])
def test_invalid_names_rejected(client, name):
    with pytest.raises(photosets.PhotosetError):
        photosets.save_photoset(name, ["a"], [])


def test_include_exclude_overlap_rejected(client):
    with pytest.raises(photosets.PhotosetError, match="both included and excluded"):
        photosets.save_photoset("x", ["a", "b"], ["B"])


def test_unknown_photoset_lookup(client):
    with pytest.raises(photosets.PhotosetError, match="nope"):
        photosets.get_photosets(["nope"])


# ---- API --------------------------------------------------------------------

def test_photoset_api_requires_key(client):
    assert client.get("/photosets").status_code == 401
    assert client.post("/photosets", json={"name": "x"}).status_code == 401
    assert client.delete("/photosets/1").status_code == 401
    assert client.get("/photosets/preview").status_code == 401


def test_photoset_api_crud(client):
    created = client.post("/photosets", headers=HEADERS,
                          json={"name": "family", "include_tags": ["family"], "exclude_tags": []})
    assert created.status_code == 201
    pid = created.json()["id"]

    assert [p["name"] for p in client.get("/photosets", headers=HEADERS).json()] == ["family"]

    updated = client.put(f"/photosets/{pid}", headers=HEADERS,
                         json={"name": "family2", "include_tags": "family, kids", "exclude_tags": "work"})
    assert updated.status_code == 200
    assert updated.json()["include_tags"] == ["family", "kids"]
    assert updated.json()["exclude_tags"] == ["work"]

    assert client.delete(f"/photosets/{pid}", headers=HEADERS).status_code == 204
    assert client.get("/photosets", headers=HEADERS).json() == []
    assert client.delete(f"/photosets/{pid}", headers=HEADERS).status_code == 404
    assert client.put(f"/photosets/{pid}", headers=HEADERS, json={"name": "x"}).status_code == 404


def test_photoset_api_validation_errors(client):
    client.post("/photosets", headers=HEADERS, json={"name": "family", "include_tags": ["family"]})
    dup = client.post("/photosets", headers=HEADERS, json={"name": "Family", "include_tags": ["x"]})
    assert dup.status_code == 400 and "already exists" in dup.json()["detail"]
    assert client.post("/photosets", headers=HEADERS, json={"name": ""}).status_code == 400
    assert client.post("/photosets", headers=HEADERS, content="not json").status_code == 400


def test_photoset_preview(client):
    r = client.get("/photosets/preview", headers=HEADERS, params={"include": "family", "exclude": "beach"})
    assert r.status_code == 200
    data = r.json()
    assert data["photo_count"] == 1
    assert {t["tag"] for t in data["tags"]} == {"family", "work"}


def _walk(client, query, steps=20):
    """Follows 'next' from the first photo until the sequence wraps; returns ids seen."""
    first = client.get(f"/photos/sequence/tagged-shuffle?shuffle_id=7{query}", headers=HEADERS)
    assert first.status_code == 200
    ids = [first.json()["id"]]
    for _ in range(steps):
        r = client.get(f"/photos/sequence/tagged-shuffle?shuffle_id=7&direction=next&current_photo_id={ids[-1]}{query}",
                       headers=HEADERS)
        assert r.status_code == 200
        if r.json()["id"] == ids[0]:
            break
        ids.append(r.json()["id"])
    return ids


def _paths(ids):
    conn = database.get_db_connection()
    try:
        return sorted(conn.execute(f"SELECT path FROM photos WHERE id IN ({','.join(map(str, ids))})").fetchall()[i][0]
                      for i in range(len(ids)))
    finally:
        conn.close()


def test_sequence_restricted_to_photoset_and_wraps(client):
    photosets.save_photoset("family", ["family"], ["beach"])
    photosets.save_photoset("dans", ["dan", "dana"], [])
    assert _paths(_walk(client, "&photoset=family")) == ["b.jpg"]
    assert _paths(_walk(client, "&photoset=dans")) == ["c.jpg", "d.jpg"]
    assert _paths(_walk(client, "&photoset=family&photoset=dans")) == ["b.jpg", "c.jpg", "d.jpg"]


def test_sequence_without_photoset_unchanged(client):
    assert _paths(_walk(client, "")) == ["a.jpg", "b.jpg", "c.jpg", "d.jpg", "e.jpg", "f.jpg"]


def test_sequence_unknown_photoset_404(client):
    r = client.get("/photos/sequence/tagged-shuffle?photoset=ghost", headers=HEADERS)
    assert r.status_code == 404


def test_photoframe_page_receives_photosets(client):
    photosets.save_photoset("family", ["family"], [])
    page = client.get("/ui/photoframe?photoset=family")
    assert page.status_code == 200
    assert 'const photosetNames = ["family"]' in page.text
    assert "const photosetNames = []" in client.get("/ui/photoframe").text
    assert client.get("/ui/photoframe?photoset=ghost").status_code == 404


def test_dashboard_offers_photoset_dropdown(client):
    photosets.save_photoset("family", ["family"], [])
    page = client.get("/ui/dashboard")
    assert page.status_code == 200
    assert 'class="multi-select"' in page.text
    assert 'value="family"' in page.text
    assert "/ui/photosets" in page.text


def test_photosets_page(client):
    photosets.save_photoset("family", ["family"], [])
    page = client.get("/ui/photosets")
    assert page.status_code == 200
    assert '"name": "family"' in page.text or '"name":"family"' in page.text


# ---- CLI --------------------------------------------------------------------

def run_cli(*args):
    import photoset
    importlib.reload(photoset)
    return CliRunner().invoke(photoset.cli, list(args))


def test_cli_list(client):
    assert "No photosets defined" in run_cli("list").output
    photosets.save_photoset("family", ["family"], ["beach"])
    out = run_cli("list").output
    assert "family" in out and "include: family" in out and "exclude: beach" in out


def test_cli_show_lists_tags_with_counts(client):
    photosets.save_photoset("family", ["family"], [])
    result = run_cli("show", "family")
    assert result.exit_code == 0, result.output
    assert "Matching photos: 3 (50% of 6 tagged photos)" in result.output
    assert "Tags in this photoset (4):" in result.output
    assert "family" in result.output and "kids" in result.output
    assert "dana" not in result.output


def test_cli_show_missing_and_multiple(client):
    photosets.save_photoset("family", ["family"], [])
    photosets.save_photoset("dans", ["dan"], [])
    result = run_cli("show", "family", "dans", "--missing", "--sort", "name")
    assert result.exit_code == 0, result.output
    covered, uncovered = result.output.split("Tags NOT covered")
    assert "new york" in covered
    assert "dana" in uncovered and "50%_off" in uncovered
    assert "kids" not in uncovered


def test_cli_show_unknown_photoset(client):
    result = run_cli("show", "ghost")
    assert result.exit_code != 0
    assert "Unknown photoset" in result.output
