from typing import Annotated

from fastapi import Path

# An id in a URL. The upper bound is SQLite's largest integer.
PathId = Annotated[int, Path(ge=1, le=2**63 - 1)]
