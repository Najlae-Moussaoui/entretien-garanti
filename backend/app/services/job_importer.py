import csv
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import Job


def import_jobs_csv(db: Session, csv_path: str | Path) -> dict:
    """Importe des offres depuis un CSV (jeu de données de démonstration).

    Colonnes reconnues : source, job_id, title, company, location,
    contract_type, salary, description, skills, url.
    Une offre existante (même source + job_id) est mise à jour, pas dupliquée.
    """
    created = updated = 0

    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            title = (row.get("title") or "").strip()
            company = (row.get("company") or "").strip()
            if not title or not company:
                continue

            source = (row.get("source") or "demo").strip()
            external_id = (row.get("job_id") or "").strip() or None

            job = None
            if external_id:
                job = db.query(Job).filter(
                    Job.source == source, Job.external_id == external_id
                ).first()

            values = dict(
                title=title,
                company=company,
                location=(row.get("location") or "").strip() or None,
                contract_type=(row.get("contract_type") or "").strip() or None,
                salary=(row.get("salary") or "").strip() or None,
                description=(row.get("description") or "").strip() or None,
                required_skills=(row.get("skills") or "").strip() or None,
                url=(row.get("url") or "").strip() or None,
            )

            if job:
                for k, v in values.items():
                    setattr(job, k, v)
                updated += 1
            else:
                db.add(Job(source=source, external_id=external_id, **values))
                created += 1

    db.commit()
    return {"created": created, "updated": updated}
