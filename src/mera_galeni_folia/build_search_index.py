"""Build the token-level FTS4 search index (search-index.sqlite) from tei_chunks/.

Run with:
    uv run galenus-index

Steps:
1. Walk tei_chunks/ for every work's metadata.json, and for each leaf passage
   chunk listed in its table of contents, load the chunk's TEI XML
2. Download Stanza models if needed
3. Tokenize and lemmatize each passage's primary text with the
   appropriate Stanza pipeline (grc or la)
4. Write search-index.sqlite:
     passages(id, urn, title, language, first_token, forms)
     search_fts USING fts4(form, lemma)   -- contentless; docid == token id
     vocab(col, term)                     -- every term in search_fts, per column

Token ids are numbered consecutively through the corpus, passage by passage.
A passage's tokens are first_token, first_token + 1, ..., and their original
forms (as written in the text) are stored once per passage, joined with
FORM_SEP, in passages.forms.

The browser downloads the whole database (gzipped) and queries it with
sql.js, so it is kept small:

- There is no per-token table: one row per token costs more in SQLite page
  overhead than the token itself, and compresses badly. The search page finds
  a hit's passage from its id and first_token, and reads its form and its
  context (KWIC) from passages.forms.
- A token's URN is not stored. It is always
  "{passage urn}@{original_form}[{occurrence}]", where occurrence counts that
  exact form in the passage up to and including this token, so the search
  page rebuilds it from passages.urn and passages.forms.
- The work's title and language are stored once per passage, not per token.
- search_fts is contentless (content=""), so the form and lemma text is kept
  only in the full-text index itself, and matchinfo=fts3 drops the per-row
  statistics table used for ranking, which the page doesn't do. A contentless
  table can't be searched with LIKE, so vocab lists its terms for searches
  with a leading wildcard: the page finds the matching terms there, then
  MATCHes them.

sql.js ships with FTS4 (not FTS5), so we use FTS4 here.
Both columns store diacritic-stripped, lowercased text so the JS query
(which also strips diacritics) matches correctly.
"""

import gzip
import json
import shutil
import sqlite3
import unicodedata
from pathlib import Path
from typing import Iterable, NamedTuple

import stanza
from lxml import etree
from tqdm import tqdm

from kodon_py.tei_parser import TEIParser

APP_DIR = Path(__file__).resolve().parent
CHUNKS_DIR = APP_DIR.parent.parent / "tei_chunks"
DST_PATH = APP_DIR / "static" / "search-index.sqlite"

# Languages found in metadata.json's "document.language", which already use
# Stanza's own language codes ("grc", "la").
SUPPORTED_LANGS = ("grc", "la")

# SQLite batch size (rows per commit).
BATCH_SIZE = 5_000

# Separates the original forms in passages.forms. Never occurs in a token.
FORM_SEP = "\x1f"

# search_fts column numbers, as fts4aux and vocab.col report them.
FORM_COL = 0
LEMMA_COL = 1


class Token(NamedTuple):
    original_form: str
    occurrence: int
    form: str
    lemma: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def strip_diacritics(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    ).lower()


def is_word(text: str) -> bool:
    return any(c.isalpha() for c in text)


def token_urn(passage_urn: str, original_form: str, occurrence: int) -> str:
    """The token URN the search page rebuilds; see build_token_sidecars.py."""
    return f"{passage_urn}@{original_form}[{occurrence}]"


def _collect_leaf_entries(entries: list) -> list[dict]:
    """Flatten a (possibly nested) table of contents to its leaf chunks."""
    result = []
    for entry in entries:
        subpassages = entry.get("subpassages") or []
        if subpassages:
            result.extend(_collect_leaf_entries(subpassages))
        elif "path" in entry:
            result.append(entry)
    return result


# ---------------------------------------------------------------------------
# Tokenization
# ---------------------------------------------------------------------------


def _load_primary_text(chunk_path: Path) -> str | None:
    chunk_root = etree.parse(str(chunk_path)).getroot()
    elements_el = chunk_root.find("elements")
    if elements_el is None:
        return None

    parser = TEIParser(
        elements_el, chunk_root.get("base_urn", ""), chunk_root.get("unit", "")
    )
    return parser.primary_text


def process_chunk(
    chunk_dir: Path, entry: dict, document: dict, pipelines: dict[str, stanza.Pipeline]
) -> list[Token]:
    """Tokenize and lemmatize one leaf passage chunk.

    A token's occurrence counts how many times its exact text has appeared in
    the passage so far, so that token_urn() is unique within the passage.
    """
    language: str = document.get("language", "")
    if language not in pipelines:
        return []

    chunk_path = chunk_dir / entry["path"]
    if not chunk_path.exists():
        return []

    primary_text = _load_primary_text(chunk_path)
    if not primary_text:
        return []

    doc = pipelines[language](primary_text)

    occurrences: dict[str, int] = {}
    tokens: list[Token] = []
    for sentence in doc.sentences:
        for token in sentence.tokens:
            if not is_word(token.text):
                continue

            occurrences[token.text] = occurrences.get(token.text, 0) + 1
            lemma = " ".join(w.lemma or w.text for w in token.words)

            tokens.append(
                Token(
                    original_form=token.text,
                    occurrence=occurrences[token.text],
                    form=strip_diacritics(token.text),
                    lemma=strip_diacritics(lemma),
                )
            )
    return tokens


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------


