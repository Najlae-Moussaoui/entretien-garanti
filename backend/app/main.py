from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.applications import router as applications_router
from app.routes.auth import router as auth_router
from app.routes.cvs import router as cvs_router
from app.routes.dashboard import router as dashboard_router
from app.routes.jobs import router as jobs_router
from app.routes.plans import router as plans_router
from app.routes.profiles import router as profiles_router
from app.routes.users import router as users_router

app = FastAPI(
    title="Entretien Garanti API",
    description="API de gestion des CV, des offres et des candidatures",
    version="1.0.0"
)

# Autoriser le frontend (Streamlit / React en local)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(profiles_router)
app.include_router(cvs_router)
app.include_router(jobs_router)
app.include_router(applications_router)
app.include_router(dashboard_router)
app.include_router(plans_router)


@app.get("/")
def accueil():
    return {
        "message": "Bienvenue dans Entretien Garanti",
        "status": "API fonctionnelle"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}
