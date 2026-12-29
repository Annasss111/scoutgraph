"""Reconnaissance des noms dans la question : joueurs, clubs, championnats, pays, saisons.

Le modèle ne voit que des paramètres ($joueur1, $club1…) : les identifiants exacts viennent d'ici, pas de lui.
"""
import re
from collections import defaultdict

from rapidfuzz import fuzz, process
from unidecode import unidecode

# Mots à ignorer dans un nom de club (« FC », « Olympique »…), puis mots facultatifs si le reste est assez précis
GENERIQUES = set("fc cf ac as sc ss ssc us uc afc acf ogc rc rcd sd ud ca cd aj ea sm gfc losc estac fco hsc associazione sportiva "
                 "societa s p a calcio club football foot de del olympique stade alsace sporting gijon".split()) - {"sporting", "gijon"}
FACULTATIFS = {"city", "town", "united", "hotspur", "albion", "wanderers", "athletic"}
SURNOMS_CLUBS = {
    "psg": 583, "paris": 583, "paris sg": 583, "om": 244, "ol": 1041, "asse": 618, "saint etienne": 618, "st etienne": 618,
    "losc": 1082, "asm": 162, "bordeaux": 40, "rennes": 273, "brest": 3911, "strasbourg": 667, "sochaux": 750, "evian": 14171,
    "barca": 131, "barcelone": 131, "fc barcelone": 131, "real": 418, "atletico": 13, "atletico madrid": 13, "seville": 368,
    "fc seville": 368, "valence": 1049, "betis": 150, "bilbao": 621, "la corogne": 897, "malaga": 1084, "grenade": 16795,
    "majorque": 237, "alaves": 1108, "vallecano": 367, "valladolid": 366, "espanyol": 714, "celta": 940,
    "man u": 985, "man utd": 985, "man united": 985, "man city": 281, "spurs": 148, "gunners": 11, "blues": 631, "reds": 31,
    "wolves": 543, "qpr": 1039, "west brom": 984, "brighton": 1237, "newcastle": 762, "west ham": 379, "leeds": 399,
    "juve": 506, "juventus turin": 506, "inter": 46, "inter milan": 46, "milan ac": 5, "naples": 6195, "rome": 12, "as rome": 12,
    "as roma": 12, "lazio": 398, "lazio rome": 398, "fiorentina": 430, "florence": 430, "genes": 252, "bologne": 1025,
    "bologna": 1025, "verone": 276, "hellas": 276, "palerme": 458, "parme": 130, "torino": 416, "chievo": 862, "atalanta": 800,
    "bergame": 800, "sampdoria": 1038, "venise": 607, "benevent": 4171, "crotone": 4083, "pescara": 2921,
}
SURNOMS_JOUEURS = {"cr7": "cristiano ronaldo", "javier hernandez": "chicharito", "ibra": "zlatan ibrahimovic",
                   "kun aguero": "sergio aguero", "kdb": "kevin de bruyne", "leo messi": "lionel messi"}
