# SAE5.02 - Automatisation du déploiement d'une application web avec Docker et Ansible

## Sommaire

1. Objectif du projet
2. Architecture
3. Versions utilisées
4. Inventaire Ansible
5. Configuration Ansible
6. Réseau Docker
7. Organisation des rôles Ansible
8. Base de données MariaDB
9. Application Flask
10. Authentification et gestion des utilisateurs
11. Gestion des tâches et CRUD
12. Séparation des droits utilisateur / administrateur
13. Déploiement principal avec Ansible
14. Accès à l'application
15. Sauvegarde MariaDB
16. Restauration MariaDB
17. Tests automatisés
18. Tests fonctionnels et sécurité
19. Idempotence
20. Commandes utiles
21. État final du projet


---

# 1. Objectif du projet

L'objectif de cette SAE est d'automatiser le déploiement d'une application web de gestion de tâches à l'aide de Docker et Ansible.

L'application est développée avec Flask et utilise MariaDB pour stocker les données.

Le projet ajoute plusieurs fonctionnalités par rapport au déploiement de base :

- authentification des utilisateurs ;
- rôles `user` et `admin` ;
- gestion des tâches avec un CRUD complet ;
- isolation des tâches entre les différents utilisateurs ;
- fonctions d'administration ;
- sauvegarde MariaDB automatisée ;
- restauration volontaire d'une sauvegarde ;
- conservation automatique des 7 sauvegardes les plus récentes ;
- tests automatisés ;
- vérification de l'idempotence des playbooks Ansible.


---

# 2. Architecture

Le projet fonctionne sur une machine virtuelle Ubuntu.

Ansible est installé directement sur la VM et exécute les opérations localement.

Dans une première version du cahier des charges, un conteneur `ansible-manager` était prévu.

Le choix final a été d'exécuter Ansible directement sur la VM afin de simplifier l'architecture et d'éviter de donner l'accès au socket Docker à un conteneur supplémentaire.

Architecture finale :

```text
VM Ubuntu
│
├── Ansible
│   └── exécution locale
│
└── Docker
    │
    ├── web-app
    │   └── application Flask
    │
    ├── db-server
    │   └── MariaDB
    │
    ├── volume
    │   └── sae502_mariadb_data
    │
    └── réseau
        └── sae502_net
```

Le conteneur `web-app` communique avec `db-server` sur le réseau Docker privé `sae502_net`.

Le volume `sae502_mariadb_data` permet de conserver les données MariaDB même si le conteneur est recréé.


---

# 3. Versions utilisées

## Environnement hôte

- Ubuntu : `26.04.1 LTS`
- Python : `3.14.4`
- Docker : `29.1.3`
- Ansible Core : `2.20.1`
- collection `community.docker` : `5.0.4`

## Environnement applicatif

- Flask : `3.1.1`
- PyMySQL : `1.1.1`
- image Python : `python:3.14-slim`
- MariaDB : `11.4`
- image MariaDB : `mariadb:11.4`


---

# 4. Inventaire Ansible

Le fichier d'inventaire est :

```text
inventory/hosts.ini
```

Contenu :

```ini
[manager]
localhost ansible_connection=local
```

Ansible travaille directement sur la VM locale.


---

# 5. Configuration Ansible

Le fichier principal de configuration est :

```text
ansible.cfg
```

Configuration utilisée :

```ini
[defaults]
roles_path = ./roles
inventory = ./inventory/hosts.ini
```

Les informations sensibles liées à MariaDB sont stockées dans :

```text
group_vars/all/vault.yml
```

Ce fichier est chiffré avec Ansible Vault.

Il contient notamment :

- le mot de passe root MariaDB ;
- le nom de la base ;
- l'utilisateur MariaDB ;
- le mot de passe de l'utilisateur MariaDB.

Le fichier commence par :

```text
$ANSIBLE_VAULT;1.1;AES256
```

Pour les playbooks qui utilisent ces variables, le mot de passe Vault est demandé avec :

```bash
--ask-vault-pass
```


---

# 6. Réseau Docker

Le projet utilise un réseau Docker privé :

```text
sae502_net
```

Caractéristiques :

- driver : `bridge`
- sous-réseau : `172.19.0.0/16`
- passerelle : `172.19.0.1`

Adresses observées :

```text
db-server : 172.19.0.2/16
web-app   : 172.19.0.3/16
gateway   : 172.19.0.1
```

