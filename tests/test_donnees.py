from datetime import date

import pytest
from postgrest.exceptions import APIError

import database as db


def panne(code="526"):
    return APIError({"message": f"Request failed with status {code}", "code": code, "hint": None, "details": "<!DOCTYPE html>"})


def test_lecture_au_dela_de_1000_lignes(client):
    client.base["pointages"] = [{"id": i, "session_id": 1, "article_id": i} for i in range(1, 2502)]
    assert len(db.articles_pointes_session(1)) == 2501


def test_coupure_passagere_reprise(client):
    client.pannes = [panne()]
    assert len(db.obtenir_articles()) == 4


def test_coupure_durable_message_clair(client):
    client.pannes = [panne()] * 20
    with pytest.raises(db.BaseInjoignable) as e:
        db.obtenir_filtres()
    assert "DOCTYPE" not in str(e.value)


def test_table_absente_reste_distincte(client):
    client.pannes = [APIError({"code": "PGRST205", "message": "Could not find the table", "hint": None, "details": None})]
    with pytest.raises(db.TablesFiltresManquantes):
        db.obtenir_filtres()


def test_ecriture_jamais_rejouee(client):
    client.pannes = [panne()]
    with pytest.raises(db.BaseInjoignable):
        db.creer_commande("Une seule fois")
    assert client.journal.count(("insert", "commandes")) == 1


def test_recherche_sans_accents_et_cas(client):
    assert [a["id"] for a in db.obtenir_articles(recherche="ethanol")] == [2]
    assert [a["id"] for a in db.obtenir_articles(recherche="64-17-5")] == [2]


def test_salles_sans_espace_parasite(client):
    assert db.obtenir_salles() == ["Réserve de chimie", "Salle A"]
    assert len(db.obtenir_articles(salle="Réserve de chimie")) == 1


def test_remplacement_ancien_ne_recule_pas_la_pose(client):
    assert db.enregistrer_remplacement(1, date(2025, 1, 6)) is False
    f = client.base["filtres"][0]
    assert (f["date_pose"], f["dernier_test_resultat"]) == ("2026-03-01", "Conforme")
    assert len(client.base["filtres_evenements"]) == 3


def test_remplacement_recent_met_a_jour(client):
    assert db.enregistrer_remplacement(1, date(2026, 12, 1)) is True
    f = client.base["filtres"][0]
    assert (f["date_pose"], f["dernier_test_date"]) == ("2026-12-01", None)


def test_test_ancien_ne_remplace_pas_le_dernier(client):
    assert db.enregistrer_test_saturation(1, date(2026, 3, 15), "Saturé") is False
    assert client.base["filtres"][0]["dernier_test_resultat"] == "Conforme"


def test_suppression_remplacement_puis_test(client):
    db.enregistrer_remplacement(1, date(2026, 12, 1))
    db.supprimer_evenement_filtre(3)
    f = client.base["filtres"][0]
    assert (f["date_pose"], f["dernier_test_date"]) == ("2026-03-01", "2026-04-01")
    db.supprimer_evenement_filtre(2)
    assert client.base["filtres"][0]["dernier_test_date"] is None
    db.supprimer_evenement_filtre(1)
    assert client.base["filtres"][0]["date_pose"] is None


def test_import_tp_garde_le_materiel_si_echec(client):
    ligne = {"article_id": None, "libelle": "X", "quantite": 1, "unite": "", "caracteristiques": None, "emplacement": "poste"}
    client.pannes = [None, None, panne()]      # échec pendant l'ajout du nouveau matériel
    with pytest.raises(Exception):
        db.importer_fiche_tp({"titre": "TP optique"}, {}, [ligne], remplacer_id=1)
    client.pannes = []
    assert [m["id"] for m in client.base["tp_materiel"]] == [1]
    db.importer_fiche_tp({"titre": "TP optique"}, {}, [ligne], remplacer_id=1)
    assert [m["libelle"] for m in client.base["tp_materiel"]] == ["X"]


def test_reception_ajoute_une_seule_fois(client):
    db.receptionner_commande(1)
    db.receptionner_commande(1)
    assert client.base["articles"][0]["quantite"] == 5


def test_saisie_rapide_n_ecrit_que_les_changements(client):
    n = db.modifier_articles_en_serie({2: {"quantite": 2.5, "unite": "L", "armoire": "Solvants"}})
    assert n == 1 and client.journal.count(("update", "articles")) == 1
    assert client.base["articles"][1]["unite"] == "L"


@pytest.mark.parametrize("role", ["lecture", None])
def test_consultation_ne_peut_rien_ecrire(client, role):
    import streamlit as st
    st.session_state["role"] = role
    for f, args in [(db.modifier_article, (1,)), (db.supprimer_article, (1,)), (db.supprimer_evenement_filtre, (1,)),
                    (db.modifier_articles_en_serie, ({1: {"nom": "x"}},)), (db.creer_commande, ("x",))]:
        with pytest.raises(PermissionError):
            f(*args)


def test_date_heure_paris(client):
    assert db.date_heure_fr("2026-12-01T12:00:00+00:00") == "01/12/2026 13:00"
    assert db.date_heure_fr("2026-07-01T12:00:00+00:00") == "01/07/2026 14:00"
