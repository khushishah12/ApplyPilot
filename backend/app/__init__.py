"""ApplyPilot FastAPI backend package."""

from pathlib import Path
import sys

# Ensure modular automation/src and ml/src packages are importable from backend runtime
_ROOT = Path(__file__).resolve().parents[2]
for _rel in ("automation/src", "ml/src"):
    _path = _ROOT / _rel
    if _path.exists() and str(_path) not in sys.path:
        sys.path.append(str(_path))
