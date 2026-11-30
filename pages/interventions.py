import streamlit as st
import pandas as pd
from datetime import date
import database as db
from common import verifier_config, exiger_admin

verifier_config()
exiger_admin()

st.title("🛠️ Interventions")
st.caption("Les problèmes logistiques à faire traiter par l'équipe d'ouvriers : plomberie, électricité, néons, "
           "rideaux, serrures… On les note au fil de l'eau, on les transmet, on suit leur avancement.")

ICONES_STATUT = {"À demander": "⚪", "Demandée": "🟡", "En cours": "🟠", "Terminée": "✅"}
ICONES_PRIO = {"Urgente (sécurité)": "🔴", "Normale": "🟢", "Peut attendre": "⚪"}


def _fr(d):
    d = db._en_date(d)
    return d.strftime("%d/%m/%Y") if d else "—"


try:
    interventions = db.obtenir_interventions()
except db.TableInterventionsManquante:
    st.error("La table `interventions` n'existe pas encore dans Supabase. Exécute le script SQL de la section "
             "**6 quinquies** de **SETUP.md** dans le *SQL Editor* de Supabase, puis recharge cette page.")
    st.stop()

message = st.session_state.pop("interventions_message", None)
if message:
    st.success(message)

ouvertes = [i for i in interventions if i["statut"] in db.STATUTS_INTERVENTION_OUVERTS]
par_id = {i["id"]: i for i in interventions}

m1, m2, m3, m4 = st.columns(4)
m1.metric("⚪ À demander", sum(1 for i in ouvertes if i["statut"] == "À demander"))
m2.metric("🟡 Demandées", sum(1 for i in ouvertes if i["statut"] == "Demandée"))
m3.metric("🟠 En cours", sum(1 for i in ouvertes if i["statut"] == "En cours"))
m4.metric("🔴 Urgentes ouvertes", sum(1 for i in ouvertes if i.get("priorite") == db.PRIORITES_INTERVENTION[0]))

# ---------- Liste ----------
st.subheader("📋 Liste")
f1, f2, f3 = st.columns([2, 2, 2])
statuts_choisis = f1.multiselect("Statut", db.STATUTS_INTERVENTION, default=list(db.STATUTS_INTERVENTION_OUVERTS))
cats_choisies = f2.multiselect("Catégorie", db.CATEGORIES_INTERVENTION)
recherche = f3.text_input("Lieu ou mot-clé", placeholder="ex. salle 105, évier…").strip().lower()

visibles = [i for i in interventions
            if i["statut"] in statuts_choisis
            and (not cats_choisies or i.get("categorie") in cats_choisies)
            and (not recherche or recherche in " ".join(str(i.get(k) or "") for k in
                                                         ("titre", "lieu", "description", "notes")).lower())]

if visibles:
    df = pd.DataFrame([{
        "N°": i["id"],
        "Priorité": f"{ICONES_PRIO.get(i.get('priorite'), '')} {i.get('priorite') or ''}".strip(),
        "Statut": f"{ICONES_STATUT.get(i['statut'], '')} {i['statut']}",
        "Problème": i["titre"],
        "Lieu": i.get("lieu") or "",
        "Catégorie": i.get("categorie") or "",
        "Signalé le": _fr(i.get("date_signalement")),
        "Demandé le": _fr(i.get("date_demande")),
        "Attente (j)": i["jours_attente"] if i["jours_attente"] is not None else None,
        "Réalisé le": _fr(i.get("date_realisation")),
        "Réf. demande": i.get("reference_demande") or "",
        "Détails": i.get("description") or "",
        "Notes": i.get("notes") or "",
    } for i in visibles])
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={"Problème": st.column_config.TextColumn(width="large"),
                                "Détails": st.column_config.TextColumn(width="large"),
                                "N°": st.column_config.NumberColumn(width="small"),
                                "Attente (j)": st.column_config.NumberColumn(width="small")})
    st.download_button("⬇️ Exporter cette liste (CSV)", df.to_csv(index=False, sep=";").encode("utf-8-sig"),
                       f"interventions_{date.today():%Y-%m-%d}.csv", "text/csv")
else:
    st.info("Aucune intervention ne correspond à ces filtres." if interventions
            else "Aucune intervention enregistrée pour le moment. Ajoute la première dans l'onglet ➕ Signaler.")

# ---------- Liste à transmettre ----------
a_demander = [i for i in ouvertes if i["statut"] == "À demander"]
if a_demander and st.toggle(f"📨 Préparer la demande à transmettre à l'équipe ({len(a_demander)} intervention(s) à demander)",
                            key="toggle_transmettre"):
    par_lieu = {}
    for i in a_demander:
        par_lieu.setdefault(i.get("lieu") or "Lieu non précisé", []).append(i)
    lignes = [f"Demande d'intervention — Laboratoire de Sciences Physiques et de SVT, lycée du Hainaut — "
              f"{date.today():%d/%m/%Y}", ""]
    for lieu in sorted(par_lieu):
        lignes.append(lieu)
        for i in par_lieu[lieu]:
            urgent = " [URGENT]" if i.get("priorite") == db.PRIORITES_INTERVENTION[0] else ""
            detail = f" — {i['description']}" if i.get("description") else ""
            lignes.append(f"  - {i['titre']} ({i.get('categorie') or 'autre'}){urgent}{detail}")
        lignes.append("")
    st.caption("Texte prêt à copier (icône en haut à droite du cadre) pour un mail ou un formulaire. "
               "Une fois la demande envoyée, passe les interventions en « Demandée » dans l'onglet 🔄 Faire avancer.")
    st.code("\n".join(lignes).strip(), language=None)

