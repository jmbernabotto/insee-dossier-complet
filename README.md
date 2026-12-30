# Dossier INSEE

Permet d'interroger et de créer le dossier complet INSEE pour les territoires choisis.

## Interface

La « note de territoire » : une colonne de lecture, un constat par indicateur et, en marge, le
département et la France. Les constats sont calculés par des règles (`reperes.py`), jamais rédigés
par le modèle de langage. Pour un EPCI à cheval sur plusieurs départements, la comparaison porte sur
le plus peuplé. L'écran et le PDF partagent les mêmes constats et les jetons de `charte.py`
(couleurs de la charte Public IA), recopiés dans `.streamlit/config.toml`. La police Manrope
(licence SIL OFL, voir `static/fonts/LICENSE`) est servie par l'application : aucun appel à un
service de polices externe.

## Carte des communes

Les indicateurs (`carte.py`) viennent de l'API Melodi de l'INSEE, au dernier millésime publié
(recensement et Filosofi 2023 à ce jour). Les communes couvertes par le secret statistique
restent sans valeur.

## Préparer la séance

L'onglet rassemble, à partir de sources ouvertes : coordonnées (annuaire de l'administration),
finances (OFGL), compétences intercommunales (BANATIC), marchés publics (DECP consolidées), projets
du Fonds vert, programmes nationaux, jeux publiés sur data.gouv.fr et liens vers les documents.

Avec une clé Exa (`EXA_API_KEY`), il cherche aussi sur le site officiel les rapports d'activité et les
rapports annuels (eau, déchets, développement durable), et relève ce que le dernier rapport d'activité
dit du numérique. Ces passages alimentent les questions rédigées par l'IA.

La note de territoire affiche aussi des tuiles emploi, logement et déplacements, calculées depuis le
recensement (API Melodi) et comparées au département et à la France. S'y ajoutent les équipements et
services (base permanente, API Melodi) et l'accès aux médecins généralistes (APL de la DREES, embarqué ;
à rafraîchir avec `python outils/maj_apl.py`), puis la délinquance enregistrée (SSMSI, embarquée ;
`python outils/maj_securite.py`) et les arrêtés de catastrophe naturelle (GASPAR, embarqués ;
`python outils/maj_catnat.py`).

La rubrique « Maturité numérique et IA » indique si un délégué à la protection des données est
déclaré à la CNIL, les pages du site officiel sur les algorithmes et l'IA (clé Exa), et les lieux de
médiation numérique du territoire.

L'application doit pouvoir joindre `api-lannuaire.service-public.gouv.fr`, `data.ofgl.fr`,
`tabular-api.data.gouv.fr`, `opendata.caissedesdepots.fr` et `static.data.gouv.fr`. Les marchés
publics sont lus dans un fichier d'environ 280 Mo, téléchargé à la demande, au plus une fois par jour.

Le bouton « Préparer la fiche d'une page » produit un PDF A4 : contacts, chiffres clés, exécutif,
constats, finances, compétences, projets, questions à poser et zone de notes. Avec une clé OpenRouter,
les questions sont rédigées par le modèle choisi (`questions_ia.py`) et signalées comme suggestions ;
les noms des élus et les coordonnées ne lui sont pas transmis. Sans clé, elles viennent de règles
appliquées aux chiffres (`fiche.py`).

Les compétences sont embarquées dans `donnees/`. Pour les rafraîchir (après un renouvellement
ou une fusion) :

```bash
python outils/maj_competences.py
```

## Corpus

L'onglet « Corpus » garde le texte des documents d'une collectivité : ceux trouvés sur ses sites
officiels et sur ccomptes.fr (clé Exa), et vos fichiers (PDF, texte, Markdown). Les questions posées
sont traitées à partir des passages les plus proches, cités avec le document et, pour un PDF lu
directement, la page.

- « Préparer la formation » rédige une synthèse ou des exercices (élus ou agents) à partir du corpus,
  avec ses sources ; les notes de séance gardent ce qui est à reprendre et ne sont jamais envoyées au modèle.
