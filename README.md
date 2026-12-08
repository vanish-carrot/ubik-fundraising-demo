# Ubik, démo data et CRM pour une équipe fundraising

> Le nom Ubik et toutes les données de ce dépôt sont fictifs. Les personnes (personnages de films), les adresses e-mail & les dons ont été écrits à la main pour la démo.

## Le projet

Ubik est une ASBL fictive. Elle est présente dans 10 pays, compte plus de 1 000 employé·es & reçoit chaque année les dons de centaines de milliers de donateur·rice·s.

Cette démo montre le parcours d'un don, de sa réception jusqu'à une campagne marketing d'e-mails. Une API, écrite avec FastAPI, fournit les dons. Python et pandas les nettoient, puis les rapprochent des fiches du CRM Odoo 19 par son API JSON-2. Une base PostgreSQL d'analyse les range. Un segment y est calculé en SQL. Le pipeline prépare la campagne dans Odoo, et une personne la relit avant de l'envoyer. Les e-mails arrivent dans Mailpit, un serveur de messagerie de test. Un rapport chiffré résume la campagne et les dons enregistrés.

La démo est **pensée Privacy by Design dès le départ, pour répondre à l'article 25 du RGPD** (Règlement général sur la protection des données). Par exemple, une personne qui a refusé les e-mails ne les reçoit pas. La base d'analyse ne permet pas, à elle seule, de retrouver une personne. Le journal du pipeline & le rapport ne contiennent aucune donnée personnelle.

La sécurité est traitée au même niveau, **pour limiter les risques de fuite de données (article 32 du RGPD)**. PostgreSQL, Odoo et Mailpit tournent dans des conteneurs Docker, publiés uniquement sur l'adresse locale de la machine. Les données d'Odoo et celles de l'analyse sont dans deux bases séparées, avec des rôles qui ne sont ni superutilisateurs, ni autorisés à créer des bases ou des rôles. Les secrets restent dans un fichier `.env`, jamais commité, et la clé d'API n'apparaît ni dans les URL ni dans les messages d'erreur. **Odoo a été durci après lecture de son code, pour neutraliser un appel vers un serveur externe et fermer les accès d'administration inutiles.**

## FYI

J'ai développé cette démo en moins de deux semaines, à partir du 27 novembre 2026, pour un entretien. Elle n'est pas parfaite. Il reste sans doute des incohérences, et certains choix sont simplifiés pour tenir dans ce délai. Les limites connues sont listées plus bas. Cependant, je continue à la faire évoluer jusqu'à la fin de mes entretiens.

## Choix de conception

### Consentement

**Un consentement inconnu vaut un refus.** Sans réponse claire, la personne n'est pas contactée.

Quand une personne a donné plusieurs fois, **son dernier don fait foi**. C'est sa dernière volonté exprimée. Son nom sert à créer sa fiche, si elle n'existe pas encore. Un refus sur ce dernier don inscrit son adresse sur la liste noire. Elle peut retirer son consentement à tout moment (article 7.3 du RGPD).

Le refus passe par **la liste noire native d'Odoo**. Le pipeline y ajoute des adresses, mais n'en retire jamais. Une réinscription doit aussi être faite à la source. Sinon, le pipeline remet l'adresse sur la liste noire au lancement suivant. Mieux vaut ne pas contacter quelqu'un par doute que le contacter par erreur.

La liste noire s'applique au moment de l'envoi, par Odoo lui-même. Le pipeline coche explicitement cette exclusion sur chaque campagne, puis vérifie qu'elle est bien cochée.

### Pseudonymisation

Chaque personne reçoit **un identifiant aléatoire**, jamais calculé à partir de son nom ou de son e-mail. Il est rangé dans le champ `ref` de sa fiche Odoo. C'est le seul lien entre la base d'analyse et Odoo. Le numéro du don renvoie aussi au système de paiement, qui connaît la personne.