CHAMPIONNATS = {
    "FR1": ["ligue 1", "championnat francais", "championnat de france"],
    "GB1": ["premier league", "championnat anglais", "championnat d angleterre"],
    "ES1": ["la liga", "liga", "championnat espagnol", "championnat d espagne"],
    "IT1": ["serie a", "championnat italien", "championnat d italie"],
}
# pays dans la base : nom français, adjectif au masculin, adjectif au féminin
PAYS = {
    "Algeria": "algerie algerien algerienne", "Argentina": "argentine argentin argentine", "Australia": "australie australien australienne",
    "Austria": "autriche autrichien autrichienne", "Belgium": "belgique belge belge", "Bosnia-Herzegovina": "bosnie bosnien bosnienne",
    "Brazil": "bresil bresilien bresilienne", "Cameroon": "cameroun camerounais camerounaise", "Canada": "canada canadien canadienne",
    "Chile": "chili chilien chilienne", "China": "chine chinois chinoise", "Colombia": "colombie colombien colombienne",
    "Cote d'Ivoire": "ivoire ivoirien ivoirienne", "Croatia": "croatie croate croate", "Czech Republic": "tchequie tcheque tcheque",
    "DR Congo": "rdc congolais congolaise", "Denmark": "danemark danois danoise", "Ecuador": "equateur equatorien equatorienne",
    "Egypt": "egypte egyptien egyptienne", "England": "angleterre anglais anglaise", "Finland": "finlande finlandais finlandaise",
    "France": "france francais francaise", "Gabon": "gabon gabonais gabonaise", "Germany": "allemagne allemand allemande",
    "Ghana": "ghana ghaneen ghaneenne", "Greece": "grece grec grecque", "Guinea": "guinee guineen guineenne",
    "Hungary": "hongrie hongrois hongroise", "Iceland": "islande islandais islandaise", "Ireland": "irlande irlandais irlandaise",
    "Israel": "israel israelien israelienne", "Italy": "italie italien italienne", "Japan": "japon japonais japonaise",
    "Korea, South": "coree coreen coreenne", "Mali": "mali malien malienne", "Mexico": "mexique mexicain mexicaine",
    "Morocco": "maroc marocain marocaine", "Netherlands": "hollande neerlandais neerlandaise hollandais hollandaise",
    "Nigeria": "nigeria nigerian nigeriane", "Norway": "norvege norvegien norvegienne", "Paraguay": "paraguay paraguayen paraguayenne",
    "Peru": "perou peruvien peruvienne", "Poland": "pologne polonais polonaise", "Portugal": "portugal portugais portugaise",
    "Romania": "roumanie roumain roumaine", "Russia": "russie russe russe", "Scotland": "ecosse ecossais ecossaise",
    "Senegal": "senegal senegalais senegalaise", "Serbia": "serbie serbe serbe", "Slovakia": "slovaquie slovaque slovaque",
    "Slovenia": "slovenie slovene slovene", "Spain": "espagne espagnol espagnole", "Sweden": "suede suedois suedoise",
    "Switzerland": "suisse suisse suisse", "Togo": "togo togolais togolaise", "Tunisia": "tunisie tunisien tunisienne",
    "Türkiye": "turquie turc turque", "Ukraine": "ukraine ukrainien ukrainienne",
    "United States": "etats-unis americain americaine", "Uruguay": "uruguay uruguayen uruguayenne",
    "Venezuela": "venezuela venezuelien venezuelienne", "Wales": "galles gallois galloise",
}
# Mots qui ne sont jamais un nom, même avec une majuscule ou s'ils ressemblent à un nom de famille
VIDES = set("""a au aux avec apres avant base but buts ce ces cet cette championnat championnats chaque cher combien comment contre d
dans de depuis des dernier donne donner du elle en ensemble entre est et ete eu eus euros il ils joue joueur joueurs jouer jour l la le
les leur leurs ligue lui m marque marquer match matchs meilleur meilleurs millions minutes moins montant n nom nombre ou ont par
parmi passe passes pays pendant plus pour premier premiere qu quand quel quelle quelles quels que qui s sa saison ses son sont sous
sur t tous tout toute transfert transferts trois un une vendu achete club clubs liste donne affiche cite existe y numero poste age
equipe equipes coequipier coequipiers fc cf ac as sc milieu milieux defenseur defenseurs attaquant attaquants gardien
gardiens titre europe champions league coupe monde janvier fevrier mars avril mai juin juillet aout septembre octobre novembre
decembre transfermarkt statsbomb mercato lequel laquelle lesquels lesquelles pourquoi est-ce peux tu je moi montre trouve""".split())
# Mots de la question -> élément du schéma, ajouté sous la question
LEXIQUE = [
    (r"\bbuts?\b|\bbuteurs?\b|\bmarque\w*", "propriété goals de PLAYED_FOR"),
    (r"\bpasses? decisives?\b", "propriété assists de PLAYED_FOR, sans PASSED_TO"),
    (r"\bpasses?\b(?! decisives?)|\bpasseurs?\b", "relation (passeur)-[r:PASSED_TO]->(receveur), nombre sum(r.passes)"),
    (r"\bminutes?\b", "propriété minutes de PLAYED_FOR"),
    (r"\bvend\w*|\bventes?\b", "(t:Transfer)-[:FROM]->(le club)"),
    (r"\bachet\w*|\bachats?\b|\bdepens\w*|\brecrut\w*", "(t:Transfer)-[:TO]->(le club)"),
    (r"\bcoequipiers?\b", "relation TEAMMATE sans flèche"),
    (r"\b(?:au|nombre) minimum\b|\bplus court chemin\b",
     "MATCH (a:... {...}), (b:... {...}) MATCH ch = shortestPath((a)-[:...*..6]-(b)) RETURN length(ch) AS liens ; "
     "entre deux joueurs [:TEAMMATE*..6], entre un joueur et un club [:TEAMMATE|PLAYED_FOR*..6]"),
]
PROCHE = 85                     # ressemblance minimale (sur 100) pour accepter une faute de frappe
CHOIX_MAX = 8