class IndexWriter:
    """Writes passages and their tokens to a fresh search-index.sqlite."""

    def __init__(self, dst_path: Path):
        if dst_path.exists():
            dst_path.unlink()
        self.dst_path = dst_path
        self.db = sqlite3.connect(dst_path)
        self.db.execute("PRAGMA journal_mode=OFF")
        self.db.execute("PRAGMA synchronous=OFF")
        self.db.execute("PRAGMA cache_size=-64000")
        self.db.execute("""
            CREATE TABLE passages (
                id          INTEGER PRIMARY KEY,
                urn         TEXT NOT NULL,
                title       TEXT NOT NULL,
                language    TEXT NOT NULL,
                first_token INTEGER NOT NULL,
                forms       TEXT NOT NULL
            )
        """)
        # Two columns so the JS can MATCH against form or lemma.
        self.db.execute(
            'CREATE VIRTUAL TABLE search_fts USING fts4(form, lemma, content="", matchinfo=fts3)'
        )
        self.next_passage_id = 1
        self.next_token_id = 1
        self.batch_fts: list[tuple] = []

    def add_passage(
        self, urn: str, title: str, language: str, tokens: Iterable[Token]
    ) -> None:
        tokens = list(tokens)
        if not tokens:
            return
        forms = []
        seen: dict[str, int] = {}
        for token in tokens:
            if FORM_SEP in token.original_form:
                raise ValueError(
                    f"token contains FORM_SEP: {token.original_form!r} in {urn}"
                )
            # The page derives occurrences by counting forms; they must agree.
            seen[token.original_form] = seen.get(token.original_form, 0) + 1
            if seen[token.original_form] != token.occurrence:
                raise ValueError(
                    f"unexpected occurrence for {token.original_form!r} in {urn}"
                )
            forms.append(token.original_form)

        self.db.execute(
            "INSERT INTO passages VALUES (?,?,?,?,?,?)",
            (
                self.next_passage_id,
                urn,
                title,
                language,
                self.next_token_id,
                FORM_SEP.join(forms),
            ),
        )
        self.next_passage_id += 1
        for token in tokens:
            self.batch_fts.append((self.next_token_id, token.form, token.lemma))
            self.next_token_id += 1
        if len(self.batch_fts) >= BATCH_SIZE:
            self._flush()

    def _flush(self) -> None:
        self.db.executemany(
            "INSERT INTO search_fts(docid, form, lemma) VALUES (?,?,?)", self.batch_fts
        )
        self.db.commit()
        self.batch_fts.clear()

    def finish(self) -> None:
        """Write what's left, build vocab, and compact the file."""
        if self.batch_fts:
            self._flush()
        self.db.execute(
            "CREATE UNIQUE INDEX passages_first_token ON passages(first_token)"
        )

        print("Optimizing FTS index…")
        self.db.execute("INSERT INTO search_fts(search_fts) VALUES('optimize')")

        print("Building vocabulary…")
        self.db.execute("""
            CREATE TABLE vocab (
                col  INTEGER NOT NULL,
                term TEXT NOT NULL,
                PRIMARY KEY (col, term)
            ) WITHOUT ROWID
        """)
        self.db.execute(
            "CREATE VIRTUAL TABLE temp.search_terms USING fts4aux(main, search_fts)"
        )
        self.db.execute(
            "INSERT INTO vocab SELECT col, term FROM temp.search_terms WHERE col IN (?, ?)",
            (FORM_COL, LEMMA_COL),
        )
        self.db.commit()

        print("Compacting…")
        self.db.execute("VACUUM")
        self.db.close()


def compress(dst_path: Path) -> Path:
    gz_path = dst_path.with_suffix(".sqlite.gz")
    with (
        open(dst_path, "rb") as f_in,
        gzip.open(gz_path, "wb", compresslevel=9) as f_out,
    ):
        shutil.copyfileobj(f_in, f_out)
    return gz_path


# ---------------------------------------------------------------------------
# Main build
# ---------------------------------------------------------------------------


def build(chunks_dir: Path = CHUNKS_DIR, dst_path: Path = DST_PATH) -> None:
    print(f"Downloading Stanza models: {list(SUPPORTED_LANGS)}…")
    for lang in SUPPORTED_LANGS:
        stanza.download(lang, processors="tokenize,pos,lemma", verbose=False)

    print("Loading Stanza pipelines…")
    pipelines: dict[str, stanza.Pipeline] = {
        lang: stanza.Pipeline(lang=lang, processors="tokenize,pos,lemma", verbose=False)
        for lang in SUPPORTED_LANGS
    }

    writer = IndexWriter(dst_path)

    metadata_paths = sorted(chunks_dir.rglob("metadata.json"))
    print(f"Processing {len(metadata_paths)} works…")

    for metadata_path in tqdm(metadata_paths):
        chunk_dir = metadata_path.parent
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        document = metadata.get("document", {})
        leaf_entries = _collect_leaf_entries(metadata.get("table_of_contents", []))

        # Some tables of contents list a passage twice; index it once.
        seen_urns: set[str] = set()
        for entry in leaf_entries:
            if entry["urn"] in seen_urns:
                continue
            seen_urns.add(entry["urn"])
            tokens = process_chunk(chunk_dir, entry, document, pipelines)
            if tokens:
                writer.add_passage(
                    entry["urn"],
                    document.get("title") or "",
                    document.get("language", ""),
                    tokens,
                )

    writer.finish()

    size = dst_path.stat().st_size
    print(f"Built {dst_path.name} ({size / 1024 / 1024:.1f} MB), compressing…")

    gz_path = compress(dst_path)

    gz_size = gz_path.stat().st_size
    print(f"Done. {gz_path.name} ({gz_size / 1024 / 1024:.1f} MB)")


def main() -> None:
    import time

    t = time.time()
    build()
    print(f"Total: {time.time() - t:.1f}s")


if __name__ == "__main__":
    main()