Même si ces adresses sont documentées, Flask ne dépend pas directement de l'adresse IP de MariaDB.

L'application utilise le nom DNS Docker :

```text
db-server
```

Cela permet à Docker de résoudre automatiquement le conteneur MariaDB sans utiliser une adresse IP fixe.

Commande utile :

```bash
docker network inspect sae502_net
```


---

# 7. Organisation des rôles Ansible

Les rôles réellement utilisés dans le projet sont :

## 7.1 Rôle `database`

Responsabilités :

- création du volume Docker `sae502_mariadb_data` ;
- déploiement du conteneur `db-server` ;
- utilisation de l'image `mariadb:11.4` ;
- injection des variables provenant d'Ansible Vault ;
- connexion au réseau `sae502_net`.

Fichier principal :

```text
roles/database/tasks/main.yml
```


## 7.2 Rôle `webapp`

Responsabilités :

- construction de l'image Docker de Flask ;
- déploiement du conteneur `web-app` ;
- transmission des informations de connexion à MariaDB ;
- connexion au réseau `sae502_net` ;
- publication du port `8080` de la VM vers le port `5000` de Flask.

Fichier principal :

```text
roles/webapp/tasks/main.yml
```


## 7.3 Rôle `backup`

Responsabilités :

- création du dossier de sauvegarde ;
- exécution de `mariadb-dump` ;
- création d'un fichier SQL ;
- recherche des sauvegardes existantes ;
- conservation uniquement des 7 sauvegardes les plus récentes.

Fichier principal :

```text
roles/backup/tasks/main.yml
```


## 7.4 Rôle `restore`

Responsabilités :

- vérification de la présence de `backup_file` ;
- vérification de la confirmation de restauration ;
- vérification de l'existence du fichier ;
- restauration du fichier SQL dans MariaDB.

Fichier principal :

```text
roles/restore/tasks/main.yml
```


## Ordre du déploiement principal

Le déploiement principal suit cet ordre :

```text
prepare-infrastructure.yml
        ↓
deploy-database.yml
        ↓
deploy-web.yml
        ↓
test-infrastructure.yml
```

Ces playbooks sont regroupés dans :

```text
playbooks/site.yml
```


---

# 8. Base de données MariaDB

Le conteneur MariaDB s'appelle :

```text
db-server
```

La base utilisée est :

```text
tasksdb
```

Les principales tables sont :

```text
users
tasks
```

Le volume Docker utilisé est :

```text
sae502_mariadb_data
```

Ce volume assure la persistance des données indépendamment du cycle de vie du conteneur.


## Table `users`

Elle contient notamment :

- `id` : identifiant unique ;
- `username` : nom de connexion ;
- `password_hash` : mot de passe haché ;
- `role` : `user` ou `admin`.


## Table `tasks`

Elle contient notamment :

- `id` : identifiant unique de la tâche ;
- `title` : titre ;
- `description` : description ;
- `status` : état de la tâche ;
- `user_id` : propriétaire de la tâche.

Les états possibles sont notamment :

```text
a_faire
en_cours
terminee
```

`user_id` permet d'associer chaque tâche à un utilisateur.

La relation entre les tables utilise une clé étrangère.

La suppression d'un utilisateur entraîne également la suppression de ses tâches grâce à :

```sql
ON DELETE CASCADE
```


---

# 9. Application Flask

L'application Flask est exécutée dans le conteneur :

```text
web-app
```

Elle écoute dans le conteneur sur :

```text
5000
```

Docker publie ce port sur la VM :

```text
8080:5000
```

L'application utilise PyMySQL pour communiquer avec MariaDB.

Une route de test permet de vérifier la communication :

```text
/db-test
```

Lorsque la communication fonctionne, cette route retourne :

```text
Connexion MariaDB OK
```


---

# 10. Authentification et gestion des utilisateurs

## Inscription

Route :

```text
/register
```

Lors de l'inscription :

- l'utilisateur choisit un nom ;
- il choisit un mot de passe ;
- le mot de passe n'est pas enregistré en clair ;
- Flask utilise `generate_password_hash()` ;
- le rôle par défaut est `user`.


## Connexion

Route :

```text
/login
```

Flask recherche l'utilisateur dans MariaDB puis vérifie son mot de passe avec :

```python
check_password_hash()
```

Après une connexion correcte, Flask enregistre dans la session :

