# galenus_images.json — schema reference

This file describes the printed editions whose page numbers appear in the
texts, and where to find their facsimiles on Medica (Université Paris Cité).
It is loaded by `reading.load_images_config`.  Adding an edition needs only
this file: no Python or JavaScript (see [Adding a new edition](#adding-a-new-edition)).

---

## Top-level structure

```json
{
  "editions": { … one entry per edition … },
  "<edition_key>": {
    "<volume>": { … per-volume config … },
    …
  },
  "urn:cts:greekLit:<work>": { "<edition_key>": "<volume>", … },
  …
}
```

### `editions`

Lists every edition, in the order the facsimile viewer prefers them (the
first one a work has images for is shown when the page opens).

```json
"editions": {
  "kuhn":     { "name": "Kühn",     "label": "K.",     "milestone_units": ["kuhn.pb"] },
  "bale":     { "name": "Bâle",     "label": "Bâle",   "milestone_units": ["ed1page"] },
  "chartier": { "name": "Chartier", "label": "Chart.", "milestone_units": ["ed2page"] }
}
```

- The key (`"kuhn"`, `"bale"`, …) names the edition everywhere else in this
  file.  Use lower case letters only.
- `name`: the full name, shown when the mouse is over a page marker.
- `label`: the abbreviation shown in the right margin before the page
  number, e.g. `Chart. 5.371`.
- `milestone_units`: the `unit` values of the XML milestones that mark this
  edition's pages.  For `<milestone unit="ed2page" n="5.371"/>`, the unit is
  `ed2page`.

In the text, each such milestone is drawn as a bar, with the label and page
number in the right margin.  Clicking either one turns the facsimile to that
page.  Milestones whose unit is not listed here (`section`, `sentence`, …)
are not shown.

Kühn's own `<pb>` page breaks are always treated as Kühn pages.

### Edition volumes

Under each edition key, one entry per digitised volume (see
[Per-volume config object](#per-volume-config-object)).

### Works

Each work's URN (without the passage) names the volume of each edition it
appears in:

```json
"urn:cts:greekLit:tlg0057.tlg018.1st1K-grc1": {
  "bale": "1",
  "chartier": "5"
}
```

A work's Kühn volume comes from Zotero unless it is given here.

### Volume numbers

Volume numbers are **string keys** matching the volume field in Zotero (e.g.
`"1"`, `"2"`, `"17a"`, `"17b"`).  Not every edition covers every volume; omit
volumes that have no digitised facsimile.

---

## Per-volume config object

```json
{
  "pdiff":  <integer>,          // required
  "url":    "<template>",       // required
  "title":  "<html template>",  // required
  "pholes": { "<page>": <integer>, … }  // optional
}
```

### `pdiff` (integer, required)

The constant offset between an edition page number `p` and the physical image
index in the IIIF sequence.  the viewer computes:

```
pno = pad(p + pdiff, 4)
url = vol_config.url.replace("%%", pno)
```

In practice this accounts for prefatory material (title pages, dedications,
tables) that appears before the numbered text pages in the digitised copy but
is not counted in the edition's own pagination.

**Example:** if the facsimile for Kühn vol. 1 has 265 unnumbered images before
edition page 1, set `"pdiff": 265`.

### `url` (string, required)

IIIF Image API URL template for the facsimile host.  The literal string `%%`
is replaced at runtime with the zero-padded 4-digit physical image index
computed from `p + pdiff`.

```
"url": "https://numerabilis.u-paris.fr/iiif/2/bibnum:45674x01:%%/full/full/0/default.jpg"
```

### `title` (string, required)

HTML fragment used as the caption and source link shown below the facsimile
viewer.  `%%` is replaced with the same padded image index so the link points
to the correct page on the host site.

```
"title": "<a target=\"_blank\" class=\"external\" href=\"https://numerabilis.u-pariscite.fr/s/numerabilis/ark:/13685/45674x01/%%\">Université Paris Cité, Bibliothèque numérique Medica</a>"
```

### `pholes` (object, optional)

An ordered map of `"edition_page_number": new_pdiff` pairs for volumes where
the offset between printed page numbers and physical image indices is not
uniform throughout the volume (e.g. because a fold-out plate or a missing page
shifts the count mid-volume).

The viewer iterates the keys in insertion order and applies the last
`new_pdiff` whose key is ≤ the current page number `p`.  Before the first
matching key, the base `pdiff` value applies.

```json
"pholes": { "149": 21 }
```

This means: for pages < 149 use the base `pdiff`; for pages ≥ 149 use `21`
instead.

---

## Adding a new edition

Everything happens in this file.  Keep the commas and quotation marks exactly
as in the existing entries; a missing comma stops the site from building.

1. **Choose a key**, e.g. `"aldine"`, and add it to `editions` with its
   `name`, its margin `label`, and the milestone `unit` used for its pages in
   the XML.  If the XML does not mark its pages yet, pick a unit name (e.g.
   `ed3page`) and use it in the XML as
   `<milestone unit="ed3page" n="<volume>.<page>"/>`.
   This step alone shows the page markers in the texts.
2. **Add the facsimiles**: a top-level entry with the same key and one object
   per volume, with its `url`, `title` and `pdiff` (copy an existing volume
   and change the Medica number, e.g. `00039x01`).  To find `pdiff`, take a
   page whose printed number you know and subtract that number from its image
   number on Medica.  Check a few pages across the volume; if the difference
   changes, record where in `pholes`.
3. **Link each work** to its volume by adding the key to the work's entry,
   e.g. `"aldine": "2"`.

Volumes and works can be added at any time; markers without facsimiles are
still shown, but clicking them does nothing.