st.divider()

# ---------- Actions ----------
onglet_signaler, onglet_avancer, onglet_modifier = st.tabs(["➕ Signaler", "🔄 Faire avancer", "✏️ Modifier / supprimer"])


def _libelle(i):
    return (f"{ICONES_STATUT.get(i['statut'], '')} n°{i['id']} — {i['titre']}"
            + (f" ({i['lieu']})" if i.get("lieu") else "") + f" — {i['statut']}")


with onglet_signaler:
    with st.form("f_signaler", clear_on_submit=True):
        titre = st.text_input("Problème *", placeholder="ex. Néon qui clignote au-dessus du bureau du technicien")
        c1, c2 = st.columns(2)
        lieu = c1.text_input("Lieu", placeholder="ex. Salle 105, réserve de chimie, couloir…")
        categorie = c2.selectbox("Catégorie", db.CATEGORIES_INTERVENTION)
        priorite = st.radio("Priorité", db.PRIORITES_INTERVENTION, index=1, horizontal=True,
                            help="« Urgente » : risque pour la sécurité (fuite, prise endommagée, vitre brisée…).")
        description = st.text_area("Détails utiles à l'équipe (facultatif)",
                                   placeholder="Ce qui ne va pas, depuis quand, accès, matériel à prévoir…")
        if st.form_submit_button("➕ Ajouter à la liste", type="primary"):
            if not titre.strip():
                st.error("Décris brièvement le problème.")
            else:
                db.creer_intervention(titre.strip(), lieu=lieu.strip() or None, categorie=categorie,
                                      priorite=priorite, description=description.strip() or None)
                st.session_state["interventions_message"] = f"« {titre.strip()} » ajouté à la liste (statut : à demander)."
                st.rerun()

with onglet_avancer:
    if ouvertes:
        choix = st.selectbox("Intervention", [i["id"] for i in ouvertes], key="av_choix",
                             format_func=lambda i: _libelle(par_id[i]))
        iv = par_id[choix]
        st.caption(f"Signalée le {_fr(iv.get('date_signalement'))}"
                   + (f" · demandée le {_fr(iv.get('date_demande'))}" if iv.get("date_demande") else "")
                   + (f" · {iv['jours_attente']} j d'attente" if iv["jours_attente"] is not None else ""))
        suivant = {"À demander": "Demandée", "Demandée": "En cours", "En cours": "Terminée"}[iv["statut"]]
        with st.form(f"f_avancer_{choix}"):
            nouveau = st.radio("Nouveau statut", db.STATUTS_INTERVENTION, horizontal=True,
                               index=db.STATUTS_INTERVENTION.index(suivant))
            c1, c2 = st.columns(2)
            quand = c1.date_input("Date (envoi de la demande ou réalisation)", value=date.today(),
                                  max_value=date.today(), format="DD/MM/YYYY")
            ref = c2.text_input("Référence de la demande (n° de ticket, de bon…)", value=iv.get("reference_demande") or "")
            if st.form_submit_button("🔄 Enregistrer", type="primary"):
                db.changer_statut_intervention(iv["id"], nouveau, date_evt=quand, reference=ref.strip() or None)
                st.session_state["interventions_message"] = f"n°{iv['id']} « {iv['titre']} » : {nouveau.lower()}."
                st.rerun()
    else:
        st.success("Aucune intervention en attente 👍")

with onglet_modifier:
    if interventions:
        choix = st.selectbox("Intervention", [i["id"] for i in interventions], key="mod_choix",
                             format_func=lambda i: _libelle(par_id[i]))
        iv = par_id[choix]
        with st.form(f"f_modifier_{choix}"):
            titre = st.text_input("Problème *", value=iv["titre"])
            c1, c2 = st.columns(2)
            lieu = c1.text_input("Lieu", value=iv.get("lieu") or "")
            cats = db.CATEGORIES_INTERVENTION
            categorie = c2.selectbox("Catégorie", cats, index=cats.index(iv["categorie"]) if iv.get("categorie") in cats else len(cats) - 1)
            prios = db.PRIORITES_INTERVENTION
            priorite = st.radio("Priorité", prios, horizontal=True,
                                index=prios.index(iv["priorite"]) if iv.get("priorite") in prios else 1)
            description = st.text_area("Détails", value=iv.get("description") or "")
            notes = st.text_area("Notes (suivi, échanges avec l'équipe…)", value=iv.get("notes") or "")
            if st.form_submit_button("💾 Enregistrer les modifications", type="primary"):
                if not titre.strip():
                    st.error("Le problème doit être décrit.")
                else:
                    db.modifier_intervention(iv["id"], titre=titre.strip(), lieu=lieu.strip() or None,
                                             categorie=categorie, priorite=priorite,
                                             description=description.strip() or None, notes=notes.strip() or None)
                    st.session_state["interventions_message"] = f"n°{iv['id']} mis à jour."
                    st.rerun()
        if st.toggle("🗑️ Supprimer cette intervention (saisie par erreur)", key=f"tog_sup_{choix}"):
            st.caption("Elle disparaît de la liste ; sa ligne reste dans la base Supabase.")
            if st.checkbox("Je confirme la suppression", key=f"conf_sup_{choix}"):
                if st.button("Supprimer", key=f"sup_{choix}"):
                    db.supprimer_intervention(iv["id"])
                    st.session_state["interventions_message"] = f"n°{iv['id']} supprimé de la liste."
                    st.rerun()
    else:
        st.info("Rien à modifier pour le moment.")
