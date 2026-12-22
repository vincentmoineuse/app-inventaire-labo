import pandas as pd
import streamlit as st

import database as db
from common import exiger_admin, verifier_config

verifier_config()
exiger_admin()

st.title("⚡ Saisie rapide")
st.caption("Complète ou corrige plusieurs articles à la fois, directement dans le tableau. "
           "Rien n'est enregistré avant le clic sur « Enregistrer ».")

message = st.session_state.pop("saisie_message", None)
if message:
    st.success(message)

CHIMIE = db.CATEGORIE_CHIMIE


def a_completer(a):
    """Produit chimique sans quantité, sans vraie unité ou sans emplacement ; autre article sans emplacement."""
    if a["categorie"] == CHIMIE:
        return not float(a["quantite"] or 0) or a["unite"] not in db.UNITES_CHIMIE or not a["armoire"]
    return not a["armoire"]


c1, c2, c3 = st.columns(3)
categorie = c1.selectbox("Catégorie", ["Toutes"] + db.CATEGORIES, index=1 + db.CATEGORIES.index(CHIMIE))
salle = c2.selectbox("Salle", ["Toutes"] + db.obtenir_salles())
recherche = c3.text_input("Rechercher (nom, n° CAS, armoire, notes)")
seulement = st.toggle("Seulement les articles à compléter", value=True,
                      help="Produits chimiques sans quantité, sans unité (L, kg, mL, g) ou sans armoire ; "
                           "autres articles sans armoire.")

tous = db.obtenir_articles(categorie=categorie, salle=salle, recherche=recherche or None)
restants = [a for a in tous if a_completer(a)]
if tous:
    st.progress(1 - len(restants) / len(tous), text=f"{len(tous) - len(restants)} complet(s) sur {len(tous)}")
articles = restants if seulement else tous
if not articles:
    st.success("Tout est complet dans cette sélection 👍" if tous else "Aucun article dans cette sélection.")
    st.stop()

CHAMPS = {"Quantité": "quantite", "Unité": "unite", "Salle": "salle", "Armoire": "armoire", "Péremption": "date_peremption"}
avant = pd.DataFrame([{
    "Article": a["nom"], "Quantité": float(a["quantite"] or 0), "Unité": a["unite"] or "",
    "Salle": a["salle"] or "", "Armoire": a["armoire"] or "",
    "Péremption": db._en_date(a["date_peremption"]),
} for a in articles], index=[a["id"] for a in articles])
avant["Péremption"] = pd.to_datetime(avant["Péremption"])
unites = list(dict.fromkeys(db.UNITES_CHIMIE + ["unité(s)"] + sorted({a["unite"] for a in articles if a["unite"]})))

# La clé change avec la sélection et après chaque enregistrement : une saisie en cours ne peut jamais
# glisser sur un autre article.
version = st.session_state.setdefault("saisie_version", 0)
cle = f"saisie_{version}_{hash(tuple(avant.index))}"
apres = st.data_editor(
    avant, key=cle, hide_index=True, width="stretch", num_rows="fixed", disabled=["Article"],
    height=min(640, 38 * (len(avant) + 1)),
    column_config={
        "Article": st.column_config.TextColumn(width="medium"),
        "Quantité": st.column_config.NumberColumn(min_value=0.0, format="%g", required=True),
        "Unité": st.column_config.SelectboxColumn(options=unites, required=True),
        "Péremption": st.column_config.DateColumn(format="DD/MM/YYYY"),
    })


def _valeur(colonne, v):
    if colonne == "Péremption":
        return None if pd.isna(v) else pd.Timestamp(v).date().isoformat()
    if colonne == "Quantité":
        return 0.0 if pd.isna(v) else float(v)
    return " ".join(str(v or "").split())


changements = {}
for i in avant.index:
    champs = {champ: _valeur(col, apres.at[i, col]) for col, champ in CHAMPS.items()
              if _valeur(col, apres.at[i, col]) != _valeur(col, avant.at[i, col])}
    if champs:
        changements[int(i)] = champs

if st.button(f"💾 Enregistrer ({len(changements)} article(s) modifié(s))", type="primary", disabled=not changements):
    n = db.modifier_articles_en_serie(changements)
    st.session_state["saisie_version"] = version + 1
    st.session_state["saisie_message"] = f"✅ {n} article(s) mis à jour."
    st.rerun()
if changements:
    st.caption("⚠️ Enregistre avant de changer de filtre ou de page : sinon les modifications en cours sont perdues.")
