# Entretien garanti

Agent IA de candidature automatique : à partir du CV d'un candidat, le système trouve des offres pertinentes, adapte les documents de candidature et suit les réponses jusqu'au premier entretien.

Mini-projet de 4 étudiants. Documentation technique détaillée : `docs/Documentation_Backend_Entretien_Garanti.docx`.

## Équipe

| Membre | Rôle |
|---|---|
| Membre 1 | Backend FastAPI et base PostgreSQL |
| Membre 2 | IA et CV (extraction, matching) |
| Membre 3 | Offres d'emploi et lettres de motivation |
| Membre 4 | Frontend Streamlit, Docker |

## Architecture

```
[Frontend Streamlit] <-> [API FastAPI] <-> [PostgreSQL]
                              |
              +---------------+----------------+
              |               |                |
        [Parseur CV]   [Collecteur d'offres]  [Module IA / LLM]
```

```
backend/app/
├── main.py        point d'entrée FastAPI
├── database.py    connexion PostgreSQL
├── seed.py        création des tables + données de départ
├── core/          sécurité (argon2, JWT) et dépendances
├── models/        tables SQLAlchemy
├── schemas/       validation Pydantic
├── services/      logique réutilisable (quotas, journal, import d'offres)
└── routes/        endpoints de l'API
```

## Installation

Prérequis : Python 3.12+, PostgreSQL, Git.

1. Cloner le dépôt et passer sur la branche de développement :
   ```bash
   git clone https://github.com/Najlae-Moussaoui/entretien-garanti.git
   cd entretien-garanti
   git checkout develop
   ```
2. Créer une base PostgreSQL vide (par exemple `entretien_garanti`) avec pgAdmin.
3. Créer le fichier `.env` à la racine à partir du modèle :
   ```bash
   copy .env.example .env      # Windows
   cp .env.example .env        # Linux / macOS
   ```
   Puis renseigner `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME` et une `SECRET_KEY` d'au moins 32 caractères :
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
4. Installer les dépendances :
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\Activate.ps1          # Windows PowerShell
   source .venv/bin/activate           # Linux / macOS
   pip install -r requirements.txt
   ```
5. Créer les tables et charger les formules et les offres de démonstration :
   ```bash
   python -m app.seed
   ```
   `python -m app.seed --reset` supprime toutes les tables avant de les recréer (développement uniquement, à utiliser après un changement de modèle).

## Lancement

```bash
cd backend
uvicorn app.main:app --reload
```

- API : http://127.0.0.1:8000
- Documentation interactive (Swagger) : http://127.0.0.1:8000/docs

Dans Swagger : `POST /auth/register`, puis `POST /auth/login`, puis bouton **Authorize** pour coller le token.

### Frontend Streamlit

Dans un second terminal, depuis la racine du projet (l'API doit déjà tourner) :

```bash
pip install -r frontend/requirements.txt
streamlit run frontend/app.py
```

- Interface : http://localhost:8501

Le frontend ne parle qu'à l'API, jamais directement à PostgreSQL. L'adresse de
l'API se règle avec la variable d'environnement `API_URL`
(défaut : `http://127.0.0.1:8000`).

Pages : Tableau de bord, Offres, Mes candidatures, Mes CV, Mon profil, Mon compte.

## Docker

### Démonstration en un clic (Windows)

Double-cliquer sur **`demo.bat`** à la racine du projet. Le script démarre
Docker Desktop s'il est arrêté, construit et lance la pile, attend que les trois
services soient réellement prêts, puis ouvre l'interface dans le navigateur.
Environ 30 secondes quand les images sont déjà construites.

**`stop.bat`** arrête la pile en conservant les données.

### En ligne de commande

Tout lancer (base, API, frontend) en une commande :

```bash
docker compose up --build -d --wait
```

`--wait` rend la main seulement quand les trois services sont sains.

- Frontend : http://localhost:8501
- API : http://localhost:8000/docs
- PostgreSQL : port **5433** sur la machine (5432 est déjà pris par le
  PostgreSQL installé localement). Dans Docker, les services se parlent sur 5432.

