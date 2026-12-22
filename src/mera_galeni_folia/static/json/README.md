# Editions and facsimiles (`galenus_images.json`)

`galenus_images.json` lists the printed editions whose page numbers appear in
the texts (Kühn, Bâle, Chartier, …) and tells the site where their
facsimiles are on Medica (Université Paris Cité).

For each edition it controls:

- the page markers in the text: a yellow bar, plus a label such as
  `Chart. 5.371` in the right margin;
- which facsimile opens when a reader clicks a marker.

Adding an edition only means editing this file and, if needed, the XML. No
Python or JavaScript is involved.

- [Adding a new edition](#adding-a-new-edition): step by step
- [Checking your changes](#checking-your-changes)
- [Reference](#reference): every field in the file

---

## Adding a new edition

The example below adds an imaginary Aldine edition. Its pages are marked
`ed3page` in the XML, and its volume 2 is on Medica as `00040x02`.

### Step 1: mark the pages in the XML

Each page of the edition is marked with a milestone where the page begins:

```xml
<milestone unit="ed3page" n="2.145"/>
```

- `unit` names the edition. It must be the same in every text. Existing
  units are `kuhn.pb` (Kühn), `ed1page` (Bâle) and `ed2page` (Chartier).
  Use one of these if the edition is already marked, or choose a new one.
- `n` is the volume, a full stop, and the page: `2.145` is volume 2,
  page 145. The site uses the number after the last full stop to find the
  facsimile, so the page must be a plain number. Folio numbering such as
  `1r` or `1v` shows in the margin, but it can't open the right image.

### Step 2: list the edition under `editions`

Near the top of `galenus_images.json`, add an entry to the `editions` block:

```json
"editions": {
    "kuhn": { … },
    "bale": { … },
    "chartier": { … },
    "aldine": {
        "name": "Aldine",
        "label": "Ald.",
        "milestone_units": ["ed3page"]
    }
},
```

- `"aldine"` is the edition's **key**, its short name everywhere else in
  this file. Use plain lower-case letters, no spaces or accents.
- `name` is shown when the mouse is over a marker.
- `label` is shown in the margin before the page number (`Ald. 2.145`).
- `milestone_units` is the `unit` from step 1, in quotation marks and square
  brackets. If the edition's pages are marked with more than one unit, list
  them all: `["ed3page", "ed3pageB"]`.

The order of the editions matters: when a page opens, the facsimile shown is
the first edition in this list that has images for that text.

**After this step, the markers already appear in the texts.** Clicking them
does nothing until the facsimiles are added in steps 3 and 4.

### Step 3: add the facsimile volumes

Add a top-level entry with the **same key**, with one block per volume that
is on Medica. The easiest way is to copy a Bâle or Chartier volume and
change it:

```json
"aldine": {
    "2": {
        "pdiff": 12,
        "url": "https://numerabilis.u-paris.fr/iiif/2/bibnum:00040x02:%%/full/full/0/default.jpg",
        "title": "<a target=\"_blank\" class=\"external\" href=\"https://numerabilis.u-pariscite.fr/s/numerabilis/ark:/13685/00040x02/%%\">Université Paris Cité, Bibliothèque numérique Medica</a>"
    }
},
```

- `"2"` is the volume number, in quotation marks (`"17a"` is fine).
- In `url` and `title`, change only the Medica number (`00040x02` here),
  which appears once in each. Leave `%%` alone: the site replaces it with the
  image number.
- `pdiff` is the difference between a page's **image number** on Medica and
  its **printed page number**:
  1. On Medica, open the image of a page whose printed number you can read.
  2. The image number is the four digits at the end of its address, e.g.
     `…/ark:/13685/00040x02/0157`.
  3. Subtract the printed page number from the image number: an image `0157`
     showing printed page 145 gives `"pdiff": 12`.
  4. Check two or three pages further on. If the difference changes partway
     through the volume (a plate, a missing page), add `pholes` (see
     [`pholes`](#pholes-optional)).

### Step 4: link each text to its volume

Each text has an entry, near the end of the file, named after its URN. Add
the new key with the volume that text is in:

```json
"urn:cts:greekLit:tlg0057.tlg018.1st1K-grc1": {
    "bale": "1",
    "chartier": "5",
    "aldine": "2"
},
```

If a text has no entry yet, add one with its URN (without the passage
number). A Greek text and its translation, or two editions of the same text
(`…-grc1`, `…-grc2`), each need their own entry. Give one volume per edition
and text.

---

## Checking your changes

**Commas and quotation marks.** A single missing or extra comma stops the
whole site from building. Entries in a block are separated by commas, and
the last entry in a block has no comma after it. Before saving, paste the
whole file into a JSON checker such as <https://jsonlint.com>. It points to
the line with the problem.

**Seeing the result.** Once the change is on `main` on GitHub, the site
rebuilds by itself (see the *Actions* tab: a red cross means the build
failed). On a page of a text in the new edition:

- the margin shows labels such as `Ald. 2.145`;
- clicking one opens the right page of the facsimile, and the *Numerabilis*
  link above the image goes to the same page on Medica.

If the facsimile is off by a few pages, correct `pdiff` (or `pholes`).

---

## Reference

### Top-level structure

```json
{
    "editions": { … one entry per edition … },
    "<edition key>": {
        "<volume>": { … one block per volume … },
        …
    },
    "urn:cts:greekLit:<text>": { "<edition key>": "<volume>", … },
    …
}
```

### `editions`

```json
"editions": {
    "kuhn":     { "name": "Kühn",     "label": "K.",     "milestone_units": ["kuhn.pb"] },
    "bale":     { "name": "Bâle",     "label": "Bâle",   "milestone_units": ["ed1page"] },
    "chartier": { "name": "Chartier", "label": "Chart.", "milestone_units": ["ed2page"] }
}
```

| Field | Meaning |
|---|---|
| key | The edition's short name in this file. Don't rename `kuhn`: Kühn's own `<pb>` page breaks are always sent to it. |
| `name` | Full name, shown on hover. |
| `label` | Abbreviation shown in the margin before the page number. |
| `milestone_units` | The `unit` values of the `<milestone>` elements that mark the edition's pages. |

Milestones whose unit isn't listed here (`section`, `sentence`,
`subchapter`, …) aren't shown.

### Per-volume block

```json
"<volume>": {
    "pdiff":  <number>,                   // required
    "url":    "<image address>",          // required
    "title":  "<caption>",                // required
    "pholes": { "<page>": <number>, … },  // optional
    "count":  <number>                    // optional
}
```

Volume numbers are text (`"1"`, `"17a"`) and match the volume in Zotero.
Leave out volumes that aren't digitised.

#### `pdiff` (required)

Added to a printed page number to get its image number on Medica. It
accounts for title pages, prefaces and tables that are photographed but not
numbered. The image shown is `page + pdiff`, written with four digits in
place of `%%`.

Example: Kühn vol. 1 has 265 images before printed page 1, so
`"pdiff": 265`.

#### `url` (required)

The address of an image on Medica's IIIF server, with `%%` where the
four-digit image number goes:

```
"url": "https://numerabilis.u-paris.fr/iiif/2/bibnum:45674x01:%%/full/full/0/default.jpg"
```

#### `title` (required)

The caption above the facsimile, with a link to the page on Medica. `%%` is
replaced in the same way:

```
"title": "<a target=\"_blank\" class=\"external\" href=\"https://numerabilis.u-pariscite.fr/s/numerabilis/ark:/13685/45674x01/%%\">Université Paris Cité, Bibliothèque numérique Medica</a>"
```

The *Numerabilis* link next to the caption is made from the Medica number in
`url` and needs no setting.

#### `pholes` (optional)

For volumes where the difference between image and page numbers changes
partway through. Each entry reads "from this printed page on, use this
`pdiff`":

```json
"pholes": { "149": 21 }
```

Pages before 149 use the volume's `pdiff`; page 149 onward uses 21. List the
entries in page order.

#### `count` (optional)

The number of images in the volume. With it, the arrows above the facsimile
stop at the last image and moving between pages is faster. Kühn's counts are
kept up to date by `scripts/update_image_counts.py`.

### Text entries

```json
"urn:cts:greekLit:tlg0057.tlg018.1st1K-grc1": {
    "bale": "1",
    "chartier": "5"
}
```

The URN of a text, without the passage, and the volume of each edition it is
in. A text's Kühn volume comes from Zotero unless it is given here. An empty
entry (`{}`) means no facsimiles besides Kühn's.
