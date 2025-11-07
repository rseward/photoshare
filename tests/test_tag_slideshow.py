import os
import sys
import pytest
import time
import sqlite3
from fastapi.testclient import TestClient
import importlib

# Add project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import the modules that will need reloading
from app import main, database

@pytest.fixture(scope="session")
def sample_photos_path():
    """Returns the absolute path to the sample_photos directory."""
    return os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'sample_photos'))

@pytest.fixture(scope="function")
def test_client(monkeypatch, sample_photos_path, tmp_path):
    """
    Creates a TestClient with a patched environment for each test function.
    """
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("PHOTOSHARE_DATABASE_FILE", str(db_path))
    monkeypatch.setenv("PHOTOSHARE_API_KEY", "test_key")
    monkeypatch.setenv("PHOTOSHARE_PHOTO_DIRS", sample_photos_path)
    monkeypatch.setenv("PHOTOSHARE_PHOTO_IGNORE_PATS", "")

    # Reload the modules to ensure the patched environment is used
    importlib.reload(database)
    importlib.reload(main)

    with TestClient(main.app) as client:
        # Wait for the background thread to initialize and index the photos
        timeout = 10
        start_time = time.time()
        conn = sqlite3.connect(db_path, timeout=timeout)
        while time.time() - start_time < timeout:
            try:
                count = conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
                if count > 0:
                    break
            except sqlite3.OperationalError:
                time.sleep(0.1)
        else:
            pytest.fail("Timeout waiting for photo index to populate.")

        # Tag some photos for testing
        photo_count = conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0]

        # Get all photo IDs
        photo_ids = [row[0] for row in conn.execute("SELECT id FROM photos ORDER BY id").fetchall()]

        # Tag photos based on available photos
        # We need at least 2 photos for vacation tag, and leave some untagged if possible
        if len(photo_ids) >= 1:
            conn.execute("UPDATE photos SET tags = 'vacation, beach' WHERE id = ?", (photo_ids[0],))
        if len(photo_ids) >= 2:
            conn.execute("UPDATE photos SET tags = 'vacation, mountain' WHERE id = ?", (photo_ids[1],))
        if len(photo_ids) >= 4:
            # Only tag the 3rd photo if we have at least 4 photos (to leave some untagged)
            conn.execute("UPDATE photos SET tags = 'family' WHERE id = ?", (photo_ids[2],))

        conn.commit()
        conn.close()

        yield client

