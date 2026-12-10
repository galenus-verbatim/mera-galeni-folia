"""Move page breaks that sit between textpart divs into the following div.

galenus_cts commonly encodes the page break that opens a chapter (or book)
just before that division's <div>, as a sibling:

    <div type="textpart" subtype="book" n="3">
      <pb n="6.660"/>
      <div type="textpart" subtype="chapter" n="1">

This is valid TEI, but kodon-py chunks the corpus by copying the children of
each citable <div>, so a break sitting between divs belongs to no chunk and
is silently dropped. The reader then loses the chapter's first page marker
(and, for chapters without an internal <pb>, its facsimile image), and the
quick-access index records the wrong first page.

This script rewrites such breaks to be the first child of the next textpart
div, which is equivalent: nothing but whitespace separates the break from the
start of that div. Breaks are only moved when they are followed by whitespace
and other breaks up to the next div; anything else (a <head>, a <p>, text)
resets the run and leaves them in place. Breaks after the last div of a
container are carried forward to the next textpart div in document order.

Files are rewritten in place, and only when something moved. Run before
`kodon ingest parse`:

    uv run galenus-normalize

With no argument, it processes $GALENUS_CTS_DIR/data (default:
./galenus_cts/data; see mera_galeni_folia.config).
"""

import argparse
import sys
from pathlib import Path

from lxml import etree

from mera_galeni_folia.config import TEI_DATA_DIR

TEI_NS = "http://www.tei-c.org/ns/1.0"
BREAK_TAGS = {f"{{{TEI_NS}}}pb", f"{{{TEI_NS}}}milestone", f"{{{TEI_NS}}}cb"}
DIV_TAG = f"{{{TEI_NS}}}div"
WORK_TYPES = {"edition", "translation"}


def _is_textpart(el) -> bool:
    return el.tag == DIV_TAG and el.get("type") == "textpart"


def _is_blank(s: str | None) -> bool:
    return s is None or not s.strip()


def _prepend(div, breaks: list) -> None:
    """Insert breaks, in order, as the first children of div."""
    for i, br in enumerate(breaks):
        br.getparent().remove(br)  # whitespace-only tail goes with it
        br.tail = div.text if i == len(breaks) - 1 else "\n"
        div.insert(i, br)
    if breaks:
        div.text = "\n"


def _normalize_container(container, carried: list) -> tuple[list, int]:
    """Normalize one container's children.

    `carried` holds breaks left over from the end of an earlier container;
    they go into the first textpart div found from here on. Returns the
    breaks still unplaced at the end of this container, and how many breaks
    were moved.
    """
    moved = 0
    pending = list(carried)

    if not _is_blank(container.text):
        pending = []

    for child in list(container):
        if not isinstance(child.tag, str):  # comment / processing instruction
            pass
        elif child.tag in BREAK_TAGS:
            pending.append(child)
        elif _is_textpart(child):
            if pending:
                _prepend(child, pending)
                moved += len(pending)
            # Leftovers from the end of child stay pending for the next div.
            pending, n = _normalize_container(child, [])
            moved += n
        else:
            pending = []

        if not _is_blank(child.tail):
            pending = []

    return pending, moved


def normalize_tree(tree) -> int:
    """Normalize a parsed TEI document in place. Returns breaks moved."""
    moved = 0
    body = tree.getroot().find(f".//{{{TEI_NS}}}body")
    if body is None:
        return 0
    for work_div in body.findall(DIV_TAG):
        if work_div.get("type") not in WORK_TYPES:
            continue
        _leftover, n = _normalize_container(work_div, [])
        moved += n
    return moved


def normalize_file(path: Path) -> int:
    tree = etree.parse(str(path))
    moved = normalize_tree(tree)
    if moved:
        tree.write(str(path), encoding="UTF-8", xml_declaration=True)
    return moved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "data_dir",
        type=Path,
        nargs="?",
        default=TEI_DATA_DIR,
        help=f"TEI data directory (default: $GALENUS_CTS_DIR/data, currently {TEI_DATA_DIR})",
    )
    args = parser.parse_args(argv)
    if not args.data_dir.is_dir():
        parser.error(f"TEI data directory not found: {args.data_dir}")

    files_changed = total_moved = failures = 0
    for path in sorted(args.data_dir.rglob("*.xml")):
        if path.name == "__cts__.xml":
            continue
        try:
            moved = normalize_file(path)
        except etree.XMLSyntaxError as e:
            print(f"skipping {path}: {e}", file=sys.stderr)
            failures += 1
            continue
        if moved:
            files_changed += 1
            total_moved += moved

    print(
        f"Moved {total_moved} page breaks into following divs in "
        f"{files_changed} files ({failures} unparseable files skipped)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
