import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
os.environ.setdefault("API_KEYS", "cle-de-test")
os.environ.setdefault("RATE_LIMIT_PER_MIN", "1000")
MODELE = RACINE / "api" / "model" / "model.joblib"
