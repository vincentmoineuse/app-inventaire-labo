"""Sauvegarde de la base Supabase de l'appli Inventaire Labo.

Écrit un fichier  labo_AAAA-MM-JJ_HHMM.zip  (une table = un fichier JSON, plus un manifest.json avec
le nombre de lignes de chaque table) dans le dossier de sauvegarde, vérifie le fichier après écriture,
puis supprime les sauvegardes les plus anciennes (30 gardées par défaut).

Les identifiants sont lus, dans cet ordre :
  1. les variables d'environnement SUPABASE_URL et SUPABASE_KEY ;
  2. le fichier .streamlit/secrets.toml du dossier de l'appli (clés supabase_url et supabase_key).
La clé est la clé « service_role », comme pour l'appli : elle ne quitte jamais cet ordinateur.

Utilisation (depuis le dossier de l'appli) :
    python outils/sauvegarde.py                      # base de données seulement (quelques Ko)
    python outils/sauvegarde.py --fichiers           # + photos et documents (téléchargement incrémental)
    python outils/sauvegarde.py --dossier D:/Sauvegardes --garder 60

Attention : --fichiers télécharge les photos et les PDF depuis Supabase Storage ; cela compte dans le
« cached egress » (quota de 5 Go par mois). La première fois, tout est téléchargé ; ensuite, seuls
les nouveaux fichiers le sont.
"""
import argparse
import json
import os
import sys
import zipfile
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
TABLES = ["articles", "sessions_inventaire", "pointages", "fds_synthese", "tps", "tp_materiel",
          "commandes", "commande_lignes", "filtres", "filtres_evenements",
          "dechets_enlevements", "dechets_lignes", "interventions"]
BUCKETS = ["photos", "documents"]
PAGE = 1000


def lire_identifiants():
    url, cle = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if url and cle:
        return url, cle
    fichier = RACINE / ".streamlit" / "secrets.toml"
    if fichier.exists():
        import tomllib
        with open(fichier, "rb") as f:
            s = {k.lower(): v for k, v in tomllib.load(f).items()}
        if s.get("supabase_url") and s.get("supabase_key"):
            return s["supabase_url"], s["supabase_key"]
    sys.exit("Identifiants Supabase introuvables : définis SUPABASE_URL et SUPABASE_KEY, ou renseigne "
             ".streamlit/secrets.toml (supabase_url et supabase_key).")


def lire_table(client, nom):
    """Toutes les lignes d'une table, par pages de 1000."""
    lignes, debut = [], 0
    while True:
        requete = client.table(nom).select("*")
        try:
            page = requete.order("id").range(debut, debut + PAGE - 1).execute().data
        except Exception:                      # table sans colonne « id »
            page = client.table(nom).select("*").range(debut, debut + PAGE - 1).execute().data
        lignes += page
        if len(page) < PAGE:
            return lignes
        debut += PAGE


def lister_fichiers(client, bucket, dossier=""):
    """Chemins de tous les fichiers d'un bucket (parcours récursif)."""
    chemins, offset = [], 0
    while True:
        page = client.storage.from_(bucket).list(dossier, {"limit": PAGE, "offset": offset})
        for e in page:
            chemin = f"{dossier}/{e['name']}" if dossier else e["name"]
            if e.get("id") is None and not e.get("metadata"):    # dossier
                chemins += lister_fichiers(client, bucket, chemin)
            else:
                chemins.append(chemin)
        if len(page) < PAGE:
            return chemins
        offset += PAGE


def sauvegarder_fichiers(client, dossier_sauvegarde):
    """Télécharge les fichiers des buckets absents de <dossier>/fichiers/<bucket>/ (incrémental)."""
    nouveaux, erreurs = 0, []
    for bucket in BUCKETS:
        try:
            chemins = lister_fichiers(client, bucket)
        except Exception as e:
            erreurs.append(f"bucket {bucket} : {e}")
            continue
        for chemin in chemins:
            cible = dossier_sauvegarde / "fichiers" / bucket / chemin
            if cible.exists():
                continue
            try:
                octets = client.storage.from_(bucket).download(chemin)
                cible.parent.mkdir(parents=True, exist_ok=True)
                cible.write_bytes(octets)
                nouveaux += 1
            except Exception as e:
                erreurs.append(f"{bucket}/{chemin} : {e}")
        print(f"  {bucket} : {len(chemins)} fichier(s) au total")
    return nouveaux, erreurs


def main():
    p = argparse.ArgumentParser(description="Sauvegarde de la base Supabase de l'appli Inventaire Labo.")
    p.add_argument("--dossier", default=str(Path.home() / "sauvegardes-labo"),
                   help="dossier de destination (par défaut : sauvegardes-labo dans le dossier personnel)")
    p.add_argument("--garder", type=int, default=30, help="nombre de sauvegardes conservées (défaut : 30)")
    p.add_argument("--fichiers", action="store_true", help="sauvegarder aussi les photos et documents")
    args = p.parse_args()

    from supabase import create_client
    url, cle = lire_identifiants()
    client = create_client(url, cle)

    dossier = Path(args.dossier).expanduser()
    dossier.mkdir(parents=True, exist_ok=True)
    horodatage = datetime.now().strftime("%Y-%m-%d_%H%M")
    chemin_zip = dossier / f"labo_{horodatage}.zip"

    donnees, erreurs = {}, []
    for nom in TABLES:
        try:
            donnees[nom] = lire_table(client, nom)
            print(f"  {nom} : {len(donnees[nom])} ligne(s)")
        except Exception as e:
            erreurs.append(f"table {nom} : {e}")
            print(f"  {nom} : ERREUR ({e})")

    manifest = {"date": datetime.now().isoformat(timespec="seconds"),
                "tables": {n: len(l) for n, l in donnees.items()}, "erreurs": erreurs}
    with zipfile.ZipFile(chemin_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, lignes in donnees.items():
            z.writestr(f"{nom}.json", json.dumps(lignes, ensure_ascii=False, indent=1, default=str))
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=1))

    # vérification : on relit le fichier et on recompte
    with zipfile.ZipFile(chemin_zip) as z:
        if z.testzip() is not None:
            erreurs.append("archive zip corrompue")
        for nom, lignes in donnees.items():
            if len(json.loads(z.read(f"{nom}.json"))) != len(lignes):
                erreurs.append(f"relecture de {nom} : nombre de lignes différent")

    if args.fichiers:
        print("Fichiers (photos, documents) :")
        nouveaux, err = sauvegarder_fichiers(client, dossier)
        erreurs += err
        print(f"  {nouveaux} nouveau(x) fichier(s) téléchargé(s)")

    # rotation (jamais après une sauvegarde incomplète : on garde alors toutes les anciennes)
    if not erreurs and args.garder > 0:
        for ancienne in sorted(dossier.glob("labo_*.zip"))[:-args.garder]:
            ancienne.unlink()

    total = sum(len(l) for l in donnees.values())
    print(f"{'OK' if not erreurs else 'TERMINÉ AVEC ERREURS'} : {chemin_zip} "
          f"({len(donnees)}/{len(TABLES)} tables, {total} lignes, {chemin_zip.stat().st_size // 1024} Ko)")
    for e in erreurs:
        print("  !", e)
    sys.exit(1 if erreurs else 0)


if __name__ == "__main__":
    main()
