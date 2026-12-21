"""ApplyPilot FastAPI backend package."""

from pathlib import Path
import sys

# Ensure modular automation/src package is importable from backend runtime
_AUTOMATION_SRC = Path(__file__).resolve().parents[2] / "automation" / "src"
if _AUTOMATION_SRC.exists() and str(_AUTOMATION_SRC) not in sys.path:
    sys.path.append(str(_AUTOMATION_SRC))
