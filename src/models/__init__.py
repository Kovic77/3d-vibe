"""Canonical parametric models, one part per file.

`src/models/` is versioned. `private/models/` (git-ignored, optional) is part of the same
package: a model there is `models.<name>` too, so `cad`, the tests and the MCP sandbox
(`from models import <sibling>`) treat both alike. On a name clash `src/models/` wins.
"""

from pathlib import Path

PRIVATE_MODELS = Path(__file__).resolve().parents[2] / "private" / "models"

if PRIVATE_MODELS.is_dir():
    __path__.append(str(PRIVATE_MODELS))
