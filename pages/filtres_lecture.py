import streamlit as st
import database as db
from common import verifier_config

verifier_config()

st.title("🌀 Filtres des hottes")
st.caption("État des filtres des hottes et armoires filtrantes du laboratoire (consultation).")

filtres = db.filtres_lecture()
if filtres is None:
    st.info("Cette information n'est pas encore disponible.")
    st.stop()
if not filtres:
    st.info("Aucun appareil suivi pour le moment.")
    st.stop()

LIBELLES = {"ok": "🟢 À jour", "bientot": "🟠 Remplacement prévu prochainement",
            "a_remplacer": "🔴 Remplacement à prévoir", "inconnu": "⚪ Information non renseignée"}

nb_ok = sum(1 for f in filtres if f["niveau"] == "ok")
if nb_ok == len(filtres):
    st.success("Tous les filtres sont à jour 👍")
else:
    st.warning(f"{len(filtres) - nb_ok} appareil(s) sur {len(filtres)} : remplacement à prévoir ou information manquante.")

for f in filtres:
    with st.container(border=True):
        c1, c2 = st.columns([3, 2])
        c1.markdown(f"**{f['appareil']}**" + (f"  \n{f['type_appareil']}" if f["type_appareil"] else ""))
        c2.markdown(LIBELLES[f["niveau"]]
                    + (f"  \nÉchéance : {f['echeance']:%d/%m/%Y}" if f["echeance"] else ""))
