import os
import pymysql

# Fonctions Flask utilisées pour les formulaires, redirections et sessions
from flask import Flask, request, redirect, url_for, session

# Fonctions permettant de hacher et vérifier les mots de passe
from werkzeug.security import generate_password_hash, check_password_hash


# Créer l'application Flask
app = Flask(__name__)

# Clé utilisée par Flask pour protéger les sessions utilisateur
app.secret_key = os.getenv("SECRET_KEY", "cle-temporaire-sae502")


# Récupérer les informations de connexion à MariaDB
# depuis les variables d'environnement du conteneur
DB_HOST = os.getenv("DB_HOST", "db-server")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")


# Créer une connexion vers MariaDB
def get_db_connection():
    return pymysql.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        cursorclass=pymysql.cursors.DictCursor
    )


# Créer les tables nécessaires à l'application si elles n'existent pas
def init_db():
    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Table contenant les utilisateurs de l'application
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(100) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    role VARCHAR(20) NOT NULL DEFAULT 'user'
                )
            """)

            # Table contenant les tâches des utilisateurs
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    description TEXT,
                    status VARCHAR(30) NOT NULL DEFAULT 'a_faire',
                    user_id INT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                        ON DELETE CASCADE
                )
            """)

        connection.commit()

    finally:
        connection.close()


# Vérifier qu'un utilisateur est connecté
def login_required():
    return "user_id" in session


# Vérifier que l'utilisateur connecté possède le rôle administrateur
def admin_required():
    return (
        "user_id" in session
        and session.get("role") == "admin"
    )


# Page principale
@app.route("/")
def index():
    return "Application SAE5.02 - Flask fonctionne"


# Tester la connexion entre Flask et MariaDB
@app.route("/db-test")
def db_test():
    try:
        connection = get_db_connection()
        connection.close()

        return "Connexion MariaDB OK"

    except Exception as erreur:
        return f"Erreur de connexion MariaDB : {erreur}", 500


# Créer un nouvel utilisateur
@app.route("/register", methods=["GET", "POST"])
def register():

    # Si le formulaire est envoyé
    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        # Hacher le mot de passe avant stockage
        password_hash = generate_password_hash(password)

        connection = get_db_connection()

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (username, password_hash, role)
                    VALUES (%s, %s, %s)
                    """,
                    (username, password_hash, "user")
                )

            connection.commit()

        finally:
            connection.close()

        return "Utilisateur créé"

    # Formulaire HTML minimal pour tester l'inscription
    return """
        <h1>Inscription</h1>

        <form method="POST">
            <label>Nom d'utilisateur :</label>
            <input type="text" name="username" required>

            <br><br>

            <label>Mot de passe :</label>
            <input type="password" name="password" required>

            <br><br>

            <button type="submit">Créer le compte</button>
        </form>
    """


# Connecter un utilisateur
@app.route("/login", methods=["GET", "POST"])
def login():

    # Si le formulaire est envoyé
    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        connection = get_db_connection()

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, username, password_hash, role
                    FROM users
                    WHERE username = %s
                    """,
                    (username,)
                )

                user = cursor.fetchone()

        finally:
            connection.close()

        # Vérifier que l'utilisateur existe et que le mot de passe est correct
        if user and check_password_hash(user["password_hash"], password):

            # Enregistrer l'utilisateur dans la session Flask
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            return f"Connexion réussie - Bonjour {user['username']}"

        return "Nom d'utilisateur ou mot de passe incorrect", 401

    # Formulaire HTML minimal de connexion
    return """
        <h1>Connexion</h1>

        <form method="POST">
            <label>Nom d'utilisateur :</label>
            <input type="text" name="username" required>

            <br><br>

            <label>Mot de passe :</label>
            <input type="password" name="password" required>

            <br><br>

            <button type="submit">Se connecter</button>
        </form>
    """


# Déconnecter l'utilisateur
@app.route("/logout")
def logout():

    # Supprimer toutes les informations de session
    session.clear()

    return "Utilisateur déconnecté"