La base d'analyse ne reçoit que cet identifiant, le numéro du don, le montant & la date. L'e-mail ne sert qu'à rapprocher les dons des fiches, en mémoire, le temps du traitement. Le segment est calculé sur ces seuls identifiants.

Ces données restent des données personnelles au sens du RGPD (considérant 26). La pseudonymisation réduit le risque, elle ne le supprime pas.

### Respect du CRM

**Le pipeline ne modifie qu'un champ d'une fiche existante.** Il y ajoute l'identifiant, s'il manque. Le CRM appartient à l'équipe, et un script ne doit pas écraser ce qu'elle a saisi.

Les cas ambigus sont mis de côté pour une vérification humaine. Par exemple, plusieurs fiches avec le même e-mail, une fiche archivée, ou un identifiant différent du nôtre.

**Le pipeline peut être relancé sans créer de doublon.** Une fiche retrouvée n'est pas recréée. Un don déjà chargé n'est ni dupliqué ni modifié, et le chargement se fait en une seule transaction, tout ou rien. Une campagne déjà préparée n'est pas recréée.

### Validation humaine avant l'envoi

**Le pipeline prépare la campagne en brouillon, mais ne l'envoie jamais.** Une personne la relit dans Odoo, puis clique sur « Envoyer ». Avant de rendre la main, le pipeline relit le brouillon. La case d'exclusion doit être cochée, et la cible identique au segment.

Par défaut, il y a **une campagne par mois**, pour ne pas sur-solliciter les donateur·rice·s. Pour un test ou une démo, un réglage permet de nommer une autre campagne. Un avertissement le signale alors dans le journal.

### Journal & rapport

**Le journal du pipeline ne contient aucune donnée personnelle**, seulement des chiffres et des libellés techniques. Il n'affiche jamais de nom, d'e-mail, ni le détail des erreurs renvoyées par Odoo, qui peut contenir des données.

**Le rapport s'adresse aux personnes sans accès au CRM.** Il ne donne que des chiffres agrégés. Toute valeur qui porte sur 1 à 9 personnes est masquée. Si une valeur de la campagne est masquée, toutes le sont, pour qu'aucune ne puisse être recalculée. Les ouvertures d'e-mails ne sont pas affichées. Le seuil s'applique au rapport, pas au journal, qui reste un outil d'exploitation interne.

## Démarche

### Méthode

Pour une démo à livrer rapidement, sur un outil que je découvrais, j'ai suivi cinq étapes.

1. **Cartographier.** Le chemin des données, les étapes clés et leurs liens, sur papier.
2. **Lister les inconnues.** Par exemple, l'API JSON-2 d'Odoo est-elle disponible en Community ?
3. **Lever chaque inconnue.** D'abord la documentation officielle ou le code source, puis un test court, avant de construire dessus.
4. **Construire un walking skeleton** (Alistair Cockburn). Une fois le socle installé et les inconnues d'Odoo levées, une version minimale de chaque étape, jusqu'à une chaîne complète, testée à chaque ajout. Construit couche par couche, le projet n'aurait vérifié l'intégration qu'à la fin.
5. **Garder l'IA en copilote.** Elle lit la documentation avec moi et cite ses sources, que je vérifie. Elle discute mes hypothèses et propose des améliorations. J'écris et je teste moi-même (voir plus bas).

### Le socle

Docker Compose lance trois services, PostgreSQL 16.16, Mailpit 1.34.0 et Odoo 19 Community. Chaque image est figée sur une version précise. Les ports sont publiés uniquement sur `127.0.0.1`.

PostgreSQL héberge deux bases, `ubik` pour Odoo et `ubik_analytics` pour le pipeline. Un script d'initialisation crée un rôle par base. Aucun n'est superutilisateur, ni autorisé à créer des bases ou des rôles. Le droit de connexion est retiré à tous les autres rôles, sauf le superutilisateur. Le rôle d'Odoo ne peut donc pas se connecter à la base d'analyse, et l'inverse non plus.

