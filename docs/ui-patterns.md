# UI Patterns

PhotoShare pages are server-rendered Jinja templates with vanilla JS. Slideshow and
photo frame pages are full-bleed viewers (`static/style.css`). Anything that is
about *configuring* or *launching* something uses the patterns below, built from
`static/manage.css`. The Photosets feature is the reference implementation.

## 1. Management page (list + editor)

Use for any user-defined object (photosets today; saved searches, albums, etc. later).

- **Route:** `GET /ui/<things>` serves `templates/<things>.html`. Pass the current items
  (`{{ items | tojson }}`) and any autocomplete data (e.g. known tags) into the page.
- **Layout:** `.page-bg` (blurred random photo) + `.page-content`, home icon top-left,
  then two `.panel`s: the list of existing items, and a single editor used for both
  *New* and *Edit* (title switches, a *Cancel edit* button appears).
- **Each list row:** name, a summary of its definition, and `.btn.small` actions:
  a primary "open/launch" link, *Edit*, and a `.danger` *Delete* guarded by `confirm()`.
- **Multi-value fields:** `.chip-input` (Enter or comma adds, Backspace removes the
  last, click a chip's × to remove). Use `.chip.exclude` for negative criteria.
- **Live preview:** when a definition selects data, show what it would match as the
  user edits (`GET /<things>/preview`), so they never have to save to find out.
- **Feedback:** one `.status` line (`.ok` / `.error`) under the buttons showing the
  server's validation message.

## 2. REST API for the object

| Method & path | Purpose |
|---|---|
| `GET /<things>` | list |
| `POST /<things>` | create (201) |
| `PUT /<things>/{id}` | update |
| `DELETE /<things>/{id}` | delete (204) |
| `GET /<things>/preview` | non-persisting "what would this match" |

All require `Authorization: Client-ID <PHOTOSHARE_API_KEY>` (pages embed the key, as the
slideshow does). Validation failures return 400 with a human-readable `detail`; unknown
ids return 404. Keep matching/validation logic in `app/<things>.py`, not in the routes,
so the CLI and the API share it.

## 3. Launcher (choose things, then start a mode)

Use on the dashboard when a mode can be configured by picking saved objects.

- A `<details class="multi-select">` dropdown of checkboxes, whose summary shows the
  current choice (or the default, e.g. "All tagged photos"), followed by the start button.
- The start button is a plain link; JS rewrites its `href` to carry the selection as
  repeated query params (`?photoset=a&photoset=b`) so the result is bookmarkable and
  works on TV browsers.
- The last selection is remembered in `localStorage` (always inside `try/catch`).
- The target page must work with **no** parameters (the unfiltered default) and return
  404 for unknown names.
- Pair it with a "Manage ..." link to the management page.

## 4. CLI companions

Where a decision benefits from quick feedback outside the browser, add a click tool at
the repo root (see `photoset.py`) that reuses the `app/<things>.py` logic: `list`, and a
`show NAME...` report with an optional `--missing` view of what is *not* covered.
