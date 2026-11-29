import os

# Variables factices AVANT d'importer l'application
os.environ.setdefault("SECRET_KEY", "test-secret-key")
for k, v in dict(DB_USER="x", DB_PASSWORD="x", DB_HOST="localhost",
                 DB_PORT="5432", DB_NAME="x").items():
    os.environ.setdefault(k, v)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
import app.models  # noqa: F401
from app.main import app
from app.services.plans import seed_plans


@pytest.fixture()
def client():
    """Base SQLite en mémoire : les tests ne touchent pas à PostgreSQL."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with TestingSession() as db:
        seed_plans(db)
        from app.models import Job
        db.add_all([
            Job(source="demo", external_id=str(i), title=f"Offre {i}", company="ACME",
                location="Rabat", required_skills="Python")
            for i in range(1, 9)
        ])
        db.commit()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register_and_login(client, email="a@test.com", nom="Alice Test"):
    r = client.post("/auth/register", json={
        "nom": nom, "email": email, "password": "motdepasse123",
        "accepte_conditions": True})
    assert r.status_code == 201, r.text
    r = client.post("/auth/login", json={"email": email, "password": "motdepasse123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
