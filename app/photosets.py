"""
Photosets: named groups of photos whose membership is driven by tags.

A photoset has a list of tags to include and a list of tags to exclude:

  * a photo is a member if it carries ANY include tag and NONE of the exclude tags;
  * a photoset with no include tags matches every tagged photo (minus the excludes);
  * when several photosets are selected together, a photo that is in ANY of them is shown.

Tags are matched as whole tags, case-insensitively. Photo tags are stored as a
comma-separated string ("Dan, family, new york"); each piece is trimmed before comparing.
"""
import sqlite3
from datetime import datetime, timezone

from . import database

MAX_NAME_LENGTH = 64

# A photo's tags normalised to ",a,b,c," so a whole tag can be matched with LIKE '%,tag,%'.
_TAGS_NORMALISED_SQL = "(',' || lower(replace(replace(tags, ', ', ','), ' ,', ',')) || ',')"
_NOT_DELETED_SQL = "(datetime_deleted IS NULL OR datetime_deleted = '')"
_TAGGED_SQL = "(tags IS NOT NULL AND tags != '')"


class PhotosetError(ValueError):
    """Raised for invalid photoset input (bad name, duplicate, unknown photoset)."""


def normalize_tags(tags) -> list[str]:
    """Accepts a comma-separated string or an iterable; returns lowercase, trimmed, de-duplicated tags."""
    if tags is None:
        return []
    pieces = tags.split(',') if isinstance(tags, str) else list(tags)
    seen, result = set(), []
    for piece in pieces:
        tag = str(piece).strip().lower()
        if tag and tag not in seen:
            seen.add(tag)
            result.append(tag)
    return result


def _escape_like(tag: str) -> str:
    return tag.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')


def _any_tag_sql(tags: list[str]) -> tuple[str, list]:
    clause = " OR ".join(f"{_TAGS_NORMALISED_SQL} LIKE ? ESCAPE '\\'" for _ in tags)
    return f"({clause})", [f"%,{_escape_like(t)},%" for t in tags]


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "include_tags": normalize_tags(row["include_tags"]),
        "exclude_tags": normalize_tags(row["exclude_tags"]),
        "datetime_created": row["datetime_created"],
    }


def membership_sql(photosets: list[dict]) -> tuple[str, list]:
    """
    Builds a SQL condition (over the photos table) matching photos that belong to ANY of
    the given photosets. Does not include the deleted-photo filter.
    """
    parts, params = [], []
    for ps in photosets:
        conditions = []
        if ps["include_tags"]:
            sql, p = _any_tag_sql(ps["include_tags"])
            conditions.append(sql)
            params.extend(p)
        else:
            conditions.append(_TAGGED_SQL)
        if ps["exclude_tags"]:
            sql, p = _any_tag_sql(ps["exclude_tags"])
            conditions.append(f"NOT {sql}")
            params.extend(p)
        parts.append("(" + " AND ".join(conditions) + ")")
    return "(" + " OR ".join(parts) + ")", params


def photoset_filter(photosets: list[dict]) -> tuple[str, list]:
    """Membership condition plus the not-deleted filter, ready to AND into a WHERE clause."""
    sql, params = membership_sql(photosets)
    return f"({sql} AND {_NOT_DELETED_SQL})", params


# --- CRUD -------------------------------------------------------------------

def _validate(name: str, include_tags: list[str], exclude_tags: list[str]) -> str:
    name = (name or "").strip()
    if not name:
        raise PhotosetError("A photoset needs a name.")
    if len(name) > MAX_NAME_LENGTH:
        raise PhotosetError(f"Photoset names are limited to {MAX_NAME_LENGTH} characters.")
    overlap = set(include_tags) & set(exclude_tags)
    if overlap:
        raise PhotosetError(f"Tags cannot be both included and excluded: {', '.join(sorted(overlap))}")
    return name


def list_photosets(conn=None) -> list[dict]:
    own = conn is None
    conn = conn or database.get_db_connection()
    try:
        rows = conn.execute("SELECT * FROM photosets ORDER BY name COLLATE NOCASE").fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        if own:
            conn.close()


def get_photoset(name: str, conn=None) -> dict | None:
    own = conn is None
    conn = conn or database.get_db_connection()
    try:
        row = conn.execute("SELECT * FROM photosets WHERE name = ?", ((name or "").strip(),)).fetchone()
        return _row_to_dict(row) if row else None
    finally:
        if own:
            conn.close()


def get_photosets(names: list[str]) -> list[dict]:
    """Looks up photosets by name; raises PhotosetError naming any that do not exist."""
    conn = database.get_db_connection()
    try:
        found, missing = [], []
        for name in names:
            ps = get_photoset(name, conn)
            (found if ps else missing).append(ps or name)
        if missing:
            raise PhotosetError(f"Unknown photoset(s): {', '.join(missing)}")
        return found
    finally:
        conn.close()


def save_photoset(name: str, include_tags, exclude_tags, photoset_id: int | None = None) -> dict:
    """Creates a photoset, or updates the one with `photoset_id`."""
    include, exclude = normalize_tags(include_tags), normalize_tags(exclude_tags)
    name = _validate(name, include, exclude)
    conn = database.get_db_connection()
    try:
        if photoset_id is None:
            conn.execute(
                "INSERT INTO photosets (name, include_tags, exclude_tags, datetime_created) VALUES (?, ?, ?, ?)",
                (name, ", ".join(include), ", ".join(exclude), datetime.now(timezone.utc).isoformat()),
            )
        else:
            cursor = conn.execute(
                "UPDATE photosets SET name = ?, include_tags = ?, exclude_tags = ? WHERE id = ?",
                (name, ", ".join(include), ", ".join(exclude), photoset_id),
            )
            if cursor.rowcount == 0:
                raise PhotosetError("Photoset not found.")
        conn.commit()
        return get_photoset(name, conn)
    except sqlite3.IntegrityError:
        raise PhotosetError(f"A photoset named '{name}' already exists.")
    finally:
        conn.close()


def delete_photoset(photoset_id: int) -> bool:
    conn = database.get_db_connection()
    try:
        cursor = conn.execute("DELETE FROM photosets WHERE id = ?", (photoset_id,))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


# --- Reporting --------------------------------------------------------------

def tag_report(photosets: list[dict]) -> dict:
    """
    Summarises what the given photosets would show: matching photo count, and every tag
    found on those photos with its count. Also returns library-wide tags that no matching
    photo carries ("uncovered"), to help judge whether the set is comprehensive.
    """
    where, params = photoset_filter(photosets)
    conn = database.get_db_connection()
    try:
        member_rows = conn.execute(f"SELECT tags FROM photos WHERE {where}", params).fetchall()
        library_rows = conn.execute(
            f"SELECT tags FROM photos WHERE {_TAGGED_SQL} AND {_NOT_DELETED_SQL}"
        ).fetchall()
    finally:
        conn.close()

    def count(rows):
        counts = {}
        for row in rows:
            for tag in normalize_tags(row["tags"]):
                counts[tag] = counts.get(tag, 0) + 1
        return counts

    member_tags, library_tags = count(member_rows), count(library_rows)
    return {
        "photo_count": len(member_rows),
        "library_tagged_count": len(library_rows),
        "tags": member_tags,
        "uncovered": {t: c for t, c in library_tags.items() if t not in member_tags},
    }
