"""Frontend Streamlit d'Entretien Garanti (Membre 4).

L'application parle uniquement à l'API FastAPI. Elle ne touche jamais
directement à la base PostgreSQL.

Lancement local :
    streamlit run frontend/app.py

Variable d'environnement :
    API_URL  adresse de l'API (défaut : http://127.0.0.1:8000)
"""

import json
import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = 30

# Transitions autorisées, copiées de backend/app/models/application.py.
# Elles servent uniquement à limiter les choix affichés : l'API reste la
# seule autorité et refuse toute transition interdite.
TRANSITIONS = {
    "A_ENVOYER": ["ENVOYEE", "ANNULEE"],
    "ENVOYEE": ["REPONSE", "ENTRETIEN", "REFUS"],
    "REPONSE": ["ENTRETIEN", "REFUS"],
    "ENTRETIEN": [],
    "REFUS": [],
    "ANNULEE": [],
}
STATUTS = list(TRANSITIONS)


# --------------------------------------------------------------------------
# Appels à l'API
# --------------------------------------------------------------------------
def _error_message(response):
    """Transforme une réponse d'erreur de l'API en message lisible."""
    try:
        detail = response.json().get("detail")
    except ValueError:
        return f"Erreur {response.status_code}"
    if isinstance(detail, list):  # erreurs de validation (422)
        return " | ".join(
            f"{'.'.join(str(p) for p in item.get('loc', [])[1:])} : {item.get('msg', '')}"
            for item in detail
        )
    return str(detail) if detail else f"Erreur {response.status_code}"


def api(method, path, **kwargs):
    """Appelle l'API et renvoie (succes, donnees_ou_message_d_erreur)."""
    headers = kwargs.pop("headers", {})
    if st.session_state.get("token"):
        headers["Authorization"] = f"Bearer {st.session_state['token']}"
    try:
        response = requests.request(
            method, f"{API_URL}{path}", headers=headers, timeout=TIMEOUT, **kwargs
        )
    except requests.RequestException as exc:
        return False, f"API injoignable sur {API_URL} : {exc}"

    if response.status_code in (401, 403) and st.session_state.get("token"):
        st.session_state.clear()
        return False, "Session expirée. Reconnectez-vous."
    if response.status_code >= 400:
        return False, _error_message(response)
    if not response.content:
        return True, None
    return True, response.json()


def show(result, success_message=None):
    """Affiche le résultat d'un appel. Renvoie True si l'appel a réussi."""
    ok, data = result
    if ok:
        if success_message:
            st.success(success_message)
    else:
        st.error(data)
    return ok


def fmt_date(value, with_time=True):
    """Formate une date ISO renvoyée par l'API."""
    if not value:
        return "—"
    date, _, time = str(value).partition("T")
    return f"{date} {time[:5]}".strip() if with_time else date


# --------------------------------------------------------------------------
# Connexion et inscription
# --------------------------------------------------------------------------
def page_connexion():
    st.title("Entretien Garanti")
    st.caption("Trouvez des offres, adaptez vos candidatures, décrochez un entretien.")

    onglet_connexion, onglet_inscription, onglet_formules = st.tabs(
        ["Connexion", "Inscription", "Formules"]
    )

    with onglet_connexion:
        with st.form("connexion"):
            email = st.text_input("Email")
            password = st.text_input("Mot de passe", type="password")
            if st.form_submit_button("Se connecter"):
                ok, data = api(
                    "POST", "/auth/login", json={"email": email, "password": password}
                )
                if not ok:
                    st.error(data)
                else:
                    st.session_state["token"] = data["access_token"]
                    st.rerun()

    with onglet_inscription:
        with st.form("inscription"):
            nom = st.text_input("Nom complet")
            email = st.text_input("Email", key="email_inscription")
            password = st.text_input(
                "Mot de passe", type="password", key="mdp_inscription"
            )
            st.caption("8 caractères minimum.")
            consent = st.checkbox(
                "J'accepte le traitement de mes données personnelles "
                "(loi 09-08 et RGPD)."
            )
            if st.form_submit_button("Créer mon compte"):
                if not consent:
                    st.error("Le consentement est obligatoire pour créer un compte.")
                elif show(
                    api(
                        "POST",
                        "/auth/register",
                        json={
                            "nom": nom,
                            "email": email,
                            "password": password,
                            "accepte_conditions": True,
                        },
                    ),
                    "Compte créé. Connectez-vous dans l'onglet Connexion.",
                ):
                    pass

    with onglet_formules:
        ok, plans = api("GET", "/plans/")
        if not ok:
            st.error(plans)
        else:
            for plan in plans:
                st.subheader(f"{plan['name']} — {plan['price']:.0f} MAD")
                st.write(plan.get("description") or "")
                st.write(
                    f"{plan['max_applications']} candidatures/mois · "
                    f"{plan['max_cvs']} CV"
                )


