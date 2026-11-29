"""Initialise la base : tables + formules + offres de démonstration.

    python -m app.seed            # crée les tables manquantes + seed
    python -m app.seed --reset    # ATTENTION : supprime toutes les tables (dev)
"""
import os
import sys
from pathlib import Path

from app.database import Base, SessionLocal, engine
import app.models  # noqa: F401  (enregistre les modèles dans Base.metadata)
from app.services.job_importer import import_jobs_csv
from app.services.plans import seed_plans

ROOT = Path(__file__).resolve().parents[2]
JOBS_CSV = Path(os.getenv("JOBS_CSV_PATH", ROOT / "data" / "jobs.csv"))


def init_db(reset: bool = False) -> None:
    if reset:
        Base.metadata.drop_all(bind=engine)
        print("Tables supprimées.")
    Base.metadata.create_all(bind=engine)
    print("Tables créées.")

    db = SessionLocal()
    try:
        seed_plans(db)
        print("Formules créées : gratuit / essentiel / premium")
        if JOBS_CSV.exists():
            print("Offres importées :", import_jobs_csv(db, JOBS_CSV))
        else:
            print(f"Fichier d'offres introuvable : {JOBS_CSV}")
    finally:
        db.close()


if __name__ == "__main__":
    init_db(reset="--reset" in sys.argv)
