#!/usr/bin/env python

import click
from dotenv import load_dotenv

load_dotenv()

from app import database, photosets  # noqa: E402


@click.group()
def cli():
    """Inspect PhotoShare photosets (named, tag-driven groups of photos)."""
    database.init_db()


@cli.command("list")
def list_command():
    """List all defined photosets and their include/exclude tags."""
    found = photosets.list_photosets()
    if not found:
        click.echo("No photosets defined. Create one at /ui/photosets.")
        return
    for ps in found:
        include = ", ".join(ps["include_tags"]) or "(all tagged photos)"
        exclude = ", ".join(ps["exclude_tags"]) or "-"
        click.echo(f"{ps['name']}\n    include: {include}\n    exclude: {exclude}")


@cli.command()
@click.argument("names", nargs=-1, required=True)
@click.option("--sort", "sort_by", type=click.Choice(["count", "name"]), default="count", show_default=True,
              help="Order of the tag listing.")
@click.option("--missing", is_flag=True,
              help="Also list tags in the library that no photo in the photoset carries.")
def show(names, sort_by, missing):
    """
    List the photo tags that would be included by the photoset(s) NAMES.

    With several names the photosets are combined (a photo in any of them counts),
    which is how the photo frame treats a multi-photoset selection. Use this to judge
    whether a photoset is comprehensive enough for the viewing experience.
    """
    try:
        selected = photosets.get_photosets(list(names))
    except photosets.PhotosetError as e:
        raise click.ClickException(str(e))

    report = photosets.tag_report(selected)

    for ps in selected:
        click.echo(f"Photoset: {ps['name']}")
        click.echo(f"  include: {', '.join(ps['include_tags']) or '(all tagged photos)'}")
        click.echo(f"  exclude: {', '.join(ps['exclude_tags']) or '-'}")
    total = report["library_tagged_count"]
    share = f" ({report['photo_count'] / total:.0%} of {total} tagged photos)" if total else ""
    click.echo(f"\nMatching photos: {report['photo_count']}{share}")

    def listing(tags: dict):
        key = (lambda i: (-i[1], i[0])) if sort_by == "count" else (lambda i: i[0])
        return sorted(tags.items(), key=key)

    click.echo(f"\nTags in this photoset ({len(report['tags'])}):")
    for tag, count in listing(report["tags"]):
        click.echo(f"  {count:6d}  {tag}")

    if missing:
        click.echo(f"\nTags NOT covered by this photoset ({len(report['uncovered'])}):")
        for tag, count in listing(report["uncovered"]):
            click.echo(f"  {count:6d}  {tag}")


if __name__ == "__main__":
    cli()