# --------------------------------------------------------------------------
# Tableau de bord
# --------------------------------------------------------------------------
def page_tableau_de_bord():
    st.title("Tableau de bord")
    ok, data = api("GET", "/dashboard/")
    if not ok:
        st.error(data)
        return

    plan, stats = data["plan"], data["stats"]
    st.write(f"Bonjour **{data['nom']}**.")

    if not data["search_active"]:
        st.success(
            "Entretien obtenu le "
            f"{fmt_date(data['interview_at'])} : la recherche est arrêtée. "
            "Vous pouvez la reprendre depuis la page Mon compte."
        )

    colonnes = st.columns(4)
    colonnes[0].metric("Formule", plan["name"])
    colonnes[1].metric(
        "Candidatures ce mois",
        f"{plan['used_this_month']} / {plan['max_applications']}",
        f"{plan['remaining']} restantes",
    )
    colonnes[2].metric("CV", f"{plan['cvs_count']} / {plan['max_cvs']}")
    colonnes[3].metric("Total candidatures", stats["TOTAL"])

    st.subheader("Répartition par statut")
    colonnes = st.columns(len(STATUTS))
    for colonne, statut in zip(colonnes, STATUTS):
        colonne.metric(statut.replace("_", " ").title(), stats.get(statut, 0))

    st.subheader("Candidatures recommandées")
    recommandees = data.get("recommended") or []
    if not recommandees:
        st.info("Aucune candidature à envoyer pour le moment.")
    for candidature in recommandees:
        offre = candidature.get("job") or {}
        score = candidature.get("score")
        st.write(
            f"- **{offre.get('title', '?')}** chez {offre.get('company', '?')}"
            + (f" — score {score:.0f}/100" if score is not None else "")
        )

    st.subheader("Activité récente")
    for candidature in data.get("recent") or []:
        offre = candidature.get("job") or {}
        st.write(
            f"- [{candidature['status']}] {offre.get('title', '?')} "
            f"({fmt_date(candidature.get('created_at'), with_time=False)})"
        )