# Afficher les tâches de l'utilisateur connecté
@app.route("/tasks")
def tasks():

    # Refuser l'accès si aucun utilisateur n'est connecté
    if not login_required():
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Récupérer uniquement les tâches appartenant
            # à l'utilisateur actuellement connecté
            cursor.execute(
                """
                SELECT id, title, description, status
                FROM tasks
                WHERE user_id = %s
                ORDER BY id DESC
                """,
                (session["user_id"],)
            )

            user_tasks = cursor.fetchall()

    finally:
        connection.close()

    # Construire une page HTML simple
    html = f"<h1>Tâches de {session['username']}</h1>"

    if not user_tasks:
        html += "<p>Aucune tâche pour le moment.</p>"

    else:
        html += "<ul>"

        for task in user_tasks:

            # Afficher la tâche avec les actions Modifier et Supprimer
            html += (
                f"<li>"
                f"<strong>{task['title']}</strong> - "
                f"{task['description']} - "
                f"État : {task['status']} "
                f"<a href='/tasks/{task['id']}/edit'>Modifier</a> "

                f"<form "
                f"action='/tasks/{task['id']}/delete' "
                f"method='POST' "
                f"style='display:inline;'>"

                f"<button type='submit'>Supprimer</button>"

                f"</form>"
                f"</li>"
            )

        html += "</ul>"

    return html


