# SAE5.02 - Automatisation du déploiement d'une application web avec Docker et Ansible


## Sommaire

1. Objectif du projet
2. Architecture actuelle
3. Versions utilisées
4. Inventaire Ansible
5. Configuration Ansible
6. Réseau Docker
7. Base de données MariaDB
8. Application Flask  : fait pour le déploiement de base, mais pas encore la vraie gestion de tâches/authentification
9. Accès à l'application
10. Communication Flask / MariaDB
11. Playbooks
12. Sauvegarde / restauration
13. Scénarios de tests prévus
14. État d'avancement


## 1. Objectif du projet

L'objectif de ce projet est d'automatiser le déploiement d'une application web de gestion de tâches à l'aide de Docker et Ansible.

L'application est développée avec Flask et utilise une base de données MariaDB.

Le projet prévoit également :

- une authentification des utilisateurs ;
- deux rôles : utilisateur et administrateur ;
- un mécanisme de sauvegarde et de restauration de la base de données ;
- une politique de rétention des sauvegardes ;
- des tests permettant notamment de vérifier l'idempotence des playbooks Ansible.

---

## 2. Architecture actuelle

L'environnement repose sur une machine virtuelle Ubuntu.

Ansible est exécuté directement sur la VM et administre localement le moteur Docker.

Dans la première version du cahier des charges, un conteneur `ansible-manager` était prévu.

J'ai finalement choisi d'exécuter Ansible directement sur la VM Ubuntu afin de simplifier l'administration et d'éviter de donner l'accès au socket Docker à un conteneur supplémentaire.

L'inventaire utilise donc :

`localhost ansible_connection=local`

Architecture actuelle :

VM Ubuntu
|
|-- Ansible
|   `-- exécution locale
|
|-- Docker
|   |
|   |-- web-app
|   |   `-- Flask
|   |
|   `-- db-server
|       `-- MariaDB
|
|-- volume Docker
|   `-- sae502_mariadb_data
|
`-- réseau Docker
    `-- sae502_net

Le réseau `sae502_net` permet la communication entre l'application Flask et MariaDB.

Le volume `sae502_mariadb_data` permet de conserver les données MariaDB indépendamment du cycle de vie du conteneur.
   la commande du  déploiement principal de l'infrastructure est : ansible-playbook playbooks/site.yml --ask-vault-pass
---

## 3. Versions utilisées

Environnement hôte :# Lancer le déploiement principal de l'infrastructure
ansible-playbook playbooks/site.yml --ask-vault-pass

- Ubuntu : 26.04.1 LTS
- Python : 3.14.4
- Docker : 29.1.3
- Ansible Core : 2.20.1
- community.docker : 5.0.4

Environnement applicatif :

- Flask : 3.1.1
- MariaDB : 11.4
- PyMySQL : 1.1.1
- image Python de l'application : `python:3.14-slim`
- image MariaDB : `mariadb:11.4`

## 12. Sauvegarde / restauration

Cette partie n'est pas encore implémentée.

Le projet prévoit :

- un playbook de sauvegarde de MariaDB ;
- un playbook de restauration ;
- la conservation des 7 sauvegardes les plus récentes ;
- une restauration déclenchée volontairement et non pendant le déploiement normal.


---

## 4. Inventaire Ansible

Fichier :

`inventory/hosts.ini`

Contenu :

```ini
[manager]
localhost ansible_connection=local



```markdown


## Plan d'adressage du réseau Docker

Le projet utilise le réseau Docker suivant :

- nom : `sae502_net`
- type : `bridge`
- sous-réseau : `172.19.0.0/16`
- passerelle : `172.19.0.1`

Conteneurs connectés :

- `db-server` : `172.19.0.2/16`
- `web-app` : `172.19.0.3/16`

L'application Flask communique avec MariaDB via le réseau Docker `sae502_net`.

Même si les adresses IP actuelles sont indiquées dans la documentation, l'application utilise le nom Docker `db-server` pour joindre MariaDB afin de ne pas dépendre d'une adresse IP fixe.

Docker a créé un réseau bridge privé 172.19.0.0/16. MariaDB est actuellement en 172.19.0.2 et Flask en 172.19.0.3, avec la passerelle 172.19.0.1. Mais Flask contacte MariaDB par son nom Docker db-server, ce qui évite de dépendre d’une IP fixe.

Les rôles sont exécutés dans l'ordre suivant lors du déploiement principal :

1. `docker_network`
   - création du réseau Docker `sae502_net`

2. `docker_volume`
   - création des volumes Docker nécessaires à la persistance des données

3. `database`
   - création du volume MariaDB
   - déploiement du conteneur `db-server
   - injection des variables provenant d'Ansible Vault
   - connexion au réseau `sae502_net`