# --------------------------------------------------------------------------
# Offres
# --------------------------------------------------------------------------
def page_offres():
    st.title("Offres d'emploi")

    with st.form("recherche_offres"):
        colonnes = st.columns(3)
        mot_cle = colonnes[0].text_input("Mot-clé")
        lieu = colonnes[1].text_input("Lieu")
        limite = colonnes[2].slider("Résultats", 5, 100, 20)
        st.form_submit_button("Rechercher")

    parametres = {"limit": limite}
    if mot_cle:
        parametres["q"] = mot_cle
    if lieu:
        parametres["location"] = lieu

    ok, offres = api("GET", "/jobs/", params=parametres)
    if not ok:
        st.error(offres)
        return
    if not offres:
        st.info("Aucune offre ne correspond à cette recherche.")
        return

    ok, cvs = api("GET", "/cvs/")
    choix_cv = {cv["filename"]: cv["id"] for cv in cvs} if ok else {}

    st.caption(f"{len(offres)} offre(s).")
    for offre in offres:
        titre = f"{offre['title']} — {offre['company']}"
        with st.expander(f"{titre} ({offre.get('location') or 'lieu non précisé'})"):
            if offre.get("contract_type"):
                st.write(f"**Contrat** : {offre['contract_type']}")
            if offre.get("salary"):
                st.write(f"**Salaire** : {offre['salary']}")
            if offre.get("required_skills"):
                st.write(f"**Compétences** : {offre['required_skills']}")
            if offre.get("url"):
                st.write(f"[Voir l'offre d'origine]({offre['url']})")
            st.write(offre.get("description") or "Pas de description.")

            with st.form(f"candidature_{offre['id']}"):
                cv_choisi = (
                    st.selectbox(
                        "CV à joindre", ["Aucun"] + list(choix_cv), key=f"cv_{offre['id']}"
                    )
                    if choix_cv
                    else "Aucun"
                )
                lettre = st.text_area("Lettre de motivation", key=f"l_{offre['id']}")
                if st.form_submit_button("Postuler"):
                    corps = {"job_id": offre["id"]}
                    if cv_choisi != "Aucun":
                        corps["cv_id"] = choix_cv[cv_choisi]
                    if lettre.strip():
                        corps["cover_letter"] = lettre
                    if show(
                        api("POST", "/applications/", json=corps),
                        "Candidature créée. Validez la lettre avant l'envoi.",
                    ):
                        st.rerun()


# --------------------------------------------------------------------------
# Candidatures
# --------------------------------------------------------------------------
def page_candidatures():
    st.title("Mes candidatures")

    filtre = st.selectbox("Filtrer par statut", ["Tous"] + STATUTS)
    parametres = {"limit": 200}
    if filtre != "Tous":
        parametres["status"] = filtre

    ok, candidatures = api("GET", "/applications/", params=parametres)
    if not ok:
        st.error(candidatures)
        return
    if not candidatures:
        st.info("Aucune candidature. Rendez-vous sur la page Offres.")
        return

    for candidature in candidatures:
        offre = candidature.get("job") or {}
        entete = (
            f"[{candidature['status']}] {offre.get('title', 'Offre supprimée')} "
            f"— {offre.get('company', '?')}"
        )
        with st.expander(entete):
            st.write(f"Créée le {fmt_date(candidature.get('created_at'))}")
            if candidature.get("sent_at"):
                st.write(f"Envoyée le {fmt_date(candidature['sent_at'])}")
            if candidature.get("score") is not None:
                st.write(f"Score de correspondance : {candidature['score']:.0f}/100")
            if candidature.get("match_explanation"):
                st.json(candidature["match_explanation"])

            modifiable = candidature["status"] == "A_ENVOYER"
            with st.form(f"lettre_{candidature['id']}"):
                lettre = st.text_area(
                    "Lettre de motivation",
                    value=candidature.get("cover_letter") or "",
                    height=200,
                    disabled=not modifiable,
                )
                if st.form_submit_button("Enregistrer la lettre", disabled=not modifiable):
                    if show(
                        api(
                            "PUT",
                            f"/applications/{candidature['id']}",
                            json={"cover_letter": lettre},
                        ),
                        "Lettre enregistrée. Elle doit être validée à nouveau.",
                    ):
                        st.rerun()

            if candidature["letter_validated"]:
                st.success("Lettre validée.")
            elif candidature.get("cover_letter"):
                st.warning("Lettre non validée : l'envoi est bloqué.")
                if st.button("Valider la lettre", key=f"v_{candidature['id']}"):
                    if show(
                        api("POST", f"/applications/{candidature['id']}/validate"),
                        "Lettre validée.",
                    ):
                        st.rerun()

            suivants = TRANSITIONS[candidature["status"]]
            colonne_statut, colonne_suppression = st.columns(2)
            with colonne_statut:
                if suivants:
                    nouveau = st.selectbox(
                        "Nouveau statut", suivants, key=f"s_{candidature['id']}"
                    )
                    if st.button("Changer le statut", key=f"b_{candidature['id']}"):
                        if show(
                            api(
                                "PATCH",
                                f"/applications/{candidature['id']}/status",
                                json={"status": nouveau},
                            ),
                            f"Statut changé en {nouveau}.",
                        ):
                            st.rerun()
                else:
                    st.caption("Statut final : aucune évolution possible.")
            with colonne_suppression:
                if st.button("Supprimer", key=f"d_{candidature['id']}"):
                    if show(
                        api("DELETE", f"/applications/{candidature['id']}"),
                        "Candidature supprimée.",
                    ):
                        st.rerun()

    st.subheader("Journal d'activité")
    ok, journal = api("GET", "/applications/activity/log", params={"limit": 20})
    if ok:
        for ligne in journal:
            st.write(
                f"- {fmt_date(ligne.get('created_at'))} — **{ligne['action']}** "
                f"{ligne.get('details') or ''}"
            )


