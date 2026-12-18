"""Frontend Streamlit d'Entretien Garanti (Membre 4).

L'application parle uniquement à l'API FastAPI. Elle ne touche jamais
directement à la base PostgreSQL.

Lancement local :
    streamlit run frontend/app.py

Variables d'environnement :
    API_URL   adresse de l'API (défaut : http://127.0.0.1:8000)
    DEBUG_UI  "1" pour afficher l'adresse de l'API dans la barre latérale

Nécessite Streamlit >= 1.29 (st.container(border=True)).
"""

import html
import json
import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
DEBUG_UI = os.getenv("DEBUG_UI", "").lower() in ("1", "true", "yes")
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

# Libellé affiché, couleur du texte, couleur de fond, pastille.
# Les codes envoyés à l'API ne changent pas.
STATUT_INFO = {
    "A_ENVOYER": ("À envoyer", "#9A6412", "#FDF1D8", "🟠"),
    "ENVOYEE": ("Envoyée", "#2B6CB0", "#E4EFFA", "🔵"),
    "REPONSE": ("Réponse reçue", "#6B46C1", "#EDE7FA", "🟣"),
    "ENTRETIEN": ("Entretien", "#1F7A4D", "#DFF4E8", "🟢"),
    "REFUS": ("Refus", "#B83232", "#FBE5E5", "🔴"),
    "ANNULEE": ("Annulée", "#5F6B76", "#E9EDF1", "⚪"),
}

PAGES_ICONES = {
    "Tableau de bord": "🏠",
    "Offres": "🔎",
    "Mes candidatures": "📨",
    "Mes CV": "📄",
    "Mon profil": "👤",
    "Mon compte": "⚙️",
}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@600;700&family=Instrument+Sans:wght@400;500;600&display=swap');

.stApp { font-family: 'Instrument Sans', sans-serif; }
h1, h2, h3 {
    font-family: 'Bricolage Grotesque', sans-serif !important;
    letter-spacing: -0.015em;
    color: #12263A;
}
h1 { font-size: 2.1rem !important; }
.block-container { padding-top: 2.5rem; max-width: 1100px; }

