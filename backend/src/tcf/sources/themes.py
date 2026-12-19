"""The app's 15 themes: keywords for sentences, and Service-Public subjects."""

THEME_KEYWORDS: dict[str, frozenset[str]] = {
    name: frozenset(words.split()) for name, words in {
        "transports": "train trains gare métro bus tram tramway voiture voitures avion vol "
                      "aéroport vélo taxi billet trajet route autoroute conduire permis",
        "logement": "maison maisons appartement loyer chambre cuisine immeuble voisin voisins "
                    "studio propriétaire locataire déménager déménagement salon jardin",
        "travail": "travail travailler bureau collègue collègues patron entreprise emploi "
                   "salaire réunion chef métier poste stage contrat chômage",
        "santé": "médecin malade maladie hôpital pharmacie médicament santé fièvre dentiste "
                 "docteur douleur soigner blessé",
        "études": "école université étudiant étudiants examen professeur cours classe élève "
                  "élèves leçon apprendre diplôme bibliothèque",
        "loisirs": "film cinéma musique sport football match concert livre livres jouer "
                   "théâtre musée vacances danse chanter piscine",
        "alimentation": "manger mange mangent pain fromage viande poisson légumes fruits "
                        "restaurant café dîner déjeuner repas cuisiner boire vin",
        "consommation": "acheter achète magasin prix argent payer cher marché supermarché "
                        "boutique vendre carte commande",
        "environnement": "nature arbre arbres forêt pollution climat planète déchets recyclage "
                         "énergie mer rivière",
        "médias": "journal journaux télévision radio internet article nouvelles réseaux "
                  "information informations",
        "administration": "papiers passeport mairie formulaire dossier impôts préfecture "
                          "demande document documents visa",
        "relations": "ami amis amie famille mère père frère sœur enfant enfants mariage "
                     "femme mari parents fille fils",
        "voyage": "voyage voyager hôtel valise pays touriste touristes visiter étranger "
                  "plage montagne",
        "technologie": "ordinateur téléphone portable logiciel application écran internet "
                       "robot machine",
        "société": "politique gouvernement loi société élection élections citoyens "
                   "manifestation droit droits pauvreté",
    }.items()
}

# First subject of a Service-Public fiche (before any comma) → theme.
SERVICE_PUBLIC_SUBJECTS: dict[str, str] = {
    "Travail - Formation": "travail",
    "Famille - Scolarité": "études",
    "Argent - Impôts - Consommation": "consommation",
    "Logement": "logement",
    "Social - Santé": "santé",
    "Transports - Mobilité": "transports",
    "Papiers - Citoyenneté - Élections": "administration",
    "Étranger - Europe": "administration",
    "Loisirs - Sports - Culture": "loisirs",
    "Justice": "société",
}


def theme_of(words: list[str]) -> str | None:
    """The theme whose keywords match the most words; ``None`` when nothing matches."""
    scores = {name: sum(w in keys for w in words) for name, keys in THEME_KEYWORDS.items()}
    best = max(scores, key=lambda name: scores[name])
    return best if scores[best] else None