- `user_id`
- `username`
- `role`


## Déconnexion

Route :

```text
/logout
```

La déconnexion utilise :

```python
session.clear()
```


## Hachage des mots de passe

Les mots de passe ne sont jamais stockés directement.

Un hash est une transformation à sens unique.

Flask compare le mot de passe saisi avec le hash stocké sans avoir besoin de récupérer le mot de passe original.


---

# 11. Gestion des tâches et CRUD

CRUD signifie :

```text
Create
Read
Update
Delete
```

Dans l'application :

- Create : `/tasks/add`
- Read : `/tasks`
- Update : `/tasks/<id>/edit`
- Delete : `/tasks/<id>/delete`


## Création

Un utilisateur connecté peut créer une tâche.

Flask récupère automatiquement son `user_id` depuis la session.

La tâche est donc associée à son propriétaire.


## Lecture

La route :

```text
/tasks
```

affiche uniquement les tâches de l'utilisateur connecté.

La logique SQL repose sur un filtre du type :

```sql
WHERE user_id = utilisateur_connecte
```


## Modification

Pour modifier une tâche, Flask vérifie simultanément :

- l'identifiant de la tâche ;
- l'identifiant de l'utilisateur connecté.

Principe :

```sql
WHERE id = task_id
AND user_id = utilisateur_connecte
```

Ainsi, un utilisateur ne peut pas modifier la tâche d'un autre utilisateur.


## Suppression

La suppression utilise la même vérification de propriété.

Un utilisateur ne peut supprimer que ses propres tâches.


---

# 12. Séparation des droits utilisateur / administrateur

Deux rôles sont disponibles :

```text
user
admin
```

Le rôle est stocké dans la table `users`.

Il est également chargé dans la session Flask lors de la connexion.


## Utilisateur normal

Un utilisateur normal peut :

- se connecter ;
- se déconnecter ;
- créer une tâche ;
- afficher ses propres tâches ;
- modifier ses propres tâches ;
- supprimer ses propres tâches.

Il ne peut pas :

- accéder aux fonctions administrateur ;
- voir les tâches d'un autre utilisateur ;
- modifier les tâches d'un autre utilisateur.


## Administrateur

Un administrateur peut également :

- consulter la liste des utilisateurs ;
- changer le rôle d'un utilisateur ;
- passer un utilisateur de `user` à `admin` ;
- passer un administrateur à `user` ;
- supprimer un utilisateur.

Une protection empêche l'administrateur connecté de supprimer son propre compte.


## Test d'accès administrateur

Test réalisé :

```text
user1 → /admin/users → HTTP 403
```

Avec un compte administrateur :

```text
admin → /admin/users → accès autorisé
```


---

# 13. Déploiement principal avec Ansible

Le point d'entrée principal est :

```bash
ansible-playbook playbooks/site.yml --ask-vault-pass
```

Le playbook exécute successivement :

1. préparation de l'infrastructure Docker ;
2. déploiement de MariaDB ;
3. déploiement de Flask ;
4. tests automatiques.

Le playbook de sauvegarde et le playbook de restauration ne sont pas inclus dans `site.yml`.

C'est volontaire.

Une sauvegarde ou une restauration doit rester une opération séparée et explicitement déclenchée.


## Vérification de syntaxe

```bash
ansible-playbook playbooks/site.yml --syntax-check --ask-vault-pass
```


---

# 14. Accès à l'application

L'application est publiée sur :

```text
http://192.168.122.46:8080
```

Cependant, depuis le poste Windows utilisé pour les tests, le port `8080` est filtré sur le chemin réseau/VPN.

Les tests ont montré que :

- la VM répond au ping lorsque le VPN est actif ;
- SSH sur le port 22 fonctionne ;
- Flask répond localement sur la VM ;
- le port 8080 écoute correctement ;
- le trafic vers 8080 n'atteint pas directement la VM depuis Windows.


## Solution : tunnel SSH

Depuis Windows :

```powershell
ssh -L 8080:127.0.0.1:8080 rt@192.168.122.46
```

Il a fallu que je  garde cette session SSH ouverte.

Ensuite, l'application est accessible dans le navigateur avec :

```text
http://127.0.0.1:8080
```

Le tunnel redirige :

```text
Windows:8080
        ↓
SSH
        ↓
VM:8080
        ↓
conteneur Flask:5000
```


---

