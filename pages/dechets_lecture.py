import streamlit as st
import database as db
from common import verifier_config

verifier_config()

st.title("♻️ Déchets en attente d'enlèvement")
st.caption("Déchets du laboratoire entreposés avant le prochain passage du prestataire (consultation).")

enlevements = db.dechets_lecture()
if enlevements is None:
    st.info("Cette information n'est pas encore disponible.")
    st.stop()
if not enlevements:
    st.success("Aucun déchet en attente d'enlèvement 👍")
    st.stop()

for e in enlevements:
    with st.container(border=True):
        st.subheader(e["intitule"])
        st.caption(f"Enlèvement prévu le {e['date_prevue']:%d/%m/%Y}" if e["date_prevue"] else "Date d'enlèvement non fixée")
        if not e["lignes"]:
            st.write("Aucun déchet enregistré pour le moment.")
        for l in e["lignes"]:
            details = " · ".join(x for x in (l["etat_physique"], l["contenant"]) if x)
            quantite = f"{db.formater_quantite(l['quantite'])} {l['unite']}".strip() if l["quantite"] not in (None, "") else ""
            st.markdown(f"- **{l['designation']}**" + (f" — {quantite}" if quantite else "") + (f"  \n  {details}" if details else ""))
