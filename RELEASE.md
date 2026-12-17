# Release Notes

## v0.4.0.5

### Features

- **Photosets:** Define named groups of photos driven by tags (for example `family`). Each photoset has tags to include and tags to exclude: a photo belongs if it has any include tag and none of the exclude tags. With no include tags, every tagged photo qualifies. Tags are matched as whole tags, ignoring case, so `dan` no longer matches `dana`.
- **Photoset Management Page:** New page at `/ui/photosets` (a "Manage Photosets" button on the dashboard) to create, edit and delete photosets, with a live preview of how many photos match and which tags they carry.
- **Photo Frame Photosets:** The dashboard has a drop-down to choose one or more photosets before starting Photo Frame Mode, and remembers your last choice. With several chosen, photos from any of them are shown; with none chosen, all tagged photos are shown as before. Direct links work too: `/ui/photoframe?photoset=family&photoset=vacation`.
- **Photoset CLI:** `python photoset.py list` and `python photoset.py show <name>...` list the tags (with counts) on the photos a photoset would show, so you can judge whether it is comprehensive enough. `--missing` also lists tags the photoset does not cover.

### Testing

- Added `tests/test_photosets.py` (29 tests) covering tag matching, create/edit/delete, the API and its authentication, photo frame filtering and wraparound, the dashboard drop-down, and the CLI.

### Other

- Added `docs/ui-patterns.md` describing the management-page, launcher and CLI conventions for similar future features, plus a Photosets section in the README.
- Added a `photosets` table to the database; it is created automatically on startup.

## v0.4.0.4

### Features

- **Faster Indexing:** Normal index runs now skip photos that are already indexed and haven't been modified since the last run, so they no longer read and checksum every file. Each photo folder keeps a small `.photoshare/last_index` file recording when it was last indexed. The timestamp is updated after every run.
- **Full Index Option:** `python indexer.py index --full` restores the original behavior (checksum every photo, ignore the timestamp). Use it after restoring or copying files that keep old modification dates.
- **Photo Frame Clock:** Photo frame mode now shows a large, transparent digital clock along the bottom of the screen.
- **Photo Frame Fullscreen:** A fullscreen button in the top-left corner of the photo frame toggles fullscreen on browsers that support it (some TV browsers may ignore it).
- **Dashboard Link:** The dashboard now has a "Photo Frame Mode" button.

### Bug Fixes

- **Photo Frame Menu:** The hamburger menu now toggles reliably with a tap, and hides again on a second tap or after 15 seconds.
- **Stale Styles:** CSS is now loaded with a version that changes each time the app starts, so browsers and TVs pick up style updates after a restart instead of using a cached copy.

### Testing

- Added `tests/test_indexer_skip.py` (9 tests) covering the skip logic, `--full`, timestamp recording, and unwritable folders.
- Extended the photo frame page test to check for the clock, fullscreen button, and cache-busted stylesheet.

### Other

- Added indexing documentation (`docs/indexing/logic.html`) and README sections for incremental indexing and Photo Frame mode.
- Added `photoshare.log` to `.gitignore`.

## v0.4.0.3

### Features

- **Photo Frame Mode:** New view at `/ui/photoframe/` for unobstructed display of photos. It shuffles through tagged photos with no editing controls (no tagging, deletion, or rotation). Normally only a hamburger button is visible; clicking it briefly shows navigation (home, previous, pause, next) for 15 seconds, then hides it again.
- **Icon Buttons:** Previous, Next, and Pause buttons now use icons (⏮ ⏭ ⏸/▶) with tooltips instead of text, in both the slideshow and photo frame views.

### Bug Fixes

- **Template Rendering:** Fixed all web pages (dashboard, slideshow, tags, photo frame) failing to render with newer Starlette versions, which require the request-first `TemplateResponse(request, name, context)` call signature. This had broken the slideshow pages with the currently pinned dependencies.

### Testing