def norme(texte):
    return " ".join(re.findall(r"[a-z0-9]+", unidecode(str(texte)).lower()))


class Index:
    """Tous les noms de la base, lus une fois. liens : club_tm_id -> club_sb_id (table club_map du lot 2)."""

    def __init__(self, session, liens):
        self.liens = liens
        self.joueurs = {r["cle"]: dict(r) for r in session.run(
            "MATCH (p:Player) WHERE p.name IS NOT NULL OPTIONAL MATCH (p)-[r:PLAYED_FOR]->(c:Club) "
            "WITH p, r, c ORDER BY r.minutes DESC "
            "RETURN coalesce(p.tm_id, -p.sb_id) AS cle, p.tm_id AS tm_id, p.sb_id AS sb_id, p.name AS nom, "
            "p.date_of_birth AS naissance, coalesce(sum(r.minutes), 0) AS minutes, head(collect(c.name)) AS club")}
        self.clubs = {r["id"]: dict(r) for r in session.run(
            "MATCH (c:Club) RETURN c.club_tm_id AS id, c.name AS nom, EXISTS { (c)-[:IN_COMPETITION]->() } AS suivi")}
        self.pays = {}
        presents = {r[0] for r in session.run("MATCH (p:Player) RETURN DISTINCT p.country_of_citizenship")}
        for pays, mots in PAYS.items():
            if pays in presents:
                for m in mots.split():
                    self.pays[m] = self.pays[m + "s"] = pays

        self.complets, self.familles, self.mots = defaultdict(set), defaultdict(set), defaultdict(set)
        for cle, j in self.joueurs.items():
            m = norme(j["nom"]).split()
            self.complets[" ".join(m)].add(cle)
            for i in range(1, len(m)):
                self.familles[" ".join(m[i:])].add(cle)
            for x in m:
                self.mots[x].add(cle)
        for surnom, nom in SURNOMS_JOUEURS.items():
            self.complets[surnom] |= self.complets.get(nom, set())

        self.noms_clubs, self.autres_clubs = defaultdict(set), defaultdict(set)
        for i, c in self.clubs.items():
            m = norme(c["nom"]).split()
            court = [x for x in m if x not in GENERIQUES and not x.isdigit()] or m
            cible = self.noms_clubs if c["suivi"] else self.autres_clubs
            cible[" ".join(m)].add(i)
            cible[" ".join(court)].add(i)
            if c["suivi"] and len(court) > 1:
                cible[" ".join(x for x in court if x not in FACULTATIFS) or " ".join(court)].add(i)
        for surnom, i in SURNOMS_CLUBS.items():
            self.noms_clubs[surnom] = {i}
        self.championnats = {n: k for k, noms in CHAMPIONNATS.items() for n in noms}

    def _joueurs(self, cles):
        """Les joueurs qui ont joué passent avant leurs homonymes sans minute."""
        actifs = [c for c in cles if self.joueurs[c]["minutes"]]
        return sorted(actifs or cles, key=lambda c: (-self.joueurs[c]["minutes"], c))

    def chercher(self, texte):
        """(type, candidats) pour un groupe de mots exact, ou None"""
        if texte in self.championnats:
            return "championnat", [self.championnats[texte]]
        if texte in self.complets:
            return "joueur", self._joueurs(self.complets[texte])
        if texte in self.noms_clubs:
            return "club", sorted(self.noms_clubs[texte])
        if texte in self.familles:
            return "joueur", self._joueurs(self.familles[texte])
        if texte in self.autres_clubs:
            return "club", sorted(self.autres_clubs[texte])
        return None

    def approcher(self, texte):
        """Faute légère : le nom le plus ressemblant, s'il l'est assez."""
        if len(texte) < 5:
            return None
        trouves = [(m[1], m[0]) for noms in (self.complets, self.noms_clubs, self.familles)
                   if (m := process.extractOne(texte, list(noms), scorer=fuzz.ratio, score_cutoff=PROCHE))]
        if trouves:
            return self.chercher(max(trouves)[1])
        cles = self.mots.get(texte)             # prénom seul
        return ("joueur", self._joueurs(cles)) if cles and len(cles) <= CHOIX_MAX else None