# --------------------------------------------------------------------------
# CV
# --------------------------------------------------------------------------
def page_cvs():
    st.title("Mes CV")
    st.caption("Formats acceptés : PDF et DOCX, 5 Mo maximum.")

    fichier = st.file_uploader("Déposer un CV", type=["pdf", "docx"])
    if fichier and st.button("Envoyer"):
        if show(
            api(
                "POST",
                "/cvs/upload",
                files={"file": (fichier.name, fichier.getvalue(), fichier.type)},
            ),
            "CV importé.",
        ):
            st.rerun()

    ok, cvs = api("GET", "/cvs/")
    if not ok:
        st.error(cvs)
        return
    if not cvs:
        st.info("Aucun CV importé.")
        return

    for cv in cvs:
        with st.expander(f"{cv['filename']} ({fmt_date(cv.get('uploaded_at'))})"):
            texte = cv.get("extracted_text") or ""
            st.write(f"Texte extrait : {len(texte)} caractères.")
            if texte:
                st.text_area("Aperçu", value=texte[:3000], height=200, disabled=True,
                             key=f"t_{cv['id']}")
            if st.button("Supprimer", key=f"sup_{cv['id']}"):
                if show(api("DELETE", f"/cvs/{cv['id']}"), "CV supprimé."):
                    st.rerun()


# --------------------------------------------------------------------------
# Profil
# --------------------------------------------------------------------------
def _zone_json(libelle, valeur, cle):
    """Zone de saisie JSON. Renvoie (valeur_decodee, erreur)."""
    texte = st.text_area(
        libelle, value=json.dumps(valeur, ensure_ascii=False, indent=2), key=cle
    )
    try:
        return json.loads(texte), None
    except json.JSONDecodeError as exc:
        return None, f"{libelle} : JSON invalide ({exc.msg} ligne {exc.lineno})"


def page_profil():
    st.title("Mon profil")
    st.caption(
        "Le profil structuré est alimenté par le module IA, mais reste modifiable ici."
    )

    ok, profil = api("GET", "/profiles/me")
    if not ok and "introuvable" in str(profil):
        st.info("Vous n'avez pas encore de profil.")
        if st.button("Créer mon profil"):
            if show(api("POST", "/profiles/", json={}), "Profil créé."):
                st.rerun()
        return
    if not ok:
        st.error(profil)
        return

    competences = st.text_area(
        "Compétences (une par ligne)", value="\n".join(map(str, profil["competences"]))
    )
    langues = st.text_area(
        "Langues (une par ligne)", value="\n".join(map(str, profil["langues"]))
    )
    experiences, erreur_exp = _zone_json("Expériences (JSON)", profil["experiences"], "exp")
    formations, erreur_for = _zone_json("Formations (JSON)", profil["formations"], "for")
    preferences, erreur_pre = _zone_json("Préférences (JSON)", profil["preferences"], "pre")

    if st.button("Enregistrer le profil"):
        erreurs = [e for e in (erreur_exp, erreur_for, erreur_pre) if e]
        if erreurs:
            for erreur in erreurs:
                st.error(erreur)
            return
        show(
            api(
                "PUT",
                "/profiles/me",
                json={
                    "competences": [l.strip() for l in competences.splitlines() if l.strip()],
                    "langues": [l.strip() for l in langues.splitlines() if l.strip()],
                    "experiences": experiences,
                    "formations": formations,
                    "preferences": preferences,
                },
            ),
            "Profil enregistré.",
        )