# 15. Sauvegarde MariaDB

La sauvegarde est déclenchée manuellement avec :

```bash
ansible-playbook playbooks/backup-database.yml
```

Le rôle `backup` utilise :

```text
mariadb-dump
```

à l'intérieur du conteneur `db-server`.

Les fichiers sont stockés sur la VM dans :

```text
/home/rt/sae502-backups
```

Exemple de nom :

```text
tasksdb_20261129_144351.sql
```

Le nom contient la date et l'heure afin d'identifier chaque sauvegarde.


## Pourquoi stocker les sauvegardes hors du conteneur ?

Les fichiers sont enregistrés sur la VM et non uniquement dans `db-server`.

Cela permet de conserver les sauvegardes même si le conteneur MariaDB est supprimé ou recréé.


## Politique de rétention

Le rôle recherche les fichiers :

```text
tasksdb_*.sql
```

puis les trie par date de modification.

Il conserve les 7 plus récents et supprime les plus anciens.

Le test de rétention a été réalisé en générant plusieurs sauvegardes.

À la fin du test, seulement 7 sauvegardes restaient.


---

# 16. Restauration MariaDB

La restauration est volontaire et séparée du déploiement principal.

Commande :

```bash
ansible-playbook playbooks/restore-database.yml \
  -e "backup_file=/home/rt/sae502-backups/restore_test.sql" \
  -e "confirm_restore=true"
```

Deux protections sont prévues :

```text
backup_file
```

permet de choisir explicitement le fichier à restaurer.

```text
confirm_restore=true
```

confirme volontairement l'opération.


## Test réel de restauration

Le scénario suivant a été réalisé :

1. création d'une tâche :

```text
TACHE_TEST_RESTAURATION
```

2. vérification de sa présence dans MariaDB ;

3. création d'une sauvegarde ;

4. vérification que le fichier SQL contient bien la tâche ;

5. suppression volontaire de la tâche depuis l'interface ;

6. vérification de son absence dans MariaDB ;

7. restauration du fichier SQL ;

8. nouvelle vérification dans MariaDB ;

9. vérification dans l'interface Flask.

Après restauration :

```text
TACHE_TEST_RESTAURATION
```

est réapparue.

Le test de restauration est donc validé.


---

# 17. Tests automatisés

Le playbook de tests est :

```text
playbooks/test-infrastructure.yml
```

Commande :

```bash
ansible-playbook playbooks/test-infrastructure.yml --ask-vault-pass
```

Il vérifie automatiquement :

- que `db-server` existe ;
- que MariaDB fonctionne ;
- que la base `tasksdb` existe ;
- que `web-app` existe ;
- que Flask fonctionne ;
- que la page principale répond en HTTP 200 ;
- que Flask communique correctement avec MariaDB.


## Résultat obtenu

```text
ok=8
changed=0
unreachable=0
failed=0
```

Le résultat :

```text
failed=0
```

signifie qu'aucun test n'a échoué.

Le résultat :

```text
changed=0
```

est normal pour un playbook de tests : il vérifie l'infrastructure sans la modifier.


---

# 18. Tests fonctionnels et sécurité

Plusieurs scénarios ont été testés manuellement.


## Authentification

Tests validés :

- inscription d'un utilisateur ;
- mot de passe stocké sous forme hachée ;
- connexion correcte ;
- déconnexion ;
- protection des pages nécessitant une session.


## CRUD

Tests validés :

- création d'une tâche ;
- affichage ;
- modification du titre ;
- modification de la description ;
- modification du statut ;
- suppression.


## Isolation entre utilisateurs

Scénario :

1. un utilisateur crée une tâche ;
2. un deuxième utilisateur se connecte ;
3. il ne voit pas la tâche du premier utilisateur ;
4. il essaie d'accéder directement à l'URL de modification ;
5. Flask refuse l'accès.

Résultat :

```text
HTTP 403
```

Message :

```text
Tâche introuvable ou accès interdit
```


## Séparation utilisateur / administrateur

Un utilisateur normal qui tente d'accéder à :

```text
/admin/users
```

reçoit :

```text
HTTP 403
```

Un administrateur peut accéder à la page.


## Administration

Tests validés :

- affichage des utilisateurs ;
- changement de rôle ;
- suppression d'un utilisateur ;
- interdiction de supprimer son propre compte administrateur.


## Sauvegarde

Tests validés :

