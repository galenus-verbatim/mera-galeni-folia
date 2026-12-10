"""Project-wide filesystem configuration.

The TEI XML sources come from the galenus_cts repository. CI checks it out
as a subdirectory of this repository (./galenus_cts), which is the default.
For local development against a sibling checkout, set GALENUS_CTS_DIR, e.g.

    export GALENUS_CTS_DIR=../galenus_cts

A relative GALENUS_CTS_DIR is resolved against the current working directory.
"""

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent

GALENUS_CTS_DIR = Path(
    os.environ.get("GALENUS_CTS_DIR") or ROOT_DIR / "galenus_cts"
).resolve()
TEI_DATA_DIR = GALENUS_CTS_DIR / "data"
