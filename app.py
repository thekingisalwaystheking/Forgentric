
import csv
import io
import os
import secrets
import sqlite3
from datetime import date, timedelta
from functools import wraps
from pathlib import Path

import click
from flask import (
    Flask, Response, abort, current_app, flash, g, jsonify, redirect, render_template,
    request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

STATUSES = {"todo": "To do", "doing": "In progress", "done": "Done"}
PRIORITIES = {"low": "Low", "medium": "Medium", "high": "High"}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=str(Path(app.instance_path) / "devquest.sqlite"),
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("DEVQUEST_HTTPS") == "1",
        MAX_CONTENT_LENGTH=128 * 1024,
    )
    if test_config:
        app.config.update(test_config)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    if not app.config["SECRET_KEY"]:
        secret = Path(app.instance_path) / "secret.key"
        try:
            with secret.open("x", encoding="utf-8") as handle:
                handle.write(secrets.token_hex(32))
            if os.name != "nt":
                secret.chmod(0o600)
        except FileExistsError:
            pass
        app.config["SECRET_KEY"] = secret.read_text(encoding="utf-8").strip()

    @app.before_request
    def load_request():
        g.app_database = app.config["DATABASE"]
        g.user = None
        if session.get("user_id"):
            g.user = get_db().execute(
                "SELECT id, username FROM users WHERE id = ?", (session["user_id"],)
            ).fetchone()
            if g.user is None:
                session.clear()
        if request.method == "POST":
            expected = session.get("csrf", "")
            supplied = request.form.get("csrf_token", "")
            if not expected or not supplied.isascii() or not secrets.compare_digest(expected, supplied):
                abort(400, "Your form expired. Refresh the page and try again.")
        for value in (request.view_args or {}).values():
            if isinstance(value, int) and not 0 < value <= 9223372036854775807:
                abort(404)

    @app.teardown_appcontext
    def close_db(error=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.after_request
    def response_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.context_processor
    def context():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(24)
        sidebar_projects = []
        if g.get("user"):
            sidebar_projects = get_db().execute(
                "SELECT id, title FROM projects WHERE user_id = ? AND archived = 0 "
                "ORDER BY id DESC LIMIT 5", (g.user["id"],)
            ).fetchall()
        return dict(csrf_token=session["csrf"], statuses=STATUSES,
                    priorities=PRIORITIES, sidebar_projects=sidebar_projects,
                    today=date.today().isoformat())

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                if request.accept_mimetypes.best == "application/json":
                    return jsonify(error="Please sign in again."), 401
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapped

    def own_project(project_id):
        if not 0 < project_id <= 9223372036854775807:
            abort(404)
        project = get_db().execute(
            "SELECT * FROM projects WHERE id = ? AND user_id = ?",
            (project_id, g.user["id"]),
        ).fetchone()
        if project is None:
            abort(404)
        return project

    def own_task(task_id):
        task = get_db().execute(
            "SELECT tasks.* FROM tasks JOIN projects ON projects.id = tasks.project_id "
            "WHERE tasks.id = ? AND projects.user_id = ?", (task_id, g.user["id"])
        ).fetchone()
        if task is None:
            abort(404)
        return task

    def task_query():
        query = (
            "SELECT tasks.*, projects.title AS project_title, projects.archived, "
            "milestones.title AS milestone_title FROM tasks "
            "JOIN projects ON projects.id = tasks.project_id "
            "LEFT JOIN milestones ON milestones.id = tasks.milestone_id "
            "WHERE projects.user_id = ?"
        )
        return query, [g.user["id"]]

    def valid_date(value):
        value = (value or "").strip()
        if not value:
            return None
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            raise ValueError("Please enter a valid date.") from None
        if parsed.isoformat() != value:
            raise ValueError("Dates must use YYYY-MM-DD.")
        return value

    def field(name, limit, required=False):
        value = request.form.get(name, "").strip()
        if required and not value:
            raise ValueError(f"Please enter a {name.replace('_', ' ')}.")
        if len(value) > limit:
            raise ValueError(f"{name.title()} must be {limit} characters or fewer.")
        return value

    def project_form(project=None):
        if request.method == "POST":
            try:
                title = field("title", 100, True)
                description = field("description", 3000)
                engine = field("engine", 50) or "Other"
                due_date = valid_date(request.form.get("due_date"))
                archived = int(request.form.get("archived") == "1")
                with get_db() as db:
                    if project:
                        db.execute(
                            "UPDATE projects SET title=?, description=?, engine=?, "
                            "due_date=?, archived=? WHERE id=? AND user_id=?",
                            (title, description, engine, due_date, archived,
                             project["id"], g.user["id"]),
                        )
                        project_id = project["id"]
                    else:
                        project_id = db.execute(
                            "INSERT INTO projects(user_id,title,description,engine,due_date) "
                            "VALUES (?,?,?,?,?)",
                            (g.user["id"], title, description, engine, due_date),
                        ).lastrowid
                flash("Project saved.", "success")
                return redirect(url_for("project_detail", project_id=project_id))
            except ValueError as error:
                flash(str(error), "error")
                return render_template("project_form.html", project=project,
                                       values=request.form), 400
        return render_template("project_form.html", project=project, values=dict(project) if project else {})

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.user:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            confirmation = request.form.get("confirmation", "")
            error = None
            if not 3 <= len(username) <= 30 or not all(
                char.isascii() and (char.isalnum() or char in "_-") for char in username
            ):
                error = "Use 3–30 letters, numbers, underscores or hyphens for your username."
            elif not 8 <= len(password) <= 200:
                error = "Use a password with 8–200 characters."
            elif password != confirmation:
                error = "The passwords do not match."
            if error is None:
                try:
                    with get_db() as db:
                        user_id = db.execute(
                            "INSERT INTO users(username,password_hash) VALUES (?,?)",
                            (username, generate_password_hash(password)),
                        ).lastrowid
                    session.clear()
                    session["user_id"] = user_id
                    return redirect(url_for("dashboard"))
                except sqlite3.IntegrityError:
                    error = "That username is already taken."
            flash(error, "error")
            return render_template("auth.html", register=True), 400
        return render_template("auth.html", register=True)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            user = get_db().execute(
                "SELECT * FROM users WHERE username = ?",
                (request.form.get("username", "").strip(),),
            ).fetchone()
            if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
                session.clear()
                session["user_id"] = user["id"]
                return redirect(url_for("dashboard"))
            flash("The username or password is incorrect.", "error")
            return render_template("auth.html", register=False), 400
        return render_template("auth.html", register=False)

    @app.post("/logout")
    @login_required
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    @login_required
    def dashboard():
        projects = get_db().execute(
            "SELECT projects.*, COUNT(tasks.id) AS task_count, "
            "COALESCE(SUM(tasks.status='done'),0) AS done_count FROM projects "
            "LEFT JOIN tasks ON tasks.project_id=projects.id "
            "WHERE projects.user_id=? AND projects.archived=0 GROUP BY projects.id "
            "ORDER BY projects.id DESC", (g.user["id"],)
        ).fetchall()
        query, params = task_query()
        active = get_db().execute(query + " AND projects.archived=0 ORDER BY tasks.id DESC", params).fetchall()
        completed = sum(task["status"] == "done" for task in active)
        upcoming = sorted(
            [task for task in active if task["due_date"] and task["status"] != "done"],
            key=lambda task: task["due_date"],
        )[:5]
        return render_template(
            "dashboard.html", projects=projects, tasks=active[:5], upcoming=upcoming,
            total=len(active), completed=completed,
            doing=sum(task["status"] == "doing" for task in active),
            progress=round(100 * completed / len(active)) if active else 0,
        )

    @app.get("/projects")
    @login_required
    def projects():
        q = request.args.get("q", "").strip()[:200]
        archived = int(request.args.get("archived") == "1")
        rows = get_db().execute(
            "SELECT projects.*, COUNT(tasks.id) AS task_count, "
            "COALESCE(SUM(tasks.status='done'),0) AS done_count FROM projects "
            "LEFT JOIN tasks ON tasks.project_id=projects.id "
            "WHERE projects.user_id=? AND projects.archived=? AND projects.title LIKE ? "
            "GROUP BY projects.id ORDER BY projects.id DESC",
            (g.user["id"], archived, f"%{q}%"),
        ).fetchall()
        return render_template("projects.html", projects=rows, q=q, archived=archived)

    @app.route("/projects/new", methods=["GET", "POST"])
    @login_required
    def project_new():
        return project_form()

    @app.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
    @login_required
    def project_edit(project_id):
        return project_form(own_project(project_id))

    @app.get("/projects/<int:project_id>")
    @login_required
    def project_detail(project_id):
        project = own_project(project_id)
        query, params = task_query()
        rows = get_db().execute(
            query + " AND tasks.project_id=? ORDER BY "
            "CASE tasks.priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END, "
            "tasks.due_date IS NULL, tasks.due_date, tasks.id DESC", params + [project_id],
        ).fetchall()
        milestones = get_db().execute(
            "SELECT milestones.*, COUNT(tasks.id) AS task_count, "
            "COALESCE(SUM(tasks.status='done'),0) AS done_count FROM milestones "
            "LEFT JOIN tasks ON tasks.milestone_id=milestones.id "
            "WHERE milestones.project_id=? GROUP BY milestones.id "
            "ORDER BY milestones.due_date IS NULL, milestones.due_date, milestones.id",
            (project_id,),
        ).fetchall()
        return render_template("board.html", project=project, tasks=rows, milestones=milestones)

    @app.post("/projects/<int:project_id>/delete")
    @login_required
    def project_delete(project_id):
        own_project(project_id)
        with get_db() as db:
            db.execute("DELETE FROM projects WHERE id=?", (project_id,))
        flash("Project and its tasks deleted.", "success")
        return redirect(url_for("projects"))

    @app.get("/tasks")
    @login_required
    def tasks():
        query, params = task_query()
        filters = {key: request.args.get(key, "").strip()[:200] for key in ("q", "status", "priority", "project")}
        query += " AND projects.archived=0"
        if filters["q"]:
            query += " AND (tasks.title LIKE ? OR tasks.description LIKE ?)"
            params += [f"%{filters['q']}%"] * 2
        for key, allowed in (("status", STATUSES), ("priority", PRIORITIES)):
            if filters[key] in allowed:
                query += f" AND tasks.{key}=?"
                params.append(filters[key])
        if filters["project"].isascii() and filters["project"].isdecimal() and len(filters["project"]) <= 18:
            query += " AND tasks.project_id=?"
            params.append(int(filters["project"]))
        rows = get_db().execute(query + " ORDER BY tasks.due_date IS NULL, tasks.due_date, tasks.id DESC", params).fetchall()
        project_rows = get_db().execute(
            "SELECT id,title FROM projects WHERE user_id=? AND archived=0 ORDER BY title", (g.user["id"],)
        ).fetchall()
        return render_template("tasks.html", tasks=rows, filters=filters, projects=project_rows)

    def task_form(task=None):
        db = get_db()
        projects = db.execute("SELECT * FROM projects WHERE user_id=? ORDER BY archived,title", (g.user["id"],)).fetchall()
        milestones = db.execute(
            "SELECT milestones.* FROM milestones JOIN projects ON projects.id=milestones.project_id "
            "WHERE projects.user_id=? ORDER BY milestones.title", (g.user["id"],)
        ).fetchall()
        values = dict(task) if task else {"project_id": request.args.get("project", ""), "status": "todo", "priority": "medium"}
        if request.method == "POST":
            values = request.form.to_dict()
            try:
                title = field("title", 160, True)
                description = field("description", 5000)
                try:
                    project_id = int(request.form.get("project_id", ""))
                except ValueError:
                    raise ValueError("Please choose a project.") from None
                own_project(project_id)
                status = request.form.get("status", "todo")
                priority = request.form.get("priority", "medium")
                if status not in STATUSES or priority not in PRIORITIES:
                    raise ValueError("Please choose a valid status and priority.")
                due_date = valid_date(request.form.get("due_date"))
                milestone_id = None
                if request.form.get("milestone_id"):
                    try:
                        milestone_id = int(request.form["milestone_id"])
                    except ValueError:
                        raise ValueError("Please choose a valid milestone.") from None
                    if not 0 < milestone_id <= 9223372036854775807:
                        raise ValueError("Please choose a valid milestone.")
                    if not db.execute(
                        "SELECT id FROM milestones WHERE id=? AND project_id=?", (milestone_id, project_id)
                    ).fetchone():
                        raise ValueError("That milestone does not belong to this project.")
                with db:
                    data = (project_id, milestone_id, title, description, status, priority, due_date)
                    if task:
                        db.execute(
                            "UPDATE tasks SET project_id=?,milestone_id=?,title=?,description=?,"
                            "status=?,priority=?,due_date=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                            data + (task["id"],),
                        )
                    else:
                        db.execute(
                            "INSERT INTO tasks(project_id,milestone_id,title,description,status,priority,due_date) "
                            "VALUES (?,?,?,?,?,?,?)", data,
                        )
                flash("Task saved.", "success")
                return redirect(url_for("project_detail", project_id=project_id))
            except ValueError as error:
                flash(str(error), "error")
                return render_template("task_form.html", task=task, values=values,
                                       projects=projects, milestones=milestones), 400
        return render_template("task_form.html", task=task, values=values, projects=projects, milestones=milestones)

    @app.route("/tasks/new", methods=["GET", "POST"])
    @login_required
    def task_new():
        return task_form()

    @app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
    @login_required
    def task_edit(task_id):
        return task_form(own_task(task_id))

    @app.post("/tasks/<int:task_id>/status")
    @login_required
    def task_status(task_id):
        task = own_task(task_id)
        status = request.form.get("status")
        if status not in STATUSES:
            abort(400, "Invalid task status.")
        with get_db() as db:
            db.execute("UPDATE tasks SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (status, task_id))
        if request.accept_mimetypes.best == "application/json":
            return jsonify(ok=True, status=status)
        return redirect(url_for("project_detail", project_id=task["project_id"]))

    @app.post("/tasks/<int:task_id>/delete")
    @login_required
    def task_delete(task_id):
        task = own_task(task_id)
        with get_db() as db:
            db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        flash("Task deleted.", "success")
        return redirect(url_for("project_detail", project_id=task["project_id"]))

    def milestone_form(project, milestone=None):
        values = dict(milestone) if milestone else {}
        if request.method == "POST":
            values = request.form
            try:
                title = field("title", 100, True)
                due_date = valid_date(request.form.get("due_date"))
                with get_db() as db:
                    if milestone:
                        db.execute("UPDATE milestones SET title=?,due_date=? WHERE id=?", (title, due_date, milestone["id"]))
                    else:
                        db.execute("INSERT INTO milestones(project_id,title,due_date) VALUES (?,?,?)", (project["id"], title, due_date))
                flash("Milestone saved.", "success")
                return redirect(url_for("project_detail", project_id=project["id"]))
            except ValueError as error:
                flash(str(error), "error")
                return render_template("milestone_form.html", project=project, milestone=milestone, values=values), 400
        return render_template("milestone_form.html", project=project, milestone=milestone, values=values)

    @app.route("/projects/<int:project_id>/milestones/new", methods=["GET", "POST"])
    @login_required
    def milestone_new(project_id):
        return milestone_form(own_project(project_id))

    @app.route("/milestones/<int:milestone_id>/edit", methods=["GET", "POST"])
    @login_required
    def milestone_edit(milestone_id):
        milestone = get_db().execute("SELECT * FROM milestones WHERE id=?", (milestone_id,)).fetchone()
        if milestone is None:
            abort(404)
        return milestone_form(own_project(milestone["project_id"]), milestone)

    @app.post("/milestones/<int:milestone_id>/delete")
    @login_required
    def milestone_delete(milestone_id):
        milestone = get_db().execute("SELECT * FROM milestones WHERE id=?", (milestone_id,)).fetchone()
        if milestone is None:
            abort(404)
        own_project(milestone["project_id"])
        with get_db() as db:
            db.execute("DELETE FROM milestones WHERE id=?", (milestone_id,))
        flash("Milestone removed. Its tasks have been kept.", "success")
        return redirect(url_for("project_detail", project_id=milestone["project_id"]))

    @app.get("/export.csv")
    @login_required
    def export_csv():
        query, params = task_query()
        if request.args.get("project"):
            try:
                project_id = int(request.args["project"])
            except ValueError:
                abort(400)
            own_project(project_id)
            query += " AND tasks.project_id=?"
            params.append(project_id)
        rows = get_db().execute(query + " ORDER BY tasks.project_id,tasks.id", params).fetchall()
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(["Project", "Task", "Description", "Status", "Priority", "Due date", "Milestone"])
        for task in rows:
            values = [task["project_title"], task["title"], task["description"],
                      STATUSES[task["status"]], PRIORITIES[task["priority"]],
                      task["due_date"] or "", task["milestone_title"] or ""]
            writer.writerow(["'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value for value in values])
        return Response(stream.getvalue(), mimetype="text/csv", headers={
            "Content-Disposition": "attachment; filename=devquest-tasks.csv"
        })

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def error_page(error):
        return render_template("error.html", error=error), error.code

    @app.cli.command("seed-demo")
    def seed_demo():
        """Create a separate demo account without replacing any existing data."""
        db = get_db()
        if db.execute("SELECT id FROM users WHERE username='demo'").fetchone():
            click.echo("The demo account already exists. No data was changed.")
            return
        with db:
            user_id = db.execute("INSERT INTO users(username,password_hash) VALUES (?,?)", ("demo", generate_password_hash("DevQuestDemo!2026"))).lastrowid
            p1 = db.execute("INSERT INTO projects(user_id,title,description,engine,due_date) VALUES (?,?,?,?,?)", (user_id, "Cultivation World", "An exploration and progression game. Build a first playable slice before expanding the world.", "Roblox", (date.today()+timedelta(days=21)).isoformat())).lastrowid
            p2 = db.execute("INSERT INTO projects(user_id,title,description,engine) VALUES (?,?,?,?)", (user_id, "Ranked Arena UI", "Make rank progression clear, readable and satisfying.", "Interface design")).lastrowid
            m1 = db.execute("INSERT INTO milestones(project_id,title,due_date) VALUES (?,?,?)", (p1, "First playable village", (date.today()+timedelta(days=10)).isoformat())).lastrowid
            samples = [
                (p1, m1, "Block out the starting village", "Keep the route between the spawn and training area clear.", "done", "high", 1),
                (p1, m1, "Build the meditation loop", "Prototype the interaction, feedback and progress indicator.", "doing", "high", 2),
                (p1, m1, "Polish movement and camera", "Test at different speeds and check tight corners.", "todo", "medium", 4),
                (p1, None, "Plan three exploration rewards", "Write down the reward and discovery moment for each area.", "todo", "low", 7),
                (p2, None, "Sketch the rank screen", "Try a large rank badge with rewards behind a separate tab.", "done", "medium", None),
                (p2, None, "Test badge readability", "Compare the badges at full size and at 32 pixels.", "doing", "high", 3),
            ]
            for project_id, milestone_id, title, description, status, priority, days in samples:
                due = (date.today()+timedelta(days=days)).isoformat() if days else None
                db.execute("INSERT INTO tasks(project_id,milestone_id,title,description,status,priority,due_date) VALUES (?,?,?,?,?,?,?)", (project_id, milestone_id, title, description, status, priority, due))
        click.echo("Demo ready. Username: demo | Password: DevQuestDemo!2026")

    with app.app_context():
        g.app_database = app.config["DATABASE"]
        get_db().executescript(Path(app.root_path, "schema.sql").read_text(encoding="utf-8"))
    return app


if __name__ == "__main__":
    create_app().run()