- Les documents sont rangés dans `corpus_local/` (ou `CORPUS_DIR`), jamais dans le dépôt.
- Beaucoup d'hébergements effacent leur disque : exportez le corpus, l'archive se réimporte.
- Un document « confié » n'est envoyé au modèle que si vous cochez la case prévue.
- Un PDF scanné, sans texte, n'est pas lu.

## Élus de la collectivité

L'onglet **👥 Élus** liste les élus du territoire recherché, d'après le
[Répertoire national des élus](https://www.data.gouv.fr/datasets/repertoire-national-des-elus-1) :
conseillers municipaux (communes), communautaires (EPCI), départementaux, régionaux et
d'arrondissement (Paris, Lyon, Marseille), y compris les collectivités à statut particulier.
Le répertoire n'est pas exploité pour les arrondissements préfectoraux ni les communes déléguées.
L'exécutif est affiché en tête et la liste est exportable en CSV. Les élus figurent aussi dans
le rapport PDF et dans le contexte de l'assistant IA (« qui est le maire ? »). Les fichiers sont relus
au plus une fois par 24 h ; l'application doit pouvoir joindre `www.data.gouv.fr` et
`static.data.gouv.fr`.

## Recherche web de l'assistant (Exa)

Avec `EXA_API_KEY` dans les secrets, le chat propose « Rechercher aussi sur le web (Exa) », cochée
par défaut : la question et le nom du territoire sont envoyés à [Exa](https://exa.ai), et les
extraits trouvés sont joints au contexte du modèle. Les adresses consultées s'affichent sous la
réponse. Les données INSEE et le répertoire des élus restent prioritaires.

Les maires des communes membres sont connus sans le web : ils viennent du Répertoire national des élus.

## Assistant IA : OpenRouter

L'assistant conversationnel s'appuie sur [OpenRouter](https://openrouter.ai), ce qui permet
de choisir librement le LLM (Anthropic, Google, OpenAI, Mistral, Meta, modèles gratuits…)
depuis le panneau latéral de l'application.

### Configuration

Renseignez la clé dans les secrets Streamlit (`Settings > Secrets` sur Streamlit Cloud,
ou `.streamlit/secrets.toml` en local — voir `.streamlit/secrets.toml.example`) :

```toml
OPENROUTER_API_KEY = "sk-or-v1-..."
OPENROUTER_MODEL   = "anthropic/claude-opus-5.6"  # optionnel : modèle par défaut
```

Les variables d'environnement (fichier `.env`) sont acceptées en repli si aucun secret
Streamlit n'est défini.

### Vérification locale

Les contrôles statiques du projet se lancent sans dépendance externe :

```bash
npm test
```

### Choix du modèle

Dans la barre latérale, l'expander **🤖 Modèle IA (OpenRouter)** permet de :

- parcourir le catalogue OpenRouter récupéré en direct (mis en cache 1 h),
- filtrer par nom ou n'afficher que les modèles gratuits,
- saisir un identifiant personnalisé (`fournisseur/modèle`) prioritaire sur la liste,
- régler la température.

Si le catalogue n'est pas joignable, une liste de secours est proposée.

### Fiabilité des réponses

- Les réponses sont **streamées** (`stream: true`) : la connexion vers le fournisseur ne reste
  jamais silencieuse, ce qui évite les abandons amont (`The operation was aborted`) sur les
  réponses longues. Une relance automatique est tentée tant qu'aucun texte n'a été affiché.
- La longueur est bornée (`MAX_TOKENS`) et les erreurs HTTP (401, 402, 429…) sont traduites
  en messages actionnables.
- Le contexte envoyé au modèle inclut la **répartition de la population par âge et par sexe**
  issue du recensement (API Melodi de l'INSEE). Si cette donnée n'est pas disponible pour le
  territoire, le modèle est explicitement instruit de le dire plutôt que de l'estimer.