Mailpit reçoit les e-mails d'Odoo et ne les délivre jamais. La vérification des mises à jour est désactivée. Les styles et les polices distants sont bloqués dans son interface. Une liste d'hôtes autorisés le protège du DNS rebinding. Les messages sont effacés à l'arrêt.

Odoo démarre une fois la base et Mailpit prêts. Le mot de passe de sa base passe par une variable d'environnement, et n'apparaît pas dans la liste des processus. Sa configuration est montée en lecture seule.

### Investigations

La documentation d'Odoo dit quoi configurer, pas ce qui se passe dans les cas limites. Pour ces cas, j'ai lu le code de l'image utilisée, sans la démarrer et sans réseau. Les conclusions qui pouvaient l'être ont ensuite été vérifiées par un test.

**Un appel vers les serveurs d'Odoo.** Une tâche planifiée envoie chaque semaine des informations sur l'installation. Son adresse est redirigée vers le conteneur lui-même, dans `odoo.conf`.

**Le mot de passe maître.** Vide, il bloque le gestionnaire de bases. Écrit `False`, comme dans de vieux tutoriels, il retombe sur `admin`. Une variable d'environnement passe avant le fichier de configuration.

**La liste noire.** Recréer une adresse archivée ne la réactive pas. Le pipeline passe donc par la méthode qui la réactive.

**Le texte d'une campagne.** Odoo garde le HTML envoyé par l'API. Mais si le champ lu par l'éditeur est vide, l'éditeur propose ses modèles et efface le texte. Le pipeline remplit donc les deux champs.

**L'adresse de réponse.** Sans Reply-To, le formulaire d'Odoo bloque l'envoi. Le pipeline renseigne l'adresse noreply, et le pied de page donne l'adresse du délégué à la protection des données.

**Le suivi des e-mails.** Odoo ajoute toujours un pixel de suivi et réécrit les liens d'une campagne. Aucun réglage ne l'empêche, seul un module le peut.

**JSON-2.** L'API externe d'Odoo 19 fonctionne en version Community, avec une clé d'API. Testé sur cette installation.

## Architecture

Le parcours d'un don, dans l'ordre de `python -m pipeline.run`.

```mermaid
flowchart TD
    A["Fausse API (FastAPI), 6 dons fictifs"] --> B["Ingestion avec pandas"]
    B --> C["Nettoyage et regroupement par personne"]
    C --> D["Synchronisation avec Odoo : fiches, identifiant, liste noire"]
    D --> O[("Odoo, base ubik : identités et consentement")]
    D --> E["Chargement : identifiant et dons seulement"]
    E --> P[("Base d'analyse ubik_analytics : sans nom ni e-mail")]
    P --> F["Segment en SQL : un seul don"]
    F --> G["Campagne en brouillon dans Odoo"]
    G --> H{"Relecture humaine, puis Envoyer"}
    H --> M["Mailpit garde les e-mails"]
    O --> R["Rapport anonyme"]
    P --> R
```

1. `fake_api/` sert six dons fictifs, avec FastAPI.
2. `pipeline/ingest.py` les lit et les range dans un tableau pandas.
3. `pipeline/clean.py` normalise les e-mails et les dates, puis regroupe les dons par personne.
4. `pipeline/sync_odoo.py` retrouve ou crée la fiche de chaque personne dans Odoo, y ajoute son identifiant, et inscrit les refus sur la liste noire.
5. `pipeline/load_analytics.py` charge les dons dans la base d'analyse, sous l'identifiant.
6. `pipeline/segment.py` lit le segment calculé en SQL dans `sql/analytics/`, ici les personnes qui n'ont donné qu'une fois.
7. `pipeline/campaign.py` prépare la campagne en brouillon dans Odoo, puis la relit.

Après l'envoi, `pipeline/report.py` écrit le rapport dans `reports/`. `pipeline/settings.py` et `pipeline/odoo_client.py` sont partagés entre les étapes.

## Outils et bibliothèques

### Retenus