# Ajouter une nouvelle tâche
@app.route("/tasks/add", methods=["GET", "POST"])
def add_task():

    # Refuser l'accès si aucun utilisateur n'est connecté
    if not login_required():
        return redirect(url_for("login"))

    # Si le formulaire est envoyé
    if request.method == "POST":

        title = request.form["title"]
        description = request.form["description"]

        connection = get_db_connection()

        try:
            with connection.cursor() as cursor:

                # Créer une tâche liée à l'utilisateur connecté
                cursor.execute(
                    """
                    INSERT INTO tasks (title, description, status, user_id)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        title,
                        description,
                        "a_faire",
                        session["user_id"]
                    )
                )

            connection.commit()

        finally:
            connection.close()

        # Revenir vers la liste des tâches après création
        return redirect(url_for("tasks"))

    # Formulaire HTML minimal de création d'une tâche
    return """
        <h1>Ajouter une tâche</h1>

        <form method="POST">

            <label>Titre :</label>
            <input type="text" name="title" required>

            <br><br>

            <label>Description :</label>
            <textarea name="description"></textarea>

            <br><br>

            <button type="submit">Ajouter la tâche</button>

        </form>
    """


# Modifier une tâche appartenant à l'utilisateur connecté
@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
def edit_task(task_id):

    # Refuser l'accès si aucun utilisateur n'est connecté
    if not login_required():
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Rechercher la tâche uniquement si elle appartient
            # à l'utilisateur actuellement connecté
            cursor.execute(
                """
                SELECT id, title, description, status
                FROM tasks
                WHERE id = %s AND user_id = %s
                """,
                (task_id, session["user_id"])
            )

            task = cursor.fetchone()

            # Refuser si la tâche n'existe pas
            # ou appartient à un autre utilisateur
            if not task:
                return "Tâche introuvable ou accès interdit", 403

            # Si le formulaire de modification est envoyé
            if request.method == "POST":

                title = request.form["title"]
                description = request.form["description"]
                status = request.form["status"]

                cursor.execute(
                    """
                    UPDATE tasks
                    SET title = %s,
                        description = %s,
                        status = %s
                    WHERE id = %s AND user_id = %s
                    """,
                    (
                        title,
                        description,
                        status,
                        task_id,
                        session["user_id"]
                    )
                )

                connection.commit()

                return redirect(url_for("tasks"))

    finally:
        connection.close()

    # Afficher le formulaire avec les valeurs actuelles de la tâche
    return f"""
        <h1>Modifier la tâche</h1>

        <form method="POST">

            <label>Titre :</label>
            <input
                type="text"
                name="title"
                value="{task['title']}"
                required
            >

            <br><br>

            <label>Description :</label>
            <textarea name="description">{task['description'] or ''}</textarea>

            <br><br>

            <label>État :</label>
            <select name="status">
                <option value="a_faire">À faire</option>
                <option value="en_cours">En cours</option>
                <option value="terminee">Terminée</option>
            </select>

            <br><br>

            <button type="submit">Enregistrer</button>

        </form>
    """


# Supprimer une tâche appartenant à l'utilisateur connecté
@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
def delete_task(task_id):

    # Refuser l'accès si aucun utilisateur n'est connecté
    if not login_required():
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Supprimer uniquement si la tâche appartient
            # à l'utilisateur actuellement connecté
            cursor.execute(
                """
                DELETE FROM tasks
                WHERE id = %s AND user_id = %s
                """,
                (task_id, session["user_id"])
            )

        connection.commit()

    finally:
        connection.close()

    return redirect(url_for("tasks"))


# Afficher la liste des utilisateurs pour l'administrateur
@app.route("/admin/users")
def admin_users():

    # Refuser l'accès si aucun utilisateur n'est connecté
    if not login_required():
        return redirect(url_for("login"))

    # Refuser l'accès si l'utilisateur n'est pas administrateur
    if not admin_required():
        return "Accès interdit : administrateur uniquement", 403

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Récupérer les utilisateurs enregistrés
            cursor.execute(
                """
                SELECT id, username, role
                FROM users
                ORDER BY id
                """
            )

            users = cursor.fetchall()

    finally:
        connection.close()

    # Construire une page HTML simple
    html = "<h1>Administration des utilisateurs</h1>"
    html += "<ul>"

    for user in users:

        html += (
            f"<li>"
            f"ID : {user['id']} - "
            f"Utilisateur : {user['username']} - "
            f"Rôle actuel : {user['role']} "

            f"<form action='/admin/users/{user['id']}/role' "
            f"method='POST' style='display:inline;'>"

            f"<select name='role'>"
            f"<option value='user'>user</option>"
            f"<option value='admin'>admin</option>"
            f"</select>"

            f"<button type='submit'>Changer le rôle</button>"
            f"</form>"
            f"<form action='/admin/users/{user['id']}/delete' "
            f"method='POST' style='display:inline;'>"

            f"<button type='submit'>Supprimer</button>"
            f"</form>"

            f"</li>"
        )

    html += "</ul>"

    return html


# Modifier le rôle d'un utilisateur
@app.route("/admin/users/<int:user_id>/role", methods=["POST"])
def admin_change_role(user_id):

    # Refuser l'accès si l'utilisateur n'est pas administrateur
    if not admin_required():
        return "Accès interdit : administrateur uniquement", 403

    # Récupérer le nouveau rôle envoyé par le formulaire
    new_role = request.form["role"]

    # Accepter uniquement les deux rôles prévus
    if new_role not in ["user", "admin"]:
        return "Rôle invalide", 400

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Modifier le rôle de l'utilisateur choisi
            cursor.execute(
                """
                UPDATE users
                SET role = %s
                WHERE id = %s
                """,
                (new_role, user_id)
            )

        connection.commit()

    finally:
        connection.close()

    # Revenir à la liste des utilisateurs
    return redirect(url_for("admin_users"))


# Supprimer un utilisateur depuis l'interface administrateur
@app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
def admin_delete_user(user_id):

    # Refuser l'accès si l'utilisateur n'est pas administrateur
    if not admin_required():
        return "Accès interdit : administrateur uniquement", 403

    # Empêcher l'administrateur de supprimer son propre compte
    if user_id == session["user_id"]:
        return "Impossible de supprimer son propre compte administrateur", 400

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Supprimer l'utilisateur choisi
            cursor.execute(
                """
                DELETE FROM users
                WHERE id = %s
                """,
                (user_id,)
            )

        connection.commit()

    finally:
        connection.close()

    # Revenir à la liste des utilisateurs
    return redirect(url_for("admin_users"))


# Afficher toutes les tâches de tous les utilisateurs (administrateur uniquement)
@app.route("/admin/tasks")
def admin_tasks():

    # Refuser l'accès si aucun utilisateur n'est connecté
    if not login_required():
        return redirect(url_for("login"))

    # Refuser l'accès si l'utilisateur n'est pas administrateur
    if not admin_required():
        return "Accès interdit : administrateur uniquement", 403

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Pas de filtre sur user_id : l'administrateur voit toutes les tâches.
            # Le JOIN permet d'afficher le nom du propriétaire de chaque tâche.
            cursor.execute(
                """
                SELECT tasks.id, tasks.title, tasks.description,
                       tasks.status, users.username
                FROM tasks
                JOIN users ON tasks.user_id = users.id
                ORDER BY tasks.id DESC
                """
            )

            all_tasks = cursor.fetchall()

    finally:
        connection.close()

    # Construire une page HTML simple
    html = "<h1>Toutes les tâches</h1>"

    if not all_tasks:
        html += "<p>Aucune tâche.</p>"

    else:
        html += "<ul>"

        for task in all_tasks:
            html += (
                f"<li>"
                f"<strong>{task['title']}</strong> - "
                f"{task['description']} - "
                f"État : {task['status']} - "
                f"Propriétaire : {task['username']}"
                f"</li>"
            )

        html += "</ul>"

    return html


# Point d'entrée de l'application
if __name__ == "__main__":

    # Initialiser les tables au démarrage
    init_db()

    # Démarrer Flask
    app.run(host="0.0.0.0", port=5000)
