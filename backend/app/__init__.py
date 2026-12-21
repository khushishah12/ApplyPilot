"""ApplyPilot FastAPI backend package."""

from pathlib import Path
import sys

# Ensure modular automation/src, ml/src, and repo root (for ml.*) are importable
_ROOT = Path(__file__).resolve().parents[2]
for _candidate in (_ROOT, _ROOT / "automation" / "src", _ROOT / "ml" / "src"):
    if _candidate.exists() and str(_candidate) not in sys.path:
        sys.path.append(str(_candidate))