- **Docker Compose.** Toute l'infrastructure se lance, et se remet à zéro, par une commande.
- **PostgreSQL 16.** La base d'Odoo et la base d'analyse.
- **Odoo 19 Community.** Le CRM et l'envoi des campagnes. La version Community est gratuite, et son API JSON-2 suffit au pipeline.
- **Mailpit.** Un faux serveur d'e-mail, pour tester sans écrire à personne.
- **Python 3.12 et pandas.** Les volumes de la démo tiennent en mémoire, et les calculs lourds se font en SQL.
- **requests** pour les API, **psycopg 3** pour PostgreSQL, **python-dotenv** pour lire `.env`, **FastAPI et uvicorn** pour la fausse API, **pytest** pour les tests.

### Écartés

- **Spark.** Il répartit des calculs sur plusieurs machines. Rien ici ne le demande.
- **Kafka.** Il fait circuler des événements en continu. Le pipeline traite par lots.
- **L'option `standard` de FastAPI.** Elle ajoute des paquets dont la démo n'a pas besoin.

## Installation

La démo tourne en local, et je la présente en direct. Un guide d'installation pas à pas sera ajouté après une vérification complète sur une installation neuve.

## Ce que montre la démo

Avant la démo, on repart de zéro. Redémarrer Mailpit efface ses messages.

```bash
sudo docker compose restart mailpit
```

Dans `.env`, `CAMPAIGN_PERIOD` reçoit une valeur encore jamais utilisée, par exemple `demo-01`. Le pipeline prépare alors une nouvelle campagne.

Dans un premier terminal, la fausse API.

```bash
python -m uvicorn fake_api.app:app --host 127.0.0.1 --port 8001
```

Dans un second terminal, le pipeline.

```bash
python -m pipeline.run
```

Le journal n'affiche aucune donnée personnelle. Dans Odoo, quatre fiches portent un identifiant, et une adresse est sur la liste noire. Une campagne attend en brouillon dans Email Marketing. On la relit, puis on l'envoie.

Dans Mailpit, un seul e-mail arrive. La personne sur la liste noire ne le reçoit pas. Le lien de désinscription est propre à chaque destinataire.

Une relance du pipeline ne crée rien et n'envoie rien.

```bash
python -m pipeline.report
```

Le rapport est écrit dans `reports/`. Si peu de personnes, toutes les valeurs sont masquées.

## Usage de l'IA

J'ai construit ce projet avec l'IA en copilote. J'ai gardé la main sur chaque décision, et je n'ai pas fait de vibe coding.

Claude m'a aidé à concevoir le code, et à lire la documentation, les forums et le code d'Odoo. J'ai écrit tous les fichiers, sauf la structure des dossiers et la fausse API, et j'ai lancé chaque commande moi-même.

Lumo, l'assistant de Proton, a vérifié nos recherches et nos propositions dans la documentation officielle, avant que je les applique.

Claude Code a créé la structure des dossiers et la fausse API, puis a été déconnecté. Il tourne dans VSCodium, installé en Flatpak. Dans ce bac à sable, sudo, Docker et les commandes de la machine hôte échouent. 

Aucune IA n'a reçu de donnée réelle ni de secret.

## Limites et pistes

C'est le premier passage du squelette. Le second passage n'est pas fait. Il ajouterait les sources CSV, les doublons probables avec validation humaine, un aperçu avant écriture dans Odoo, des règles de segmentation dans un fichier de réglages, et un test A/B.

Selon la documentation d'Odoo 19, l'accès aux données par l'API externe est réservé aux offres Custom, et exclu des offres One App Free et Standard. Pour une association sur Odoo Online, c'est la première question à poser.

Le pixel de suivi et la réécriture des liens restent actifs. Selon les lignes directrices 2/2023 de l'EDPB, ils relèvent de l'article 5(3) de la directive ePrivacy, qui impose en principe le consentement. En Belgique, cette règle figure à l'article 10/2 de la loi du 30 juillet 2018, l'ancien article 129 de la loi du 13 juin 2005 relative aux communications électroniques. Un module Odoo qui les retire est prévu. Le rapport n'affiche pas les ouvertures.

