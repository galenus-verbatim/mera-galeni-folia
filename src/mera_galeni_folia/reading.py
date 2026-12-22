from __future__ import annotations

from typing import Any

import json
import re

from pathlib import Path

JSON_DIR = Path(__file__).resolve().parent / "static" / "json"


# Sample URL: https://numerabilis.u-paris.fr/iiif/2/bibnum:00013x02:0201/full/800,/0/default.jpg


def make_image_urls(bibnum: str, vol_pg: str):
    return f"https://numerabilis.u-paris.fr/iiif/2/bibnum:{bibnum}:{vol_pg}/full/800,/0/default.jpg"


def load_images_config(images_path: str | Path | None = None) -> dict:
    """Load galenus_images.json with IIIF volume configs.

    The JSON is keyed by edition name ("kuhn", "bale", "chartier", …), then by
    volume number string.  See static/json/README.md for the full schema.
    """
    if images_path is None:
        images_path = JSON_DIR / "galenus_images.json"
    return json.loads(Path(images_path).read_text(encoding="utf-8"))


def get_iiif_config(
    images_data: dict,
    cts_urn: str,
    volume: str | None,
    edition: str = "kuhn",
    abbr: str = "K",
) -> dict[str, Any] | None:
    """Build a JS image-config dict for a given edition and volume.

    Looks up ``volume`` in ``images_data[edition]`` and returns a dict that
    get_image_configs gathers into ``var imageConfigs = {...};`` for the
    reading template.  IIIFViewer.html.jinja uses it to turn the facsimile to
    an edition page when its page-break or milestone is clicked, computing the physical IIIF image index as
    ``pad(edition_page + pdiff, 4)`` and substituting it for ``%%`` in the URL
    template.

    Parameters
    ----------
    images_data:
        The full dict loaded from galenus_images.json.
    cts_urn:
        The CTS URN of the passage being displayed (currently unused; reserved
        for future per-work overrides).
    volume:
        The edition volume number string from Zotero (e.g. ``"2"`` or
        ``"1-2"``).  When a range like ``"1-2"`` is given, the first volume is
        used.
    edition:
        Top-level key in galenus_images.json identifying the edition
        (``"kuhn"``, ``"bale"``, ``"chartier"``).  Defaults to ``"kuhn"``.
    abbr:
        Short citation abbreviation shown in the UI (e.g. ``"K"`` for Kühn,
        ``"B"`` for Bâle, ``"Ch"`` for Chartier).  Defaults to ``"K"``.

    Returns
    -------
    dict | None
        A JS-ready config dict with the keys below, or ``None`` if no matching
        volume config exists.

        ``pdiff``
            Integer offset added to the printed edition page number to obtain
            the physical image index in the IIIF sequence.
        ``vol``
            The resolved volume number string (first element when a range was
            given).
        ``abbr``
            Short citation abbreviation shown in the UI.
        ``url``
            IIIF image URL template.  ``%%`` is replaced at runtime with the
            zero-padded 4-digit physical page index.
        ``title``
            HTML anchor string used as the image caption / source link.  ``%%``
            is likewise replaced at runtime.
    """
    if not volume:
        return None

    # Volume may be "1-2" — use the first volume
    vol = volume.split("-")[0].strip()

    vol_config = images_data.get(edition, {}).get(vol)
    if not vol_config:
        return None

    url_template = vol_config.get("url", "")
    bibnum_match = re.search(r"bibnum:([^:]+):", url_template)
    record = None
    if bibnum_match:
        bibnum = bibnum_match.group(1)
        record = (
            f"https://numerabilis.u-pariscite.fr/s/numerabilis/ark:/13685/{bibnum}/%%"
        )

    return {
        "pdiff": vol_config.get("pdiff", 0),
        "pholes": vol_config.get("pholes", {}),
        "count": vol_config.get("count", 0),
        "vol": vol,
        "abbr": abbr,
        "url": url_template,
        "title": vol_config.get("title", ""),
        "record": record,
    }


def get_editions(images_data: dict) -> dict[str, dict[str, Any]]:
    """Return the ``editions`` block of galenus_images.json.

    Each key is an edition key (``"kuhn"``, ``"bale"``, …) whose volumes are
    listed under the same top-level key.  Each value gives the edition's
    ``name`` (hover text), ``label`` (shown in the right gutter) and
    ``milestone_units`` (the ``@unit`` values of ``<milestone>`` elements that
    mark its pages).  The order of the keys is the order in which the
    facsimile viewer prefers editions.
    """
    return images_data.get("editions", {})


def get_milestone_editions(images_data: dict) -> dict[str, dict[str, str]]:
    """Map each milestone ``@unit`` to its edition key, name and gutter label."""
    units: dict[str, dict[str, str]] = {}
    for key, edition in get_editions(images_data).items():
        for unit in edition.get("milestone_units", []):
            units[unit] = {
                "edition": key,
                "name": edition.get("name", key),
                "label": edition.get("label", key),
            }
    return units


def get_image_configs(
    images_data: dict, cts_urn: str, kuehn_volume: str | None = None
) -> dict[str, dict[str, Any]]:
    """Build the facsimile config of every edition that has images for a work.

    The volume of each edition comes from the work's entry in
    galenus_images.json (``"urn:cts:…": {"bale": "1", …}``).  Kühn falls back
    to ``kuehn_volume``, the volume Zotero gives, when the work's entry does
    not name one.
    """
    work_urn = str(cts_urn).rsplit(":", 1)[0]
    work_volumes = images_data.get(work_urn, {})

    configs: dict[str, dict[str, Any]] = {}
    for key, edition in get_editions(images_data).items():
        volume = work_volumes.get(key)
        if volume is None and key == "kuhn":
            volume = kuehn_volume
        if volume is None:
            continue
        config = get_iiif_config(
            images_data,
            str(cts_urn),
            str(volume),
            edition=key,
            abbr=edition.get("label", key),
        )
        if config is not None:
            config["name"] = edition.get("name", key)
            configs[key] = config
    return configs