- Added `test_photoframe_page` verifying the photo frame page serves correctly, uses the tagged-shuffle sequence, and contains no editing controls.
- Restored the previously failing tag slideshow tests by fixing the `TemplateResponse` call signature.

## v0.4.0.2

### Features

- **Health Endpoint:** Added a `/health` endpoint that returns service status along with a `photos` breakdown (`total`, `tagged`, `untagged` counts). Suitable for liveness/readiness probes; no API key required.

### Testing

- Added `test_health_endpoint` covering status, count types, and that at least one photo is indexed.

### Other

- Added a release checklist (`docs/release/CHECKLIST.md`) tailored to this project.
- Brought `pyproject.toml` version back in sync with the release line (was stale at `0.1.0`).
- Added a `TODO.md` with future feature ideas.

## v0.4.0.1

### Bug Fixes

- **Tag Slideshow:** Fixed tag filtering in slideshows. When users click on a tag from the dashboard tag cloud or enter a tag in the search field, the slideshow now correctly filters photos to only show those with the specified tag. The issue was that custom tags (e.g., "vacation", "family", "dan") were being treated as random slideshows instead of filtered sequences.
- **Backend:** Modified `/photos/sequence/{sequence_name}` endpoint to implement a hybrid approach that distinguishes between special sequences (`new`, `tagged`, `untagged`, `shuffle`) and actual tag filters.
- **Frontend:** Updated slideshow page template to always use sequence mode for tag-filtered slideshows.

### Testing

- Added comprehensive test suite (`tests/test_tag_slideshow.py`) with 9 tests covering tag filtering, navigation, wraparound, and shuffle modes.

## v0.4.0

### Features

- **Slideshow:**
    - Implemented a wrap-around feature for slideshows.
    - Revised the tagged, untagged, and new slideshow sequences.
    - Fixed issues with the untagged slideshow.
- **Shuffle:**
    - Refactored and improved the shuffle feature.
- **Tagging:**
    - Improved tag entry feedback by incrementing the tag count.
- **`copytags` script:**
    - Bug fixes and improvements for the `copytags` script.

### Other

- Updated the database query for better performance.
- Added notes on the photo re-organization.

## v0.3.0

### Features

- **Image Rotation:** Added clockwise and counter-clockwise rotation buttons to the photo slideshow.
- **Photo Deletion:** New script to interactively review and delete photos marked for deletion.
- **Tag Copying:** Added a command-line utility to copy tags between photo databases.
- **Indexer Update:** The indexer now detects and updates the path for moved photos.

## v0.2.0

### Features

- **Photo Deletion:** Added a `datetime_deleted` field to the database to track deleted photos. Created a new `delete_photos.py` script to interactively review and delete photos marked for deletion.
- **Image Rotation:** Added clockwise and counter-clockwise rotation buttons to the photo slideshow. The image file is rotated, and its md5sum is updated in the database.
- **Indexer Update:** The indexer now detects if a photo has been moved. If a photo with a known md5sum is found at a new path, the database record is updated with the new location.
- **Dependencies:** Replaced `opencv-python-headless` with `opencv-python` to support image display in the new deletion script.

### Other

- Improved database schema management in `app/database.py`.

## v0.1.1

### Features

- Parallelized indexing for faster performance.
- Database schema migrations and back-fills for timestamps.
- New tags page to view all tags.
- Dashboard updated with more slideshow options.
- New CLI tool to import photos.
- Slideshow UI improvements (pauses during tagging).
- Added md5sum to photos for content verification.
- Added dotenv support for environment variables.
- Added geolocation and time taken to photos.
- Added tag count caching layer.

### Bug Fixes

- Fixed a faulty wraparound in the untagged photo sequence.
- Fixed an incorrect test setup for the new photo sequence.

### Other

- Improved robustness of the photo indexing process.
- Separated CSS into `style.css`.

## v0.1.0

- Initial release
- Implemented a slideshow feature that displays random photos from the database.
- Implemented a dashboard feature that displays a summary of the photos in the database.
- Implemented a tag cloud feature that displays a word cloud of the tags in the database.