def test_tag_filter_sequence(test_client):
    """
    Tests that the tag filter sequence returns only photos with the specified tag.
    """
    headers = {"Authorization": "Client-ID test_key"}

    # Test filtering by 'vacation' tag
    response = test_client.get("/photos/sequence/vacation", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert "tags" in data
    # Verify the photo has the 'vacation' tag
    assert data["tags"] is not None
    assert "vacation" in data["tags"].lower()

def test_tag_filter_navigation(test_client):
    """
    Tests that navigation (next/previous) works correctly with tag filtering.
    """
    headers = {"Authorization": "Client-ID test_key"}

    # Get first photo with 'vacation' tag
    response = test_client.get("/photos/sequence/vacation", headers=headers)
    assert response.status_code == 200
    first_photo = response.json()
    first_photo_id = first_photo["id"]
    assert "vacation" in first_photo["tags"].lower()

    # Navigate to next photo with 'vacation' tag
    response = test_client.get(
        f"/photos/sequence/vacation?current_photo_id={first_photo_id}&direction=next",
        headers=headers
    )
    assert response.status_code == 200
    second_photo = response.json()

    # Should get a different photo (or wrap around to the same if only one vacation photo)
    assert "vacation" in second_photo["tags"].lower()

def test_tag_filter_wraparound(test_client):
    """
    Tests that wraparound works correctly when navigating through tag-filtered photos.
    """
    headers = {"Authorization": "Client-ID test_key"}

    # Get first vacation photo
    response = test_client.get("/photos/sequence/vacation", headers=headers)
    assert response.status_code == 200
    first_photo = response.json()
    first_id = first_photo["id"]

    # Navigate through all vacation photos until we wrap around
    current_id = first_id
    visited_ids = [current_id]
    max_iterations = 10  # Safety limit

    for i in range(max_iterations):
        response = test_client.get(
            f"/photos/sequence/vacation?current_photo_id={current_id}&direction=next",
            headers=headers
        )
        assert response.status_code == 200
        photo = response.json()
        current_id = photo["id"]

        if current_id == first_id:
            # Successfully wrapped around
            break

        if current_id not in visited_ids:
            visited_ids.append(current_id)
        else:
            # We've visited this photo before but it's not the first one
            pytest.fail(f"Unexpected loop detected at photo {current_id}")
    else:
        pytest.fail("Did not wrap around within max iterations")

    # Verify we wrapped back to the first photo
    assert current_id == first_id

def test_tag_filter_shuffle_mode(test_client):
    """
    Tests that shuffle mode works with tag filtering.
    """
    headers = {"Authorization": "Client-ID test_key"}

    # Get first photo with vacation tag in shuffle mode
    response = test_client.get("/photos/sequence/vacation-shuffle", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert "shuffle_id" in data
    assert "vacation" in data["tags"].lower()

    # Use the shuffle_id for navigation
    shuffle_id = data["shuffle_id"]
    first_photo_id = data["id"]

    # Navigate to next photo with same shuffle_id
    response = test_client.get(
        f"/photos/sequence/vacation-shuffle?current_photo_id={first_photo_id}&direction=next&shuffle_id={shuffle_id}",
        headers=headers
    )
    assert response.status_code == 200
    next_photo = response.json()
    assert "vacation" in next_photo["tags"].lower()
    assert next_photo["shuffle_id"] == shuffle_id

def test_special_sequences_still_work(test_client):
    """
    Tests that special sequences (new, tagged, untagged) still work after our changes.
    """
    headers = {"Authorization": "Client-ID test_key"}

    # Test 'new' sequence
    response = test_client.get("/photos/sequence/new", headers=headers)
    assert response.status_code == 200
    assert "id" in response.json()

    # Test 'tagged' sequence
    response = test_client.get("/photos/sequence/tagged", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["tags"] is not None and data["tags"] != ""

    # Test 'untagged' sequence (only if untagged photos exist)
    response = test_client.get("/photos/sequence/untagged", headers=headers)
    # Status could be 200 (untagged photos exist) or 404 (all photos are tagged)
    assert response.status_code in [200, 404]
    if response.status_code == 200:
        data = response.json()
        assert data["tags"] is None or data["tags"] == ""

def test_tag_not_found(test_client):
    """
    Tests that requesting a tag with no matching photos returns 404.
    """
    headers = {"Authorization": "Client-ID test_key"}

    # Request a tag that doesn't exist
    response = test_client.get("/photos/sequence/nonexistenttag12345", headers=headers)
    assert response.status_code == 404

def test_tag_filter_previous_navigation(test_client):
    """
    Tests that previous navigation works correctly with tag filtering.
    """
    headers = {"Authorization": "Client-ID test_key"}

    # Get first photo with 'vacation' tag
    response = test_client.get("/photos/sequence/vacation", headers=headers)
    assert response.status_code == 200
    first_photo = response.json()
    first_photo_id = first_photo["id"]

    # Navigate to previous (should wrap around to last vacation photo)
    response = test_client.get(
        f"/photos/sequence/vacation?current_photo_id={first_photo_id}&direction=previous",
        headers=headers
    )
    assert response.status_code == 200
    prev_photo = response.json()
    assert "vacation" in prev_photo["tags"].lower()

def test_slideshow_page_with_tag(test_client):
    """
    Tests that the slideshow page loads correctly with a tag filter.
    """
    # Request the slideshow page with a tag
    response = test_client.get("/ui/slideshow/vacation")
    assert response.status_code == 200
    assert b"vacation" in response.content

def test_slideshow_page_with_special_sequence(test_client):
    """
    Tests that the slideshow page loads correctly with special sequences.
    """
    # Test with 'new' sequence
    response = test_client.get("/ui/slideshow/new")
    assert response.status_code == 200

    # Test with 'tagged' sequence
    response = test_client.get("/ui/slideshow/tagged")
    assert response.status_code == 200

    # Test with 'untagged' sequence
    response = test_client.get("/ui/slideshow/untagged")
    assert response.status_code == 200
