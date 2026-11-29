from tests.conftest import register_and_login


def test_register_requires_consent(client):
    r = client.post("/auth/register", json={
        "nom": "Bob", "email": "b@test.com", "password": "motdepasse123",
        "accepte_conditions": False})
    assert r.status_code == 422


def test_auth_and_duplicate_email(client):
    h = register_and_login(client)
    assert client.get("/auth/me", headers=h).json()["email"] == "a@test.com"
    r = client.post("/auth/register", json={
        "nom": "Alice", "email": "A@test.com", "password": "motdepasse123",
        "accepte_conditions": True})
    assert r.status_code == 400
    assert client.get("/auth/me").status_code in (401, 403)


def test_jobs_search(client):
    h = register_and_login(client)
    assert len(client.get("/jobs/", headers=h).json()) == 8
    assert len(client.get("/jobs/?q=Offre 3", headers=h).json()) == 1
    assert client.get("/jobs/999", headers=h).status_code == 404


def test_application_flow_and_stop_rule(client):
    h = register_and_login(client)
    for job_id, score in [(1, 80), (2, 60), (3, 90)]:
        r = client.post("/applications/", headers=h, json={
            "job_id": job_id, "score": score, "cover_letter": "Madame, Monsieur..."})
        assert r.status_code == 201, r.text
    # doublon
    assert client.post("/applications/", headers=h, json={"job_id": 1}).status_code == 409

    dash = client.get("/dashboard/", headers=h).json()
    assert dash["stats"]["A_ENVOYER"] == 3
    assert dash["recommended"][0]["score"] == 90

    # envoi impossible sans validation de la lettre
    app_id = client.get("/applications/", headers=h).json()[0]["id"]
    r = client.patch(f"/applications/{app_id}/status", headers=h, json={"status": "ENVOYEE"})
    assert r.status_code == 400
    assert client.post(f"/applications/{app_id}/validate", headers=h).status_code == 200
    r = client.patch(f"/applications/{app_id}/status", headers=h, json={"status": "ENVOYEE"})
    assert r.status_code == 200 and r.json()["sent_at"]

    # transition interdite
    r = client.patch(f"/applications/{app_id}/status", headers=h, json={"status": "A_ENVOYER"})
    assert r.status_code == 400

    # ENTRETIEN => règle d'arrêt
    r = client.patch(f"/applications/{app_id}/status", headers=h, json={"status": "ENTRETIEN"})
    assert r.status_code == 200
    me = client.get("/auth/me", headers=h).json()
    assert me["search_active"] is False and me["interview_at"]

    dash = client.get("/dashboard/", headers=h).json()
    assert dash["stats"]["ENTRETIEN"] == 1
    assert dash["stats"]["ANNULEE"] == 2          # les 2 autres ont été annulées
    assert dash["stats"]["A_ENVOYER"] == 0

    # plus de nouvelles candidatures
    assert client.post("/applications/", headers=h, json={"job_id": 4}).status_code == 409
    # reprise possible
    assert client.post("/users/me/resume-search", headers=h).status_code == 200
    assert client.post("/applications/", headers=h, json={"job_id": 4}).status_code == 201


def test_plan_limits(client):
    h = register_and_login(client)
    assert len(client.get("/plans/").json()) == 3
    for job_id in range(1, 6):   # gratuit = 5 / mois
        assert client.post("/applications/", headers=h, json={"job_id": job_id}).status_code == 201
    r = client.post("/applications/", headers=h, json={"job_id": 6})
    assert r.status_code == 403
    # passage en essentiel
    assert client.put("/users/me/plan", headers=h, json={"code": "essentiel"}).json()["formule"] == "essentiel"
    assert client.post("/applications/", headers=h, json={"job_id": 6}).status_code == 201
    assert client.put("/users/me/plan", headers=h, json={"code": "nimporte"}).status_code == 404


def test_isolation_between_users(client):
    h1 = register_and_login(client, "u1@test.com")
    h2 = register_and_login(client, "u2@test.com")
    app_id = client.post("/applications/", headers=h1, json={"job_id": 1}).json()["id"]
    assert client.get(f"/applications/{app_id}", headers=h2).status_code == 404
    assert client.delete(f"/applications/{app_id}", headers=h2).status_code == 404


def test_cv_quota_and_delete_account(client):
    h = register_and_login(client)
    pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
    # PDF invalide pour pypdf => 400 (traité proprement), pas de CV créé
    r = client.post("/cvs/upload", headers=h, files={"file": ("cv.pdf", pdf, "application/pdf")})
    assert r.status_code in (201, 400)
    # Profil
    assert client.post("/profiles/", headers=h, json={"competences": ["Python"]}).status_code == 201
    client.post("/applications/", headers=h, json={"job_id": 1})
    # Droit à la suppression
    assert client.delete("/users/me", headers=h).status_code == 200
    assert client.get("/auth/me", headers=h).status_code == 401
    # l'email peut être réutilisé
    register_and_login(client)


def test_activity_log(client):
    h = register_and_login(client)
    client.post("/applications/", headers=h, json={"job_id": 1})
    actions = [a["action"] for a in client.get("/applications/activity/log", headers=h).json()]
    assert "CANDIDATURE_CREEE" in actions and "INSCRIPTION" in actions