4. `webapp`
   - construction de l'image Docker `sae502-webapp`
   - déploiement du conteneur `web-app`
   - injection des variables de connexion à MariaDB
   - connexion au réseau `sae502_net`
   - publication du port `8080` vers le port `5000`

5. `backup`
   - sera utilisé pour la sauvegarde de MariaDB
   - conservation des 7 dernières sauvegardes

## Accès à l'application depuis le poste Windows

L'application Flask est publiée sur le port `8080` de la VM.

Un accès direct depuis le poste Windows vers :

`http://192.168.122.46:8080`

échoue, alors que :

- la VM répond au ping lorsque le VPN est actif ;
- le port SSH `22` est accessible ;
- Flask répond localement en HTTP 200 sur la VM ;
- le port `8080` écoute bien sur `0.0.0.0`.

Les tests ont montré que le trafic vers le port `8080` est filtré sur le chemin réseau/VPN.

Pour permettre l'accès depuis le poste Windows, un tunnel SSH est utilisé :

```powershell
ssh -L 8080:127.0.0.1:8080 rt@192.168.122.46
Cette commande Redirige le port 8080 de Windows vers le port 8080 de la VM via SSH
 

## Les trois commandes que j'utilise à chaque fois que je modififie mon fichiers app.py
# Vérifier la syntaxe Python
python3 -m py_compile app/app.py
##Puis je redeplois à chaque fois l'application
# Reconstruire l'image et redéployer Flask
ansible-playbook playbooks/deploy-web.yml --ask-vault-pass

## Gestion des utilisateurs et des tâches

L'application Flask permet maintenant de gérer des utilisateurs et des tâches.

### Création des utilisateurs

Une route d'inscription est disponible :

`/register`

Lors de l'inscription :

- l'utilisateur saisit un nom d'utilisateur et un mot de passe ;
- le mot de passe n'est pas stocké en clair ;
- Flask utilise `generate_password_hash()` pour enregistrer uniquement un hash dans MariaDB ;
- le rôle attribué par défaut est `user`.

Les utilisateurs sont stockés dans la table :

`users`

Cette table contient notamment :


- `id` : numéro unique de l'utilisateur ;
- `username` : nom utilisé pour se connecter ;
- `password_hash` : mot de passe stocké sous forme hachée ;
- `role` : rôle de l'utilisateur, par exemple `user` ou `admin`.

### Connexion et déconnexion

Une route de connexion est disponible :

`/login`

Lors de la connexion :

- Flask recherche l'utilisateur dans MariaDB ;
- le mot de passe saisi est vérifié avec `check_password_hash()` ;
- si les informations sont correctes, Flask enregistre dans la session :
  - l'identifiant de l'utilisateur ;
  - son nom ;
  - son rôle.

La route :

`/logout`

permet de supprimer les informations de session et de déconnecter l'utilisateur.

### Protection des pages

La route :

`/tasks`

est protégée.

Si aucun utilisateur n'est connecté, l'application redirige automatiquement vers :

`/login`

La présence de `user_id` dans la session permet de savoir quel utilisateur est connecté.

### Gestion des tâches

Les tâches sont stockées dans la table :

`tasks`

Cette table contient notamment :

- `id` : numéro unique de la tâche ;
- `title` : titre de la tâche ;
- `description` : description de la tâche ;
- `status` : état de la tâche, par exemple `a_faire`, `en_cours` ou `terminee` ;
- `user_id` : numéro de l'utilisateur propriétaire de la tâche.

Chaque tâche est associée à son propriétaire grâce à la colonne :

`user_id`

La relation entre `users` et `tasks` permet de garantir qu'un utilisateur ne travaille que sur ses propres tâches.

### Création d'une tâche

La route :

`/tasks/add`

permet à un utilisateur connecté de créer une nouvelle tâche.

Lors de la création, l'identifiant de l'utilisateur connecté est automatiquement récupéré depuis la session.

Le statut initial d'une tâche est :

`a_faire`

### Affichage des tâches

La route :

`/tasks`

affiche uniquement les tâches appartenant à l'utilisateur connecté.

Le filtrage est réalisé avec une requête du type :

```sql
WHERE user_id = utilisateur_connecte

##Etat actuel du CRUD

CRUD signifie :

- `Create` : créer une donnée ;
- `Read` : lire ou afficher une donnée ;
- `Update` : modifier une donnée ;
- `Delete` : supprimer une donnée.

Dans l'application :