[data-testid="stSidebar"] { border-right: 1px solid #DDE3E9; }

.badge {
    display: inline-block; padding: 2px 10px; border-radius: 999px;
    font-size: 0.82rem; font-weight: 600; white-space: nowrap;
}
.avatar {
    width: 44px; height: 44px; border-radius: 50%;
    background: #12263A; color: #fff; display: flex;
    align-items: center; justify-content: center;
    font-family: 'Bricolage Grotesque', sans-serif; font-size: 1.2rem; font-weight: 700;
}
.who { display: flex; align-items: center; gap: 12px; margin-bottom: 4px; }
.who .name { font-weight: 600; color: #12263A; line-height: 1.2; }

.big { font-family: 'Bricolage Grotesque', sans-serif; font-size: 2rem;
       font-weight: 700; color: #12263A; line-height: 1.1; }
.muted { color: #5F6B76; font-size: 0.9rem; }

.pipe { display: flex; height: 14px; border-radius: 7px; overflow: hidden;
        background: #E3E8ED; margin: 6px 0 14px 0; }
.pipe span { display: block; height: 100%; }
.stat .n { font-family: 'Bricolage Grotesque', sans-serif; font-size: 1.8rem;
           font-weight: 700; color: #12263A; line-height: 1.1; margin-bottom: 4px; }

.row { display: flex; align-items: center; gap: 10px; padding: 6px 0;
       border-bottom: 1px solid #EEF1F4; }
.row:last-child { border-bottom: none; }
.row .t { flex: 1; color: #12263A; }
.row .d { color: #5F6B76; font-size: 0.85rem; }
"""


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
        if DEBUG_UI:
            return False, f"API injoignable sur {API_URL} : {exc}"
        return False, "Le service est momentanément injoignable. Réessayez dans un instant."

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
# Aides d'affichage
# --------------------------------------------------------------------------
def esc(valeur):
    return html.escape(str(valeur if valeur is not None else ""))


def statut_label(statut):
    return STATUT_INFO.get(statut, (statut,))[0]


def badge(statut):
    """Pastille colorée HTML pour un statut."""
    label, fg, bg, _ = STATUT_INFO.get(statut, (statut, "#5F6B76", "#E9EDF1", "⚪"))
    return f'<span class="badge" style="color:{fg};background:{bg}">{esc(label)}</span>'


def aller(page):
    """Callback de bouton : change de page dans la navigation."""
    st.session_state["nav"] = page


def barre(utilise, maximum):
    """Barre de progression sûre (maximum nul ou dépassé)."""
    ratio = (utilise / maximum) if maximum else 0
    st.progress(min(max(ratio, 0.0), 1.0))


# --------------------------------------------------------------------------
# Connexion et inscription
# --------------------------------------------------------------------------
def page_connexion():
    _, centre, _ = st.columns([1, 2, 1])
    with centre:
        st.title("Entretien Garanti")
        st.caption("Trouvez des offres, adaptez vos candidatures, décrochez un entretien.")

        onglet_connexion, onglet_inscription, onglet_formules = st.tabs(
            ["Connexion", "Inscription", "Formules"]
        )

        with onglet_connexion:
            with st.form("connexion"):
                email = st.text_input("Email")
                password = st.text_input("Mot de passe", type="password")
                if st.form_submit_button("Se connecter", type="primary"):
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
                if st.form_submit_button("Créer mon compte", type="primary"):
                    if not consent:
                        st.error("Le consentement est obligatoire pour créer un compte.")
                    else:
                        show(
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
                        )

        with onglet_formules:
            ok, plans = api("GET", "/plans/")
            if not ok:
                st.error(plans)
            elif plans:
                for colonne, plan in zip(st.columns(len(plans)), plans):
                    with colonne.container(border=True):
                        st.subheader(plan["name"])
                        st.markdown(
                            f'<div class="big">{plan["price"]:.0f} MAD</div>'
                            '<div class="muted">par mois</div>',
                            unsafe_allow_html=True,
                        )
                        st.write(plan.get("description") or "")
                        st.write(
                            f"**{plan['max_applications']}** candidatures par mois  \n"
                            f"**{plan['max_cvs']}** CV"
                        )


# --------------------------------------------------------------------------
# Tableau de bord
# --------------------------------------------------------------------------
def page_tableau_de_bord():
    ok, data = api("GET", "/dashboard/")
    if not ok:
        st.error(data)
        return

    plan, stats = data["plan"], data["stats"]
    st.title(f"Bonjour {data['nom']}")

    if not data["search_active"]:
        st.success(
            "Entretien obtenu le "
            f"{fmt_date(data['interview_at'])} : la recherche est arrêtée. "
            "Vous pouvez la reprendre depuis la page Mon compte."
        )

    # --- Quotas de la formule --------------------------------------------
    c_formule, c_candidatures, c_cv = st.columns(3)
    with c_formule.container(border=True):
        st.caption("Formule")
        st.markdown(f'<div class="big">{esc(plan["name"])}</div>', unsafe_allow_html=True)
        st.button("Changer de formule", key="to_compte", on_click=aller, args=("Mon compte",))

    with c_candidatures.container(border=True):
        st.caption("Candidatures ce mois")
        st.markdown(
            f'<div class="big">{plan["used_this_month"]} / {plan["max_applications"]}</div>',
            unsafe_allow_html=True,
        )
        barre(plan["used_this_month"], plan["max_applications"])
        if plan["remaining"] > 0:
            st.caption(f"{plan['remaining']} restantes")
        else:
            st.warning("Limite atteinte. Passez à une formule supérieure pour continuer.")

    with c_cv.container(border=True):
        st.caption("CV importés")
        st.markdown(
            f'<div class="big">{plan["cvs_count"]} / {plan["max_cvs"]}</div>',
            unsafe_allow_html=True,
        )
        barre(plan["cvs_count"], plan["max_cvs"])
        if plan["cvs_count"] == 0:
            st.button("Importer un CV", key="to_cv", on_click=aller, args=("Mes CV",))
        else:
            st.caption(f"{max(plan['max_cvs'] - plan['cvs_count'], 0)} restant(s)")

    # --- Répartition par statut ------------------------------------------
    total = stats.get("TOTAL", sum(stats.get(s, 0) for s in STATUTS))
    st.subheader(f"Répartition par statut ({total})")
    if total:
        segments = "".join(
            f'<span style="width:{stats.get(s, 0) / total * 100:.2f}%;'
            f'background:{STATUT_INFO[s][1]}"></span>'
            for s in STATUTS
            if stats.get(s, 0)
        )
        st.markdown(f'<div class="pipe">{segments}</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="pipe"></div>', unsafe_allow_html=True)

    for colonne, statut in zip(st.columns(len(STATUTS)), STATUTS):
        colonne.markdown(
            f'<div class="stat"><div class="n">{stats.get(statut, 0)}</div>'
            f"{badge(statut)}</div>",
            unsafe_allow_html=True,
        )

    # --- Candidatures recommandées ---------------------------------------
    st.subheader("Candidatures recommandées")
    recommandees = data.get("recommended") or []
    if not recommandees:
        with st.container(border=True):
            st.write("Aucune candidature à envoyer pour le moment.")
            st.caption("Parcourez les offres : les plus pertinentes pour votre profil apparaîtront ici.")
            st.button("Parcourir les offres", key="to_offres", type="primary",
                      on_click=aller, args=("Offres",))
    for candidature in recommandees:
        offre = candidature.get("job") or {}
        score = candidature.get("score")
        with st.container(border=True):
            gauche, milieu, droite = st.columns([4, 2, 2])
            gauche.markdown(
                f"**{offre.get('title', '?')}**  \n"
                f"<span class='muted'>{esc(offre.get('company', '?'))}</span>",
                unsafe_allow_html=True,
            )
            if score is not None:
                milieu.caption(f"Correspondance : {score:.0f}/100")
                milieu.progress(min(max(score / 100, 0.0), 1.0))
            droite.button(
                "Ouvrir",
                key=f"reco_{candidature.get('id', offre.get('title'))}",
                on_click=aller,
                args=("Mes candidatures",),
            )

    # --- Activité récente ------------------------------------------------
    st.subheader("Activité récente")
    recentes = data.get("recent") or []
    if not recentes:
        st.caption("Rien pour l'instant.")
    else:
        lignes = "".join(
            f'<div class="row">{badge(c["status"])}'
            f'<span class="t">{esc((c.get("job") or {}).get("title", "?"))}</span>'
            f'<span class="d">{esc(fmt_date(c.get("created_at"), with_time=False))}</span></div>'
            for c in recentes
        )
        st.markdown(lignes, unsafe_allow_html=True)


# --------------------------------------------------------------------------
# Offres
# --------------------------------------------------------------------------
def page_offres():
    st.title("Offres d'emploi")

    with st.container(border=True):
        with st.form("recherche_offres", border=False):
            colonnes = st.columns([3, 3, 2])
            mot_cle = colonnes[0].text_input("Mot-clé")
            lieu = colonnes[1].text_input("Lieu")
            limite = colonnes[2].slider("Résultats", 5, 100, 20)
            st.form_submit_button("Rechercher", type="primary")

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
        st.info("Aucune offre ne correspond. Essayez un autre mot-clé ou élargissez le lieu.")
        return

    ok, cvs = api("GET", "/cvs/")
    choix_cv = {cv["filename"]: cv["id"] for cv in cvs} if ok else {}
    if ok and not choix_cv:
        st.info("Vous n'avez pas encore de CV : importez-en un pour le joindre à vos candidatures.")
        st.button("Importer un CV", key="offres_to_cv", on_click=aller, args=("Mes CV",))

    st.caption(f"{len(offres)} offre(s)")
    for offre in offres:
        titre = f"{offre['title']} — {offre['company']}"
        with st.expander(f"{titre} ({offre.get('location') or 'lieu non précisé'})"):
            infos = st.columns(2)
            if offre.get("contract_type"):
                infos[0].write(f"**Contrat** : {offre['contract_type']}")
            if offre.get("salary"):
                infos[1].write(f"**Salaire** : {offre['salary']}")
            if offre.get("required_skills"):
                st.write(f"**Compétences** : {offre['required_skills']}")
            if offre.get("url"):
                st.markdown(f"[Voir l'offre d'origine]({offre['url']})")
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
                if st.form_submit_button("Postuler", type="primary"):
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

    filtre = st.selectbox(
        "Filtrer par statut",
        ["Tous"] + STATUTS,
        format_func=lambda s: "Tous les statuts" if s == "Tous" else statut_label(s),
    )
    parametres = {"limit": 200}
    if filtre != "Tous":
        parametres["status"] = filtre

    ok, candidatures = api("GET", "/applications/", params=parametres)
    if not ok:
        st.error(candidatures)
        return
    if not candidatures:
        st.info("Aucune candidature ici pour l'instant.")
        st.button("Parcourir les offres", key="cand_to_offres", type="primary",
                  on_click=aller, args=("Offres",))
        return

    st.caption(f"{len(candidatures)} candidature(s)")
    for candidature in candidatures:
        cid = candidature["id"]
        offre = candidature.get("job") or {}
        pastille = STATUT_INFO.get(candidature["status"], ("", "", "", "⚪"))[3]
        entete = (
            f"{pastille} {offre.get('title', 'Offre supprimée')} "
            f"— {offre.get('company', '?')}"
        )
        with st.expander(entete):
            st.markdown(badge(candidature["status"]), unsafe_allow_html=True)
            dates = st.columns(2)
            dates[0].caption(f"Créée le {fmt_date(candidature.get('created_at'))}")
            if candidature.get("sent_at"):
                dates[1].caption(f"Envoyée le {fmt_date(candidature['sent_at'])}")

            if candidature.get("score") is not None:
                st.write(f"Score de correspondance : **{candidature['score']:.0f}/100**")
                st.progress(min(max(candidature["score"] / 100, 0.0), 1.0))
            if candidature.get("match_explanation"):
                if st.toggle("Voir le détail du score", key=f"x_{cid}"):
                    st.json(candidature["match_explanation"])

            modifiable = candidature["status"] == "A_ENVOYER"
            with st.form(f"lettre_{cid}"):
                lettre = st.text_area(
                    "Lettre de motivation",
                    value=candidature.get("cover_letter") or "",
                    height=200,
                    disabled=not modifiable,
                )
                if st.form_submit_button("Enregistrer la lettre", disabled=not modifiable):
                    if show(
                        api("PUT", f"/applications/{cid}", json={"cover_letter": lettre}),
                        "Lettre enregistrée. Elle doit être validée à nouveau.",
                    ):
                        st.rerun()

            if candidature["letter_validated"]:
                st.success("Lettre validée.")
            elif candidature.get("cover_letter"):
                st.warning("Lettre non validée : l'envoi est bloqué.")
                if st.button("Valider la lettre", key=f"v_{cid}", type="primary"):
                    if show(api("POST", f"/applications/{cid}/validate"), "Lettre validée."):
                        st.rerun()

            suivants = TRANSITIONS[candidature["status"]]
            colonne_statut, colonne_suppression = st.columns(2)
            with colonne_statut:
                if suivants:
                    nouveau = st.selectbox(
                        "Nouveau statut", suivants, key=f"s_{cid}", format_func=statut_label
                    )
                    if st.button("Changer le statut", key=f"b_{cid}"):
                        if show(
                            api("PATCH", f"/applications/{cid}/status", json={"status": nouveau}),
                            f"Statut changé en {statut_label(nouveau)}.",
                        ):
                            st.rerun()
                else:
                    st.caption("Statut final : aucune évolution possible.")
            with colonne_suppression:
                if st.session_state.get(f"confirm_{cid}"):
                    st.warning("Supprimer cette candidature ?")
                    oui, non = st.columns(2)
                    if oui.button("Oui, supprimer", key=f"dy_{cid}", type="primary"):
                        if show(api("DELETE", f"/applications/{cid}"), "Candidature supprimée."):
                            st.session_state.pop(f"confirm_{cid}", None)
                            st.rerun()
                    if non.button("Annuler", key=f"dn_{cid}"):
                        st.session_state.pop(f"confirm_{cid}", None)
                        st.rerun()
                elif st.button("Supprimer", key=f"d_{cid}"):
                    st.session_state[f"confirm_{cid}"] = True
                    st.rerun()

    st.subheader("Journal d'activité")
    ok, journal = api("GET", "/applications/activity/log", params={"limit": 20})
    if ok and journal:
        lignes = "".join(
            f'<div class="row"><span class="d">{esc(fmt_date(l.get("created_at")))}</span>'
            f'<span class="t"><b>{esc(l["action"])}</b> {esc(l.get("details") or "")}</span></div>'
            for l in journal
        )
        st.markdown(lignes, unsafe_allow_html=True)
    elif ok:
        st.caption("Aucune activité enregistrée.")


# --------------------------------------------------------------------------
# CV
# --------------------------------------------------------------------------
def page_cvs():
    st.title("Mes CV")

    with st.container(border=True):
        fichier = st.file_uploader(
            "Déposer un CV", type=["pdf", "docx"], help="PDF ou DOCX, 5 Mo maximum."
        )
        st.caption("Formats acceptés : PDF et DOCX, 5 Mo maximum.")
        if fichier and st.button("Importer ce CV", type="primary"):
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
        st.info("Aucun CV importé. Déposez votre premier CV ci-dessus.")
        return

    for cv in cvs:
        with st.expander(f"{cv['filename']} ({fmt_date(cv.get('uploaded_at'))})"):
            texte = cv.get("extracted_text") or ""
            st.caption(f"Texte extrait : {len(texte)} caractères.")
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
        libelle, value=json.dumps(valeur, ensure_ascii=False, indent=2), key=cle, height=260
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
        if st.button("Créer mon profil", type="primary"):
            if show(api("POST", "/profiles/", json={}), "Profil créé."):
                st.rerun()
        return
    if not ok:
        st.error(profil)
        return

    onglets = st.tabs(["Compétences et langues", "Expériences", "Formations", "Préférences"])
    with onglets[0]:
        gauche, droite = st.columns(2)
        competences = gauche.text_area(
            "Compétences (une par ligne)",
            value="\n".join(map(str, profil["competences"])),
            height=260,
        )
        langues = droite.text_area(
            "Langues (une par ligne)",
            value="\n".join(map(str, profil["langues"])),
            height=260,
        )
    with onglets[1]:
        experiences, erreur_exp = _zone_json("Expériences (JSON)", profil["experiences"], "exp")
    with onglets[2]:
        formations, erreur_for = _zone_json("Formations (JSON)", profil["formations"], "for")
    with onglets[3]:
        preferences, erreur_pre = _zone_json("Préférences (JSON)", profil["preferences"], "pre")

    if st.button("Enregistrer le profil", type="primary"):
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

    with st.container(border=True):
        st.subheader("Informations")
        st.write(f"**Email** : {utilisateur['email']}")
        st.write(f"**Inscrit le** : {fmt_date(utilisateur.get('date_inscription'))}")
        with st.form("nom", border=False):
            nom = st.text_input("Nom", value=utilisateur["nom"])
            if st.form_submit_button("Mettre à jour"):
                if show(api("PUT", "/users/me", json={"nom": nom}), "Nom mis à jour."):
                    st.rerun()

    with st.container(border=True):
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
            if st.button("Changer de formule", type="primary"):
                if show(
                    api("PUT", "/users/me/plan", json={"code": code}), "Formule changée."
                ):
                    st.rerun()
        else:
            st.error(plans)

    if not utilisateur["search_active"]:
        with st.container(border=True):
            st.subheader("Recherche arrêtée")
            st.write("Un entretien a été obtenu, la recherche est donc arrêtée.")
            if st.button("Reprendre la recherche", type="primary"):
                if show(api("POST", "/users/me/resume-search"), "Recherche reprise."):
                    st.rerun()

    with st.container(border=True):
        st.subheader("Supprimer mon compte")
        st.caption(
            "Suppression définitive du compte, des CV et des candidatures "
            "(droit à l'effacement, loi 09-08 et RGPD). Cette action est irréversible."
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
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)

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

    pages = {
        "Tableau de bord": page_tableau_de_bord,
        "Offres": page_offres,
        "Mes candidatures": page_candidatures,
        "Mes CV": page_cvs,
        "Mon profil": page_profil,
        "Mon compte": lambda: page_compte(utilisateur),
    }

    with st.sidebar:
        initiale = esc((utilisateur["nom"] or "?").strip()[:1].upper() or "?")
        st.markdown(
            f'<div class="who"><div class="avatar">{initiale}</div>'
            f'<div><div class="name">{esc(utilisateur["nom"])}</div>'
            f'<div class="muted">Formule {esc(utilisateur["formule"])}</div></div></div>',
            unsafe_allow_html=True,
        )
        if not utilisateur["search_active"]:
            st.warning("Recherche arrêtée")
        st.divider()
        choix = st.radio(
            "Navigation",
            list(pages),
            key="nav",
            format_func=lambda p: f"{PAGES_ICONES[p]}  {p}",
            label_visibility="collapsed",
        )
        st.divider()
        if st.button("Se déconnecter"):
            st.session_state.clear()
            st.rerun()
        if DEBUG_UI:
            st.caption(f"API : {API_URL}")

    pages[choix]()


if __name__ == "__main__":
    main()