# --------------------------------------------------------------------------
# Compte
# --------------------------------------------------------------------------
def page_compte(utilisateur):
    st.title("Mon compte")
    st.write(f"**Email** : {utilisateur['email']}")
    st.write(f"**Inscrit le** : {fmt_date(utilisateur.get('date_inscription'))}")

    with st.form("nom"):
        nom = st.text_input("Nom", value=utilisateur["nom"])
        if st.form_submit_button("Mettre à jour"):
            if show(api("PUT", "/users/me", json={"nom": nom}), "Nom mis à jour."):
                st.rerun()

    st.subheader("Formule")
    ok, plans = api("GET", "/plans/")
    if ok:
        codes = [plan["code"] for plan in plans]
        libelles = {
            plan["code"]: f"{plan['name']} — {plan['price']:.0f} MAD "
            f"({plan['max_applications']} candidatures, {plan['max_cvs']} CV)"
            for plan in plans
        }
        index = codes.index(utilisateur["formule"]) if utilisateur["formule"] in codes else 0
        code = st.selectbox(
            "Choisir une formule", codes, index=index, format_func=libelles.get
        )
        if st.button("Changer de formule"):
            if show(
                api("PUT", "/users/me/plan", json={"code": code}), "Formule changée."
            ):
                st.rerun()

    if not utilisateur["search_active"]:
        st.subheader("Recherche arrêtée")
        st.write("Un entretien a été obtenu, la recherche est donc arrêtée.")
        if st.button("Reprendre la recherche"):
            if show(api("POST", "/users/me/resume-search"), "Recherche reprise."):
                st.rerun()

    st.subheader("Supprimer mon compte")
    st.caption(
        "Suppression définitive du compte, des CV et des candidatures "
        "(droit à l'effacement, loi 09-08 et RGPD)."
    )
    confirmation = st.text_input("Tapez SUPPRIMER pour confirmer")
    if st.button("Supprimer définitivement", disabled=confirmation != "SUPPRIMER"):
        ok, data = api("DELETE", "/users/me")
        if ok:
            st.session_state.clear()
            st.rerun()
        else:
            st.error(data)


# --------------------------------------------------------------------------
# Point d'entrée
# --------------------------------------------------------------------------
def main():
    st.set_page_config(page_title="Entretien Garanti", page_icon="🎯", layout="wide")

    if not st.session_state.get("token"):
        page_connexion()
        return

    ok, utilisateur = api("GET", "/auth/me")
    if not ok:
        st.error(utilisateur)
        if st.button("Retour à la connexion"):
            st.session_state.clear()
            st.rerun()
        return

    with st.sidebar:
        st.write(f"**{utilisateur['nom']}**")
        st.caption(f"Formule {utilisateur['formule']}")
        if not utilisateur["search_active"]:
            st.warning("Recherche arrêtée")
        pages = {
            "Tableau de bord": page_tableau_de_bord,
            "Offres": page_offres,
            "Mes candidatures": page_candidatures,
            "Mes CV": page_cvs,
            "Mon profil": page_profil,
            "Mon compte": lambda: page_compte(utilisateur),
        }
        choix = st.radio("Navigation", list(pages))
        if st.button("Se déconnecter"):
            st.session_state.clear()
            st.rerun()
        st.caption(f"API : {API_URL}")

    pages[choix]()


if __name__ == "__main__":
    main()