La base Docker est séparée de la base locale : elle part vide et le conteneur
`backend` lance `python -m app.seed` à son démarrage. Le seed est idempotent :
un second démarrage met les offres à jour au lieu de les dupliquer.

Les données survivent à `docker compose down` grâce à deux volumes nommés :
`pgdata` (base) et `cvuploads` (CV déposés). Pour repartir de zéro :

```bash
docker compose down -v
```

Arrêter la pile sans perdre les données :

```bash
docker compose down
```

## Tests

```bash
cd backend
python -m pytest -q
```

Les 8 tests utilisent une base SQLite en mémoire et ne touchent pas à PostgreSQL.

## Principaux endpoints

| Domaine | Routes |
|---|---|
| Authentification | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Utilisateur | `PUT /users/me`, `PUT /users/me/plan`, `POST /users/me/resume-search`, `DELETE /users/me` |
| Profil | `POST /profiles/`, `GET /profiles/me`, `PUT /profiles/me` |
| CV | `POST /cvs/upload`, `GET /cvs/`, `GET /cvs/{id}`, `DELETE /cvs/{id}` |
| Offres | `GET /jobs/`, `GET /jobs/{id}` |
| Candidatures | `POST /applications/`, `GET /applications/`, `PUT /applications/{id}`, `POST /applications/{id}/validate`, `PATCH /applications/{id}/status`, `DELETE /applications/{id}` |
| Suivi | `GET /dashboard/`, `GET /applications/activity/log`, `GET /plans/` |

## Règles métier

- **3 formules** : Gratuit (5 candidatures/mois, 1 CV), Essentiel (30, 3 CV), Premium (100, 10 CV).
- **Statuts** : `A_ENVOYER`, `ENVOYEE`, `REPONSE`, `ENTRETIEN`, `REFUS`, `ANNULEE`.
- **Règle d'arrêt** : dès qu'une candidature passe à `ENTRETIEN`, la recherche s'arrête, les candidatures `A_ENVOYER` sont annulées et toute nouvelle candidature est refusée.
- **Transparence** : une candidature ne peut être envoyée que si le candidat a validé la lettre.

## Intégration entre modules

- **IA / CV** : lire le texte via `GET /cvs/{id}` (`extracted_text`), enregistrer le profil structuré via `PUT /profiles/me`, enregistrer le score via `POST /applications/` (`score`, `match_explanation`).
- **Offres** : insérer dans la table `jobs` (`source`, `external_id`, `title`, `company`, `location`, `description`, `required_skills`, `url`). `data/jobs.csv` est un jeu de démonstration.
- **Lettres** : transmettre le texte dans `cover_letter` de `POST /applications/`.
- **Frontend** : envoyer le token dans l'en-tête `Authorization: Bearer <token>`.

## Travail en équipe (Git)

- `main` : version stable, aucun push direct.
- `develop` : branche d'intégration.
- `feature/<tache>` : une branche par tâche, créée depuis `develop`, fusionnée par Pull Request après relecture.

```bash
git checkout develop && git pull
git checkout -b feature/ma-tache
# ... travail ...
git add . && git commit -m "Description claire"
git push -u origin feature/ma-tache
```

Après un `git pull` qui modifie les modèles, relancer `python -m app.seed --reset`. Les changements de tables sont à coordonner avec le Membre 1.

## Sécurité et données personnelles

- Ne jamais publier `.env`, `.venv` ni `backend/uploads/` (CV = données personnelles).
- Mots de passe hachés (argon2), authentification par JWT.
- Consentement obligatoire à l'inscription et droit à la suppression (`DELETE /users/me`), conformément à la loi marocaine 09-08 et au RGPD.
- Collecte d'offres : respecter les conditions d'utilisation et le `robots.txt` des sites.
- L'IA ne doit jamais inventer de compétences ou d'expériences absentes du CV.

## Limites connues

- Pas de système de migration (Alembic) : `--reset` en développement.
- Offres de démonstration : la collecte réelle est à faire.
- Envoi réel d'e-mails et détection des réponses non implémentés.
- Le frontend affiche le profil structuré en JSON brut (expériences, formations,
  préférences) : un formulaire dédié reste à faire.