- création d'un dump SQL ;
- stockage hors du conteneur ;
- nom horodaté ;
- rétention automatique à 7 fichiers.


## Restauration

Test validé :

```text
création
→ sauvegarde
→ suppression
→ restauration
→ donnée retrouvée
```


---

# 19. Idempotence

L'idempotence signifie que l'on peut relancer un playbook Ansible plusieurs fois sans provoquer de modifications inutiles lorsque l'infrastructure est déjà dans l'état attendu.


## Test du déploiement principal

Commande :

```bash
ansible-playbook playbooks/site.yml --ask-vault-pass
```

Le déploiement a été relancé alors que l'infrastructure était déjà opérationnelle.

Résultat :

```text
ok=15
changed=0
unreachable=0
failed=0
```

Le résultat :

```text
changed=0
```

montre qu'Ansible n'a effectué aucune modification inutile.

L'idempotence du déploiement principal est donc validée dans l'état actuel du projet.


---

# 20. Commandes utiles

## Déploiement complet

```bash
ansible-playbook playbooks/site.yml --ask-vault-pass
```


## Vérifier la syntaxe

```bash
ansible-playbook playbooks/site.yml --syntax-check --ask-vault-pass
```


## Redéployer uniquement Flask

Après une modification de `app/app.py` :

```bash
python3 -m py_compile app/app.py
```

Puis :

```bash
ansible-playbook playbooks/deploy-web.yml --ask-vault-pass
```


## Tester l'infrastructure

```bash
ansible-playbook playbooks/test-infrastructure.yml --ask-vault-pass
```


## Faire une sauvegarde

```bash
ansible-playbook playbooks/backup-database.yml
```


## Voir les sauvegardes

```bash
ls -lh /home/rt/sae502-backups
```


## Restaurer une sauvegarde

```bash
ansible-playbook playbooks/restore-database.yml \
  -e "backup_file=/home/rt/sae502-backups/restore_test.sql" \
  -e "confirm_restore=true"
```


## Voir les conteneurs

```bash
docker ps
```


## Voir le réseau

```bash
docker network inspect sae502_net
```


## Voir les volumes

```bash
docker volume ls
```


## Voir les logs Flask

```bash
docker logs web-app
```


## Entrer dans le conteneur Flask

```bash
docker exec -it web-app sh
```


## Entrer dans le conteneur MariaDB

```bash
docker exec -it db-server sh
```


## Ouvrir directement MariaDB

```bash
docker exec -it db-server sh -c 'mariadb -u"$MARIADB_USER" -p"$MARIADB_PASSWORD" "$MARIADB_DATABASE"'
```


## Afficher les tâches

Dans MariaDB :

```sql
SELECT id, title, status, user_id FROM tasks;
```


## Tester Flask depuis la VM

```bash
curl -i http://127.0.0.1:8080/
```


## Tester Flask vers MariaDB

```bash
curl -i http://127.0.0.1:8080/db-test
```


---

# 21. État final du projet

Les fonctionnalités suivantes sont réalisées :

- VM Ubuntu préparée ;
- Docker installé ;
- Ansible installé ;
- collection `community.docker` installée ;
- inventaire Ansible fonctionnel ;
- configuration Ansible fonctionnelle ;
- Ansible Vault utilisé pour les secrets ;
- réseau Docker `sae502_net` déployé ;
- volume MariaDB persistant ;
- conteneur `db-server` déployé ;
- conteneur `web-app` déployé ;
- communication Flask / MariaDB validée ;
- application accessible via tunnel SSH ;
- tables `users` et `tasks` créées ;
- inscription des utilisateurs ;
- hachage des mots de passe ;
- connexion et déconnexion ;
- gestion des sessions ;
- protection des routes ;
- CRUD complet des tâches ;
- isolation des tâches entre utilisateurs ;
- rôles `user` et `admin` ;
- administration des utilisateurs ;
- changement de rôle ;
- suppression des utilisateurs ;
- protection contre la suppression de son propre compte administrateur ;
- sauvegarde MariaDB automatisée ;
- rétention des 7 dernières sauvegardes ;
- restauration volontaire ;
- test réel de restauration validé ;
- tests automatiques Ansible ;
- test d'idempotence avec `changed=0` ;
- déploiement complet depuis `site.yml`.

Le projet est maintenant dans une phase de finalisation et de préparation de la démonstration orale.