def saisons(question):
    """Années de début des saisons citées : 2015/2016, 2015-16, « saison 2015 »."""
    debut = [int(a) for a, b in re.findall(r"\b(20\d\d)\s*[/-]\s*(?:20)?(\d\d)\b", question) if (int(a) + 1) % 100 == int(b)]
    debut += [int(a) for a in re.findall(r"\bsaison\s+(20\d\d)\b(?!\s*[/-]\s*\d)", question, re.I)]
    return list(dict.fromkeys(debut))


def reconnaitre(index, question, choix=None):
    """Dict : entites (type, id, mention), ambigus (mention, options), inconnus (textes), pays, saisons.
    choix : {mention: id} si l'utilisateur a déjà tranché."""
    choix = choix or {}
    mots = [(norme(m.group()), m.group()[0].isupper(), m.group()) for m in re.finditer(r"[^\W_]+", question)]
    debuts = {i for i, m in enumerate(re.finditer(r"[^\W_]+", question)) if not re.search(r"[^\s.?!:«\"]\s*$", question[:m.start()])
              or re.search(r"[.?!:]\s*$", question[:m.start()])}
    tout_minuscule = not any(maj for _, maj, _ in mots[1:])
    pris, trouves = [False] * len(mots), []

    def possible(i, j):
        if any(pris[i:j]) or mots[i][0] in VIDES - {"la", "ligue", "premier", "championnat"} and j - i == 1:
            return False
        if j - i > 1:
            return tout_minuscule or any(m[1] for m in mots[i:j]) or mots[i][0] in ("championnat", "ligue", "serie", "la")
        return mots[i][1] or (tout_minuscule and len(mots[i][0]) >= 4)

    def ajouter(i, j, r):
        pris[i:j] = [True] * (j - i)
        trouves.append((i, " ".join(m[2] for m in mots[i:j]), *r))

    def groupes():
        """Suites de mots à majuscule sans réponse. « de », « la » peuvent être au milieu."""
        i = 0
        while i < len(mots):
            if pris[i] or not mots[i][1] or mots[i][0] in VIDES or len(mots[i][0]) < 2 or mots[i][0] in index.pays:
                i += 1
                continue
            j = i + 1
            while j < len(mots) and not pris[j] and mots[j][1] and mots[j][0] not in VIDES - {"de", "la", "le", "du"}:
                j += 1
            yield i, j
            i = j

    for taille in range(6, 0, -1):
        if taille == 1:                         # prénom et nom mal écrits : avant de chercher chaque mot seul
            for i, j in list(groupes()):
                if j - i > 1 and (m := process.extractOne(" ".join(m[0] for m in mots[i:j]), list(index.complets), scorer=fuzz.ratio,
                                                          score_cutoff=PROCHE)):
                    ajouter(i, j, index.chercher(m[0]))
        for i in range(len(mots) - taille + 1):
            j = i + taille
            texte = " ".join(m[0] for m in mots[i:j])
            if not possible(i, j) or (taille == 1 and texte in VIDES) or not (r := index.chercher(texte)):
                continue
            # nom de famille précédé d'un prénom mal écrit : « Edin Hazard »
            if r[0] == "joueur" and texte not in index.complets and i and mots[i - 1][1] and not pris[i - 1] and mots[i - 1][0] not in VIDES:
                proches = [c for c in r[1] if fuzz.ratio(f"{mots[i - 1][0]} {texte}", norme(index.joueurs[c]["nom"])) >= PROCHE]
                if proches:
                    i, r = i - 1, ("joueur", proches)
            ajouter(i, j, r)

    inconnus = []
    for i, j in list(groupes()):                # mots à majuscule restés sans réponse : faute légère ou nom absent
        texte = " ".join(m[2] for m in mots[i:j])
        if r := index.approcher(norme(texte)):
            ajouter(i, j, r)
            continue
        avant = next((t for t in trouves if t[2] == "joueur" and t[0] == i - 1 and " " not in t[1]), None)
        if avant:                               # « Jean Dupontel » : « Jean » seul ne désigne pas un autre joueur
            trouves.remove(avant)
            texte = f"{avant[1]} {texte}"
        elif i in debuts and j - i == 1:        # premier mot d'une phrase : sa majuscule n'en fait pas un nom
            continue
        inconnus.append(texte)

    entites, ambigus = [], []
    for _, mention, genre, candidats in sorted(trouves):
        if choix.get(mention) in candidats:
            candidats = [choix[mention]]
        if len(candidats) > 1:
            ambigus.append({"mention": mention, "type": genre, "options": candidats[:CHOIX_MAX]})
        elif not any(e["type"] == genre and e["id"] == candidats[0] for e in entites):
            entites.append({"mention": mention, "type": genre, "id": candidats[0]})
    pays = list(dict.fromkeys(index.pays[m[0]] for m, p in zip(mots, pris) if not p and m[0] in index.pays))
    return {"entites": entites, "ambigus": ambigus, "inconnus": inconnus, "pays": pays, "saisons": saisons(question)}


