import sys
from pathlib import Path

import pytest
import streamlit as st

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE), str(RACINE / "tests")]

import database as db  # noqa: E402
from faux_supabase import FauxClient  # noqa: E402


def article(i, nom, categorie="Optique", **k):
    return {"id": i, "nom": nom, "categorie": categorie, "quantite": 1, "unite": "unité(s)", "salle": "Salle A",
            "armoire": "", "photo_path": None, "numero_cas": None, "pictogrammes": None, "date_peremption": None,
            "notes": None, "actif": True, "fds_path": None, "notice_path": None,
            "date_ajout": "2026-01-01T00:00:00+00:00", "date_dernier_inventaire": None, **k}


@pytest.fixture
def client(monkeypatch):
    c = FauxClient({
        "articles": [
            article(1, "Lentille +5 δ"),
            article(2, "Éthanol 95 %", "Produits chimiques", quantite=0, numero_cas="64-17-5",
                    salle="Réserve de chimie ", pictogrammes="GHS02 - Inflammable",
                    date_peremption="2027-01-05", fds_path="https://exemple.invalid/fds.pdf"),
            article(3, "Tuyau", "Mécanique des fluides", quantite=1.5, unite="m"),
            article(4, "Objet mystère", "Catégorie disparue"),
        ],
        "tps": [{"id": 1, "titre": "TP optique", "actif": True, "postes": 8, "version": 1, "fiche": {},
                 "theme": "Optique", "discipline": "Physique", "niveau": "2de"}],
        "tp_materiel": [{"id": 1, "tp_id": 1, "article_id": 1, "libelle": None, "quantite": 1,
                         "unite": "unité(s)", "caracteristiques": None, "emplacement": "poste"}],
        "commandes": [{"id": 1, "titre": "Commande A", "statut": "À commander", "actif": True}],
        "commande_lignes": [{"id": 1, "commande_id": 1, "article_id": 1, "designation": "Lentille +5 δ",
                             "quantite": 4, "unite": "unité(s)", "prix_unitaire": 10, "recu": False}],
        "filtres": [{"id": 1, "appareil": "Hotte A", "actif": True, "periodicite_mois": 12, "ordre": 1,
                     "date_pose": "2026-03-01", "dernier_test_date": "2026-04-01",
                     "dernier_test_resultat": "Conforme"}],
        "filtres_evenements": [
            {"id": 1, "filtre_id": 1, "type_evt": "Remplacement", "date_evt": "2026-03-01", "resultat": None},
            {"id": 2, "filtre_id": 1, "type_evt": "Test de saturation", "date_evt": "2026-04-01",
             "resultat": "Conforme"}],
        "dechets_enlevements": [{"id": 1, "intitule": "Enlèvement", "statut": "Ouvert", "actif": True,
                                 "date_ouverture": "2026-12-01", "date_prevue": None}],
        "dechets_lignes": [{"id": 1, "enlevement_id": 1, "categorie": "Acides", "designation": "HCl usagé",
                            "date_ajout": "2026-12-01", "nb_contenants": 1, "quantite": 2, "unite": "L"}],
        "interventions": [{"id": 1, "titre": "Néon", "statut": "À demander", "actif": True,
                           "priorite": "Normale", "date_signalement": "2026-12-01"}],
        "sessions_inventaire": [{"id": 1, "date_debut": "2026-12-01T12:00:00+00:00", "date_fin": None, "notes": None}],
        "pointages": [],
        "fds_synthese": [{"id": 1, "article_id": 2, "nom_affichage": "Éthanol", "statut": "valide", "pictos": ["GHS02"],
                          "mention": "DANGER", "mentions_h": [{"code": "H225", "texte": "Liquide et vapeurs très inflammables."}],
                          "mentions_p": [{"code": "P304+P340+P310", "texte": "Texte propre à la FDS."}],
                          "epi": ["Gants"], "premiers_secours": [], "fds_date": None}],
    })
    st.cache_data.clear()
    st.cache_resource.clear()
    monkeypatch.setattr(db, "_get_client", lambda: c)
    if hasattr(db, "_PAUSE_REPRISE"):
        monkeypatch.setattr(db, "_PAUSE_REPRISE", 0)
    monkeypatch.setitem(st.session_state, "role", "admin")
    yield c
    st.cache_data.clear()
