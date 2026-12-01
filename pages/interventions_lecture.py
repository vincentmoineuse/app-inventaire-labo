import streamlit as st
import database as db
from common import verifier_config

verifier_config()

st.title("🛠️ Travaux en attente")
st.caption("Problèmes signalés à l'équipe d'ouvriers et pas encore réglés (consultation).")

travaux = db.interventions_lecture()
if travaux is None:
    st.info("Cette information n'est pas encore disponible.")
    st.stop()
if not travaux:
    st.success("Aucun travail en attente 👍")
    st.stop()

ETAPES = {"signale": "⚪ Signalé", "demande": "🟡 Demandé à l'équipe", "en_cours": "🟠 En cours"}
st.metric("Travaux en attente", len(travaux))

for t in travaux:
    with st.container(border=True):
        c1, c2 = st.columns([3, 2])
        c1.markdown(("🔴 " if t["urgente"] else "") + f"**{t['titre']}**"
                    + (f"  \n📍 {t['lieu']}" if t["lieu"] else "")
                    + (f" · {t['categorie']}" if t["categorie"] else ""))
        c2.markdown(ETAPES[t["avancement"]]
                    + (f"  \nSignalé le {t['date_signalement']:%d/%m/%Y}" if t["date_signalement"] else ""))
