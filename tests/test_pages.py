"""Chaque page s'ouvre sans erreur, pour les deux profils."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

RACINE = Path(__file__).resolve().parent.parent
COMMUNES = ["accueil", "consultation", "tp", "commandes", "documents", "fiches_fds"]
ADMIN = ["ajouter_article", "saisie_rapide", "session_inventaire", "filtres", "dechets", "interventions", "donnees_export"]
LECTURE = ["filtres_lecture", "interventions_lecture", "dechets_lecture"]


def ouvrir(page, role):
    at = AppTest.from_file(str(RACINE / "pages" / f"{page}.py"), default_timeout=60)
    at.session_state["role"] = role
    return at.run()


@pytest.mark.parametrize("page,role", [(p, "admin") for p in COMMUNES + ADMIN] + [(p, "lecture") for p in COMMUNES + LECTURE])
def test_page_sans_erreur(client, page, role):
    at = ouvrir(page, role)
    assert not at.exception, at.exception
    assert at.title


@pytest.mark.parametrize("page", ADMIN)
def test_page_admin_refusee_en_consultation(client, page):
    at = ouvrir(page, "lecture")
    assert not at.exception and "réservée" in at.error[0].value and not at.button


@pytest.mark.parametrize("identifiant", [1, 2, 3, 4])
def test_ouverture_formulaire_modification(client, identifiant):
    at = ouvrir("consultation", "admin")
    at.button(key=f"edit_{identifiant}").click().run()
    assert not at.exception, at.exception


def test_modifier_un_article_ne_perd_pas_les_decimales(client):
    at = ouvrir("consultation", "admin")
    at.button(key="edit_3").click().run()
    next(b for b in at.button if "Enregistrer" in b.label).click().run()
    assert not at.exception
    assert client.base["articles"][2]["quantite"] == 1.5


def test_fiche_fds_conserve_les_codes_p_combines(client):
    at = ouvrir("fiches_fds", "admin")
    next(b for b in at.button if "brouillon" in b.label).click().run()
    assert not at.exception, at.exception
    assert client.base["fds_synthese"][0]["mentions_p"] == [{"code": "P304+P340+P310", "texte": "Texte propre à la FDS."}]


def test_fiche_fds_ne_telecharge_pas_le_pdf_sans_demande(client, monkeypatch):
    import extraire_fds
    appels = []
    monkeypatch.setattr(extraire_fds, "texte_pdf", lambda s: appels.append(s) or "texte")
    at = ouvrir("fiches_fds", "admin")
    assert not at.exception and appels == []
    at.toggle[0].set_value(True).run()
    assert not at.exception and len(appels) == 1


def test_ajout_article_garde_la_saisie_en_cas_d_oubli(client):
    at = ouvrir("ajouter_article", "admin")
    at.text_input[0].set_value("Oscilloscope")
    next(b for b in at.button if "Ajouter" in b.label).click().run()
    assert at.error and at.text_input[0].value == "Oscilloscope"


def test_commande_recue_sans_reception_propose_encore_le_stock(client):
    client.base["commandes"][0]["statut"] = "Reçue"
    at = ouvrir("commandes", "admin")
    at.selectbox[0].set_value("Reçue").run()
    assert any("ajouter au stock" in b.label for b in at.button)


def test_application_complete(client):
    at = AppTest.from_file(str(RACINE / "app.py"), default_timeout=60)
    at.session_state["role"] = "admin"
    assert not at.run().exception


def test_application_base_injoignable(client):
    from test_donnees import panne
    client.pannes = [panne()] * 50
    at = AppTest.from_file(str(RACINE / "app.py"), default_timeout=60)
    at.session_state["role"] = "admin"
    at.run()
    assert not at.exception
    assert any("momentanément" in e.value for e in at.error)


def test_pdf_fds_charge_ne_recouvre_pas_les_urgences():
    from clp_textes import H_TEXTES, P_TEXTES
    from fds_synth import FICHE_DEMO, _dessiner, generer_pdf
    lourde = dict(FICHE_DEMO, nom="Un nom de produit chimique vraiment très long, solution concentrée", h=list(H_TEXTES)[:16],
                  p=list(P_TEXTES)[:16], pictos=[f"GHS0{i}" for i in range(1, 10)])
    for f in (FICHE_DEMO, lourde):
        assert not _dessiner(f, 1)[1] and _dessiner(f, 0.6)[1]
        assert generer_pdf(f).startswith(b"%PDF")


def test_accueil_ligne_total(client):
    client.base["articles"][1].update(quantite=2.5, unite="L")      # non additionnable avec des pièces
    at = ouvrir("accueil", "lecture")
    assert not at.exception
    t = at.dataframe[0].value
    assert list(t.iloc[-1]) == ["TOTAL", 4, 3.5]
    assert t["Nombre d'articles"][:-1].sum() == 4 and t["Quantité totale"][:-1].sum() == 3.5
    assert any("1 article(s) mesuré(s)" in c.value for c in at.caption)
