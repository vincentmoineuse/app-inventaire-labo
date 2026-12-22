"""Faux client Supabase en mémoire (tests uniquement) : mêmes appels chaînés, même limite de 1000 lignes."""
import copy

LIMITE = 1000


class Reponse:
    def __init__(self, data):
        self.data = data


class Requete:
    def __init__(self, client, table):
        self.c, self.t = client, table
        self.op, self.charge, self.filtres, self.tris = "select", None, [], []
        self.debut, self.fin, self.conflit = 0, None, None

    def select(self, colonnes="*", **_):
        self.op, self.colonnes = "select", colonnes
        return self

    def insert(self, charge):
        self.op, self.charge = "insert", charge
        return self

    def update(self, charge):
        self.op, self.charge = "update", charge
        return self

    def upsert(self, charge, on_conflict="id"):
        self.op, self.charge, self.conflit = "upsert", charge, on_conflict
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, k, v):
        self.filtres.append(lambda r: str(r.get(k)) == str(v))
        return self

    def in_(self, k, vs):
        self.filtres.append(lambda r: str(r.get(k)) in {str(v) for v in vs})
        return self

    def order(self, k, desc=False):
        self.tris.append((k, desc))
        return self

    def limit(self, n):
        self.fin = self.debut + n - 1
        return self

    def range(self, a, b):
        self.debut, self.fin = a, b
        return self

    def _ajouter(self, ligne):
        lignes = self.c.base.setdefault(self.t, [])
        ligne = {"id": max([r["id"] for r in lignes] + [0]) + 1, **copy.deepcopy(ligne)}
        lignes.append(ligne)
        return ligne

    def execute(self):
        self.c.journal.append((self.op, self.t))
        if self.c.pannes:
            erreur = self.c.pannes.pop(0)
            if erreur is not None:
                raise erreur
        lignes = self.c.base.setdefault(self.t, [])
        vus = [r for r in lignes if all(f(r) for f in self.filtres)]
        if self.op == "insert":
            charge = self.charge if isinstance(self.charge, list) else [self.charge]
            return Reponse([copy.deepcopy(self._ajouter(l)) for l in charge])
        if self.op == "upsert":
            deja = [r for r in lignes if r.get(self.conflit) == self.charge.get(self.conflit)]
            if deja:
                deja[0].update(copy.deepcopy(self.charge))
                return Reponse(deja)
            return Reponse([self._ajouter(self.charge)])
        if self.op == "update":
            for r in vus:
                r.update(copy.deepcopy(self.charge))
        if self.op == "delete":
            self.c.base[self.t] = [r for r in lignes if r not in vus]
        for k, desc in reversed(self.tris):
            vus.sort(key=lambda r: (r.get(k) is not None, r.get(k)), reverse=desc)
        if self.op == "select":
            fin = len(vus) if self.fin is None else self.fin + 1
            vus = vus[self.debut:fin][:LIMITE]
        return Reponse(copy.deepcopy(vus))


class FauxClient:
    def __init__(self, base=None):
        self.base, self.journal, self.pannes = base or {}, [], []

    def table(self, nom):
        return Requete(self, nom)