- Create : création d'une tâche avec `/tasks/add` ;
- Read : affichage des tâches avec `/tasks` ;
- Update : modification d'une tâche avec `/tasks/<id>/edit` ;
- Delete : suppression d'une tâche avec `/tasks/<id>/delete`.

### Séparation des droits utilisateur / administrateur

L'application distingue deux rôles :

- `user`
- `admin`

Le rôle de l'utilisateur est enregistré dans la table `users` puis chargé dans la session Flask lors de la connexion.

Les routes d'administration vérifient que le rôle de l'utilisateur connecté est `admin`.

Tests réalisés :

- connexion avec `user1` puis accès à `/admin/users` :
  accès refusé avec un code HTTP `403` ;

- connexion avec `admin1` puis accès à `/admin/users` :
  accès autorisé et affichage de la liste des utilisateurs.

Cela permet de vérifier qu'un utilisateur normal ne peut pas accéder aux fonctions réservées à l'administrateur.

### Test d'isolation entre utilisateurs

Un test a été réalisé avec deux utilisateurs différents.

Scénario :

1. `user1` crée une tâche.
2. `user5` se connecte.
3. La tâche de `user1` n'apparaît pas dans la liste `/tasks` de `user5`.
4. `user5` tente d'accéder directement à l'URL de modification de la tâche de `user1`.
5. L'application refuse l'accès avec le message :

`Tâche introuvable ou accès interdit`

et retourne un code HTTP `403`.

La vérification repose sur une requête filtrée par :

- l'identifiant de la tâche ;
- l'identifiant de l'utilisateur connecté.

Ainsi, un utilisateur ne peut ni consulter ni modifier les tâches appartenant à un autre utilisateur.

### Gestion administrateur des utilisateurs

L'administrateur peut :

- consulter la liste des utilisateurs ;
- modifier le rôle d'un utilisateur entre `user` et `admin` ;
- supprimer un utilisateur ;
- il ne peut pas supprimer son propre compte administrateur.

La suppression d'un utilisateur a été vérifiée directement dans MariaDB.


## 13. Scénarios de tests prévus

Les tests prévus concernent notamment :

- démarrage des conteneurs ;
- accessibilité de Flask ;
- communication Flask / MariaDB ;
- persistance des données MariaDB ;
- authentification des utilisateurs ;
- séparation des droits utilisateur et administrateur ;
- impossibilité pour un utilisateur de consulter les tâches d'un autre ;
- impossibilité pour un utilisateur de modifier les tâches d'un autre ;
- interdiction d'accès aux fonctions administrateur pour un utilisateur simple ;
- création d'une sauvegarde ;
- restauration d'une sauvegarde ;
- conservation des 7 dernières sauvegardes ;
- idempotence des playbooks Ansible.

---

## 14. État d'avancement

### Réalisé

- VM Ubuntu préparée ;
- dépôt GitHub créé ;
- arborescence du projet créée ;
- Docker installé ;
- Ansible installé ;
- collection `community.docker` disponible ;
- inventaire Ansible créé ;
- fichier `ansible.cfg` créé ;
- réseau `sae502_net` créé avec Ansible ;
- premier test d'idempotence réalisé ;
- Ansible Vault configuré ;
- volume MariaDB `sae502_mariadb_data` créé ;
- conteneur MariaDB `db-server` déployé ;
- idempotence du déploiement MariaDB vérifiée ;
- conteneur Flask `web-app` construit et déployé avec Ansible ;
- port `8080` publié vers le port `5000` du conteneur Flask ;
- communication Flask / MariaDB validée avec la route `/db-test`.


- accès distant à l'application via tunnel SSH validé ;
- création des tables `users` et `tasks` ;
- inscription des utilisateurs ;
- stockage des mots de passe sous forme hachée ;
- connexion et déconnexion des utilisateurs ;
- gestion des sessions Flask ;
- protection de la route `/tasks` ;
- création des tâches ;
- affichage des tâches propres à l'utilisateur connecté ;
- modification du titre, de la description et de l'état d'une tâche ;
- suppression sécurisée des tâches ;
- CRUD des tâches validé.

### Prochaines étapes
- ajouter la séparation complète entre utilisateur et administrateur ;
- permettre à l'administrateur de gérer les utilisateurs ;
- vérifier qu'un utilisateur ne peut ni voir ni modifier les tâches d'un autre ;
- mettre en œuvre la sauvegarde MariaDB ;
- mettre en œuvre la restauration ;
- appliquer la rétention des 7 dernières sauvegardes ;
- compléter les scénarios de tests ;
- compléter les preuves d'idempotence.
