# PhotoShare

A simple photo sharing web service which aims to be compatible with unsplash JS clients.

This project was/is a collaboration between gemini-cli and myself. Gemini-cli and I have spent approximately 4 man-hours (my time) on the project so far. This has been a project I have wanted to implement for some time. I have a magic-mirror on my desk with plugins to pull images from unsplash. My goal is to alter that plugin to pull images from my photo collection instead of unsplash using this application.


## Running the application

    - `PHOTOSHARE_PHOTO_DIRS`: A comma-separated list of directories to scan for photos.
    - `PHOTOSHARE_PHOTO_IGNORE_PATS`: (Optional) The absolute path to a file containing newline-separated glob patterns of photos to ignore during indexing.

### With Docker

1.  **Build the Docker image:**

    ```bash
    docker build -t photoshare .
    ```

2.  **Run the Docker container with sample photos:**

    ```bash
    docker run -p 8000:8000 -e PHOTOSHARE_API_KEY="your_api_key" photoshare
    ```

    Replace `"your_api_key"` with your desired API key. The sample photos are included in the container.

3.  **Run the Docker container with your own photos:**

    ```bash
    docker run -p 8000:8000 \
        -e PHOTOSHARE_API_KEY="your_api_key" \
        -e PHOTOSHARE_PHOTO_DIRS="/path/to/your/photos" \
        -v /path/to/your/photos:/path/to/your/photos \
        photoshare
    ```

    Replace `"your_api_key"` with your desired API key and `"/path/to/your/photos"` with the actual path to your photo directory on the host machine.

### Locally

1.  **Install dependencies:**

    ```bash
    uv pip install -r requirements.txt
    ```

2.  **Set environment variables:**

    ```bash
    export PHOTOSHARE_API_KEY="your_api_key"
    export PHOTOSHARE_PHOTO_DIRS="./sample_photos"
    ```

3.  **Run the application:**

    ```bash
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
    ```

## Standalone Indexer

For large photo collections, it is recommended to run the indexing process separately from the web service. This can be done using the `indexer.py` script.

1.  **Set the environment variables** as you would for the web service.
2.  **Run the indexer:**

    ```bash
    python indexer.py index
    ```

This will scan the directories and populate the database. It creates an `index.lock` file in the same directory as the database, which prevents the web service from starting its own indexing thread. The lock file is removed automatically when indexing is complete.

### Incremental vs. full indexing

Each photo folder gets a metadata directory, `.photoshare/`, containing a `last_index` file with the start time (epoch seconds) of the last indexing run for that folder.

- **Normal runs** (the default, including the web service's startup scan) skip any file that is already in the database *by path* and whose modification time is earlier than the folder's `last_index`. Skipped files are not hashed or read; they are assumed unchanged. New files and files modified since the last index are processed as usual. If `last_index` is missing or unreadable, everything is processed.
- **Full runs** retain the original behavior: every photo is md5summed and the timestamp skip logic is not used.

    ```bash
    python indexer.py index --full
    ```

  Use this after restoring or copying files with old modification times into an already-indexed folder.

After every run (normal or full) the run's start time is written to `.photoshare/last_index`. If a folder is not writable (e.g. a read-only mount), a warning is logged and that folder will be fully scanned each time. The `--folder` option records the metadata in that folder's own `.photoshare/`.

## Testing

To run the unit tests, simply run `pytest`:

```bash
pytest
```

The tests will automatically use the `sample_photos` directory.

## Usage

1.  Open your web browser and navigate to `http://localhost:8000`.
2.  Enter your API key in the input field.
3.  Click the "Get Random Photo" button to view a random photo.


## Photo Frame Mode

Open `/ui/photoframe/` (or use the **Photo Frame Mode** button on the dashboard) for an unobstructed display suited to a wall-mounted screen or TV. It shuffles through tagged photos and has no editing controls (no tagging, deletion or rotation).

- **Navigation:** only a hamburger button is visible. Tap it to show home, previous, pause and next controls; they hide again on a second tap or after 15 seconds.
- **Clock:** a transparent digital clock (about 25% of the window height) is shown along the bottom, using the browser's local time.
- **Fullscreen:** a button in the top-left corner toggles fullscreen using the standard Fullscreen API. Some TV browsers may silently ignore it.
- **Cache busting:** static assets are loaded with a `?v=` version that changes each time the app starts, so browsers and TVs pick up CSS updates after a restart.

### Photosets

A **photoset** is a named group of photos defined by tags, e.g. `family`. It has **include tags** and **exclude tags**: a photo is a member if it has *any* include tag and *none* of the exclude tags. A photoset with no include tags matches every tagged photo (minus the excludes). Tags are matched as whole tags, ignoring case (`dan` does not match `dana`).

- **Define photosets** at `/ui/photosets` (the **Manage Photosets** button on the dashboard). The editor previews how many photos match and which tags they carry.
- **Start the photo frame with photosets** from the dashboard: pick one or more in the drop-down next to **Photo Frame Mode**. With several selected, a photo in any of them is shown. With none selected the frame shows all tagged photos, as before.
- **Direct URL:** `/ui/photoframe?photoset=family&photoset=vacation`. Unknown photoset names return 404.
- **API:** `GET/POST /photosets`, `PUT/DELETE /photosets/{id}`, `GET /photosets/preview?include=a,b&exclude=c`, and a repeatable `photoset` parameter on `/photos/sequence/{name}`. All require the API key.

To judge whether a photoset is comprehensive enough, use the CLI:

```bash
python photoset.py list
python photoset.py show family            # tags (with counts) on the photos it would show
python photoset.py show family vacation   # combined, as the photo frame treats a multi-selection
python photoset.py show family --missing  # also list library tags the photoset does NOT cover
```

UI conventions for features like this are described in [`docs/ui-patterns.md`](docs/ui-patterns.md).

Detailed indexing documentation is in [`docs/indexing/logic.html`](docs/indexing/logic.html).