def libelle(index, genre, cle):
    """Texte d'un choix proposé à l'utilisateur"""
    if genre == "club":
        return index.clubs[cle]["nom"]
    if genre == "championnat":
        return cle
    j = index.joueurs[cle]
    return ", ".join(str(x) for x in (j["nom"], j["club"], f"né le {j['naissance']}" if j["naissance"] else None) if x)


def parametres(index, r, question):
    """(paramètres Cypher, lignes qui les décrivent au modèle). Les identifiants de PASSED_TO ne sont donnés que pour une
    question sur les passes : sinon ils poussent le modèle vers cette relation."""
    p, lignes, n = {}, [], defaultdict(int)
    passes = bool(re.search(r"\bpasses?\b(?! decisives?)|\bpasseurs?\b", norme(question)))
    for e in r["entites"]:
        n[e["type"]] += 1
        nom = f"{e['type']}{n[e['type']]}"
        if e["type"] == "joueur":
            j = index.joueurs[e["id"]]
            cle = "tm_id" if j["tm_id"] is not None else "sb_id"
            p[nom] = j[cle]
            lignes.append(f"${nom} : {j['nom']} -> (:Player {{{cle}: ${nom}}})")
        elif e["type"] == "club":
            club = index.clubs[e["id"]]["nom"]
            if passes and e["id"] in index.liens:
                p[nom + "_passes"] = index.liens[e["id"]]
                lignes.append(f"${nom}_passes : {club} -> [:PASSED_TO {{club_sb_id: ${nom}_passes}}]")
            else:
                p[nom] = e["id"]
                lignes.append(f"${nom} : {club} -> (:Club {{club_tm_id: ${nom}}})")
        else:
            p[nom] = e["id"]
            lignes.append(f"${nom} : {e['mention']} -> (:Competition {{competition_id: ${nom}}})")
    for i, pays in enumerate(r["pays"], 1):
        p[f"pays{i}"] = pays
        lignes.append(f"$pays{i} : {pays} -> (:Player {{country_of_citizenship: $pays{i}}})")
    for i, a in enumerate(r["saisons"], 1):
        p |= {f"saison{i}": a, f"saison{i}_transfert": f"{a % 100:02d}/{(a + 1) % 100:02d}"}
        lignes += [f"$saison{i} : saison {a}/{a + 1} -> [:PLAYED_FOR {{season: $saison{i}}}]",
                   f"$saison{i}_transfert : même saison -> (:Transfer {{season: $saison{i}_transfert}})"]
        if passes:
            p[f"saison{i}_passes"] = f"{a}/{a + 1}"
            lignes.append(f"$saison{i}_passes : même saison -> [:PASSED_TO {{season: $saison{i}_passes}}]")
    return p, lignes + lexique(question, "club1" in p)


def lexique(question, club=False):
    """Traduction vers le schéma des mots trouvés dans la question"""
    lignes = [f"« {m.group()} » : {sens}" for motif, sens in LEXIQUE if (m := re.search(motif, norme(question)))]
    return [x.replace("(le club)", "(:Club {club_tm_id: $club1})" if club else "(c:Club)") for x in lignes]