La partie « Dons » du rapport additionne tous les dons de la base d'analyse, pas ceux qui suivent la campagne. Mesurer l'effet d'une campagne reste à faire. Le rapport cherche la campagne du mois en cours, ou celle nommée par le réglage de démo.

Le seuil de 10 suit une convention de la statistique publique, par exemple la règle 10-5 de l'ONS. Il est à ajuster selon l'analyse de risque de l'association. Les zéros du rapport ne sont pas masqués. Un zéro révèle quand même une information sur tout un groupe, par exemple que personne n'a été exclu.

Le passage à l'échelle n'est pas traité. La recherche des fiches, leur création et la cible de la campagne se font chacune en un seul appel à Odoo, avec la liste complète des personnes. Pour de gros volumes, il faudrait découper en lots, et cibler par une liste de diffusion ou une étiquette.

Le conteneur Odoo peut joindre internet. Seule la notification hebdomadaire est neutralisée. Les modules installés d'office qui s'appuient sur des services en ligne n'ont pas été vérifiés.

L'identifiant est rangé dans le champ `ref`, que l'équipe peut aussi remplir. Un champ dédié, dans le module, serait plus sûr.

La clé d'API est celle du compte administrateur. Un utilisateur dédié, aux droits limités, serait plus sûr. La clé se recrée à la main chaque jour. Une seule exécution du pipeline à la fois.

Deux dons du même jour sont départagés par leur numéro, pas par l'heure. Un don chargé n'est jamais modifié, même s'il est annulé à la source.

Le rôle d'analyse est propriétaire de ses tables. Des droits de lecture et d'ajout suffiraient.

Le volet Java n'est pas fait.

## Tests

`python -m pytest` lance 49 tests. Ils portent sur le nettoyage, le client Odoo, les réglages, la synchronisation et le rapport. Ils tournent sans Odoo, sur des données en mémoire et un faux Odoo qui enregistre ses appels.

L'ingestion a été testée à la main, y compris ses cas d'échec. La chaîne complète a été testée contre Odoo et Mailpit, relance comprise.

## Sources

- [RGPD, texte officiel avec ses considérants](http://data.europa.eu/eli/reg/2016/679/oj)
- [EDPB, lignes directrices 2/2023 sur l'article 5(3) de la directive ePrivacy, version 2.0](https://edpb.europa.eu/system/files/2025-02/edpb_guidelines_202302_technical_scope_art_53_eprivacydirective_v2_fr.pdf)
- [APD, décision quant au fond n° 84/2022](https://www.autoriteprotectiondonnees.be/publications/decision-quant-au-fond-n-84-2022.pdf)
- [ONS, comparaison des méthodes de contrôle de la divulgation statistique](https://www.ons.gov.uk/peoplepopulationandcommunity/populationandmigration/populationestimates/methodologies/comparisonofposttabularstatisticaldisclosurecontrolmethods/pdf)
- [Odoo 19, API externe JSON-2](https://www.odoo.com/documentation/19.0/developer/reference/external_api.html)
- [Odoo 19, déploiement](https://www.odoo.com/documentation/19.0/administration/on_premise/deploy.html)
- [Image Docker PostgreSQL](https://github.com/docker-library/docs/blob/master/postgres/README.md)
- [Mailpit, options](https://mailpit.axllent.org/docs/configuration/runtime-options/)
- [Mailpit, HTTP](https://mailpit.axllent.org/docs/configuration/http/)
- [pandas, gros volumes](https://pandas.pydata.org/docs/user_guide/scale.html)
- [Kafka](https://kafka.apache.org/intro)
- [PEP 8](https://peps.python.org/pep-0008/)
- [Guide de style shell de Google](https://google.github.io/styleguide/shellguide.html)
- [Git, messages de commit](https://git-scm.com/docs/SubmittingPatches)
- [Lumo](https://proton.me/fr/support/lumo)

## Licence

MIT, voir `LICENSE`.