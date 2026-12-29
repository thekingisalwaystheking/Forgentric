
import csv
import io
import json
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
from advanced import install, preferences, record
from dashboard_tools import WIDGETS, DEFAULT_WIDGETS, parse_command, valid_time, weekly_data
from staff import install_staff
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
    # Forgentric 2.0: collaborative workspaces and public product experience.
    # Original application and data model retained.
    data_dir = os.environ.get("FORGENTRIC_DATA_DIR") or os.environ.get("DEVQUEST_DATA_DIR")
    app = Flask(__name__, instance_relative_config=True,
                instance_path=str(Path(data_dir).expanduser().resolve()) if data_dir else None)
    legacy_db = Path(app.instance_path) / "devquest.sqlite"
    database = Path(app.instance_path) / "forgentric.sqlite"
    if legacy_db.exists() and not database.exists():
        database = legacy_db
    app.config.from_mapping(
        DATABASE=str(database),
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("FORGENTRIC_HTTPS", os.environ.get("DEVQUEST_HTTPS")) == "1",
        MAX_CONTENT_LENGTH=128 * 1024,
        TRUSTED_HOSTS=(os.environ.get("FORGENTRIC_TRUSTED_HOSTS") or os.environ.get("DEVQUEST_TRUSTED_HOSTS") or "").split(",") if (os.environ.get("FORGENTRIC_TRUSTED_HOSTS") or os.environ.get("DEVQUEST_TRUSTED_HOSTS")) else None,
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
        if request.endpoint == "studio_upload":
            request.max_content_length = 6 * 1024 * 1024
            request.max_form_memory_size = 256 * 1024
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
                "SELECT id, title FROM projects WHERE " + access_sql() + " AND archived = 0 " +
                (" AND team_id IS NULL " if request.endpoint=="projects" and request.args.get("scope")=="personal" else "") +
                " ORDER BY id DESC LIMIT 5", access_params()
            ).fetchall()
        return dict(csrf_token=session["csrf"], statuses=STATUSES,
                    priorities=PRIORITIES, sidebar_projects=sidebar_projects,
                    today=date.today().isoformat(), workspace_teams=my_teams() if g.get("user") else [], prefs=preferences(get_db(),g.user["id"]) if g.get("user") else {"theme":"emerald","accent":"default","density":"comfortable","motion":"system","reminder_days":7})

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                if request.accept_mimetypes.best == "application/json":
                    return jsonify(error="Please sign in again."), 401
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapped

    # Read access is granted only to the owner or an accepted team member.
    # Editing content requires editor/owner access; project settings stay owner-only.
    def access_sql(edit=False):
        role_filter = " AND member.role IN ('owner','editor')" if edit else ""
        return ("(projects.user_id=? OR EXISTS (SELECT 1 FROM team_members member "
                "WHERE member.team_id=projects.team_id AND member.user_id=?" + role_filter + "))")

    def access_params():
        return [g.user["id"], g.user["id"]]

    def team_role(team_id):
        if not team_id:
            return None
        row = get_db().execute("SELECT role FROM team_members WHERE team_id=? AND user_id=?",
                               (team_id, g.user["id"])).fetchone()
        return row["role"] if row else None

    def editable(project):
        return project["user_id"] == g.user["id"] or team_role(project["team_id"]) in ("owner", "editor")

    def accessible_project(project_id, edit=False):
        if not 0 < project_id <= 9223372036854775807:
            abort(404)
        project = get_db().execute(
            "SELECT projects.*, teams.name AS team_name FROM projects LEFT JOIN teams "
            "ON teams.id=projects.team_id WHERE projects.id=? AND " + access_sql(),
            [project_id] + access_params()).fetchone()
        if project is None:
            abort(404)
        if edit and not editable(project):
            abort(403)
        return project

    def own_project(project_id):
        project = accessible_project(project_id)
        if project["user_id"] != g.user["id"]:
            abort(403)
        return project

    def own_task(task_id):
        task = get_db().execute("SELECT tasks.* FROM tasks JOIN projects ON projects.id=tasks.project_id "
                                "WHERE tasks.id=? AND " + access_sql(), [task_id] + access_params()).fetchone()
        if task is None:
            abort(404)
        accessible_project(task["project_id"], edit=True)
        return task

    def my_teams(writable=False):
        return get_db().execute(
            "SELECT teams.*, team_members.role FROM teams JOIN team_members ON team_members.team_id=teams.id "
            "WHERE team_members.user_id=?" + (" AND team_members.role IN ('owner','editor')" if writable else "") +
            " ORDER BY teams.name", (g.user["id"],)).fetchall()

    def task_query():
        query = (
            "SELECT tasks.*, projects.title AS project_title, projects.archived, "
            "milestones.title AS milestone_title, teams.name AS team_name, "
            "users.username AS assignee_name, projects.user_id AS owner_id, "
            "projects.team_id, (projects.user_id=? OR EXISTS (SELECT 1 FROM team_members em "
            "WHERE em.team_id=projects.team_id AND em.user_id=? AND em.role IN ('owner','editor'))) AS can_edit "
            "FROM tasks JOIN projects ON projects.id=tasks.project_id "
            "LEFT JOIN milestones ON milestones.id=tasks.milestone_id "
            "LEFT JOIN teams ON teams.id=projects.team_id LEFT JOIN users ON users.id=tasks.assignee_id "
            "WHERE " + access_sql()
        )
        return query, access_params() + access_params()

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
                team_id = None
                raw_team = request.form.get("team_id", str(project["team_id"] or "") if project else "")
                if raw_team:
                    if not raw_team.isascii() or not raw_team.isdecimal() or len(raw_team) > 18:
                        raise ValueError("Choose a valid team.")
                    team_id = int(raw_team)
                    if team_role(team_id) not in ("owner", "editor"):
                        raise ValueError("Choose a team where you can share projects.")
                template = request.form.get("template", "blank")
                templates = {
                    "blank": (), "game": ("Design gameplay loop","Prototype controls","Build first level","Playtest and polish","Prepare release"),
                    "web": ("Define requirements","Build backend and data model","Create user interface","Test accessibility and security","Deploy"),
                    "software": ("Define requirements","Prototype core feature","Implement features","Automated tests","Package release")
                }
                if template not in templates: raise ValueError("Invalid project template.")
                with get_db() as db:
                    if project:
                        db.execute(
                            "UPDATE projects SET title=?, description=?, engine=?, "
                            "due_date=?, archived=?, team_id=? WHERE id=? AND user_id=?",
                            (title, description, engine, due_date, archived, team_id,
                             project["id"], g.user["id"]),
                        )
                        project_id = project["id"]
                        if project["team_id"] != team_id:
                            db.execute("UPDATE tasks SET assignee_id=NULL WHERE project_id=?", (project_id,))
                            db.execute("DELETE FROM staff_reviews WHERE task_id IN (SELECT id FROM tasks WHERE project_id=?)",(project_id,))
                            db.execute("DELETE FROM staff_time WHERE task_id IN (SELECT id FROM tasks WHERE project_id=?)",(project_id,))
                    else:
                        project_id = db.execute(
                            "INSERT INTO projects(user_id,title,description,engine,due_date,team_id) "
                            "VALUES (?,?,?,?,?,?)",
                            (g.user["id"], title, description, engine, due_date, team_id),
                        ).lastrowid
                        for title_seed in templates[template]:
                            db.execute("INSERT INTO milestones(project_id,title) VALUES(?,?)",(project_id,title_seed))
                    record(db,project_id,"Project updated" if project else "Project created",title)
                flash("Project saved.", "success")
                return redirect(url_for("project_detail", project_id=project_id))
            except ValueError as error:
                flash(str(error), "error")
                return render_template("project_form.html", project=project,
                                       values=request.form, teams=my_teams(True)), 400
        return render_template("project_form.html", project=project, values=dict(project) if project else {"team_id": request.args.get("team", "")}, teams=my_teams(True))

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

    @app.get("/about")
    def about():
        return render_template("landing.html", about=True)

    def dashboard_widget_keys():
        row = get_db().execute("SELECT widgets FROM dashboard_widgets WHERE user_id=?", (g.user["id"],)).fetchone()
        if not row:
            return DEFAULT_WIDGETS[:]
        try:
            keys = json.loads(row["widgets"])
            if isinstance(keys, list) and all(isinstance(k,str) and k in WIDGETS for k in keys):
                return list(dict.fromkeys(keys))
        except (ValueError, TypeError):
            pass
        return DEFAULT_WIDGETS[:]

    def writable_dashboard_projects():
        return get_db().execute("SELECT id,title FROM projects WHERE archived=0 AND "+access_sql(True)+" ORDER BY title", access_params()).fetchall()

    @app.route("/dashboard/widgets", methods=["GET","POST"])
    @login_required
    def dashboard_widgets():
        if request.method == "POST":
            keys = request.form.getlist("widget")
            if request.form.get("reset") == "1":
                keys = DEFAULT_WIDGETS[:]
            if len(keys)!=len(set(keys)) or any(k not in WIDGETS for k in keys):
                abort(400,"Invalid widget selection.")
            with get_db() as db:
                db.execute("INSERT INTO dashboard_widgets(user_id,widgets) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET widgets=excluded.widgets", (g.user["id"],json.dumps(keys)))
            flash("Dashboard widgets saved.","success")
            return redirect(url_for("dashboard"))
        keys = dashboard_widget_keys()
        return render_template("dashboard_widgets.html", widget_defs=WIDGETS, widget_order=keys+[k for k in WIDGETS if k not in keys], selected=keys)

    @app.post("/dashboard/command/preview")
    @login_required
    def dashboard_command_preview():
        try:
            projects = writable_dashboard_projects()
            if not projects: raise ValueError("Create an editable project before adding tasks.")
            command = field("command",1200,True)
            local_day = date.fromisoformat(valid_date(request.form.get("local_day")) or date.today().isoformat())
            if abs((local_day-date.today()).days)>1: local_day=date.today()
            return jsonify(tasks=parse_command(command, projects, local_day))
        except ValueError as error:
            return jsonify(error=str(error)),400

    @app.post("/dashboard/command/save")
    @login_required
    def dashboard_command_save():
        try:
            drafts=json.loads(request.form.get("tasks",""))
            if not isinstance(drafts,list) or not 1<=len(drafts)<=12: raise ValueError("Choose between 1 and 12 tasks.")
            db=get_db()
            allowed={p["id"] for p in writable_dashboard_projects()}
            validated=[]
            for draft in drafts:
                if not isinstance(draft,dict): raise ValueError("Invalid task.")
                title=draft.get("title","")
                if not isinstance(title,str) or not 1<=len(title.strip())<=160: raise ValueError("Each task needs a title of 1–160 characters.")
                project_id=int(draft.get("project_id",""))
                if project_id not in allowed: raise ValueError("Choose an active project where you can edit tasks.")
                priority=draft.get("priority","medium")
                if priority not in PRIORITIES: raise ValueError("Choose a valid priority.")
                due=valid_date(draft.get("due_date"))
                at=valid_time(draft.get("scheduled_time"))
                if at and not due: raise ValueError("A scheduled time needs a date.")
                validated.append((project_id,title.strip(),priority,due,at))
            with db:
                for project_id,title,priority,due,at in validated:
                    db.execute("INSERT INTO tasks(project_id,title,priority,due_date,scheduled_time) VALUES(?,?,?,?,?)",(project_id,title,priority,due,at))
                    record(db,project_id,"Task created",title)
            flash(f"{len(validated)} task(s) added to your planner.","success")
            return jsonify(ok=True,count=len(validated))
        except (ValueError,TypeError,AttributeError,OverflowError) as error:
            return jsonify(error=str(error) if isinstance(error,ValueError) else "Invalid task details."),400

    @app.post("/dashboard/focus")
    @login_required
    def dashboard_focus():
        try:
            project_id=int(request.form.get("project_id",""))
            minutes=int(request.form.get("minutes",""))
            day=valid_date(request.form.get("day")) or date.today().isoformat()
            if not 1<=minutes<=1440 or day>date.today().isoformat(): raise ValueError("Enter 1–1,440 minutes and a date no later than today.")
            if project_id not in {p["id"] for p in writable_dashboard_projects()}: raise ValueError("Choose an editable active project.")
            with get_db() as db:
                db.execute("INSERT INTO focus_sessions(user_id,project_id,day,minutes,note) VALUES(?,?,?,?,?)",(g.user["id"],project_id,day,minutes,field("note",240)))
            flash("Focus session logged.","success")
        except ValueError as error:
            flash(str(error),"error")
        return redirect(url_for("dashboard"))

    @app.get("/")
    def dashboard():
        if not g.user:
            return render_template("landing.html", about=False)
        db=get_db()
        projects = db.execute(
            "SELECT projects.*, COUNT(tasks.id) AS task_count, "
            "COALESCE(SUM(tasks.status='done'),0) AS done_count FROM projects "
            "LEFT JOIN tasks ON tasks.project_id=projects.id "
            "WHERE " + access_sql() + " AND projects.archived=0 GROUP BY projects.id "
            "ORDER BY projects.id DESC", access_params()
        ).fetchall()
        query, params = task_query()
        active = db.execute(query + " AND projects.archived=0 ORDER BY tasks.id DESC", params).fetchall()
        completed = sum(task["status"] == "done" for task in active)
        upcoming = sorted([task for task in active if task["due_date"] and task["status"] != "done"],key=lambda task: task["due_date"])[:6]
        assigned = [t for t in active if t["assignee_id"] == g.user["id"] and t["status"] != "done"]
        now=date.today()
        try: selected_day=date.fromisoformat(request.args.get("day",now.isoformat()))
        except ValueError: selected_day=now
        if not date(1900,1,8)<=selected_day<=date(9999,12,23): selected_day=now
        # Keep the dashboard week centered on the selected day, with clear navigation.
        monday=selected_day-timedelta(days=selected_day.weekday())
        days=[dict(key=(monday+timedelta(days=i)).isoformat(),label=(monday+timedelta(days=i)).strftime("%a"),number=(monday+timedelta(days=i)).day) for i in range(7)]
        for day in days: day["count"]=sum(t["due_date"]==day["key"] and t["status"]!="done" for t in active)
        day_tasks=sorted([t for t in active if t["due_date"]==selected_day.isoformat()],key=lambda t:(t["status"]=="done",t["scheduled_time"] or "99:99",t["id"]))
        inbox=[t for t in active if not t["due_date"] and t["status"]!="done"][:5]
        overdue = sum(t["status"] != "done" and t["due_date"] and t["due_date"] < now.isoformat() for t in active if t["due_date"])
        chart_data=weekly_data(active,now,28)
        week=chart_data[-7:]
        max_week=max([1]+[max(d["created"],d["completed"]) for d in week])
        milestones=db.execute("SELECT milestones.*,projects.title AS project_title,COUNT(tasks.id) AS total,COALESCE(SUM(tasks.status='done'),0) AS done FROM milestones JOIN projects ON projects.id=milestones.project_id LEFT JOIN tasks ON tasks.milestone_id=milestones.id WHERE "+access_sql()+" AND projects.archived=0 GROUP BY milestones.id ORDER BY milestones.due_date IS NULL,milestones.due_date LIMIT 8",access_params()).fetchall()
        focus=db.execute("SELECT COALESCE(SUM(minutes),0) FROM focus_sessions JOIN projects ON projects.id=focus_sessions.project_id WHERE focus_sessions.user_id=? AND day BETWEEN ? AND ? AND projects.archived=0 AND "+access_sql(),[g.user["id"],(now-timedelta(days=6)).isoformat(),now.isoformat()]+access_params()).fetchone()[0]
        teams=my_teams()
        team_pulse=[]
        for team in teams:
            scoped=[t for t in active if t["team_id"]==team["id"]]
            finished=sum(t["status"]=="done" for t in scoped)
            team_pulse.append(dict(id=team["id"],name=team["name"],role=team["role"],total=len(scoped),done=finished,
                projects=sum(p["team_id"]==team["id"] for p in projects),
                overdue=sum(t["status"]!="done" and bool(t["due_date"]) and t["due_date"]<now.isoformat() for t in scoped),
                progress=round(100*finished/len(scoped)) if scoped else 0))
        activity_start=now-timedelta(days=27)
        activity_rows=db.execute("SELECT substr(project_activity.created_at,1,10) AS day,COUNT(*) AS count FROM project_activity JOIN projects ON projects.id=project_activity.project_id WHERE projects.archived=0 AND "+access_sql()+" AND project_activity.created_at>=? GROUP BY day",access_params()+[activity_start.isoformat()]).fetchall()
        counts={r["day"]:r["count"] for r in activity_rows}
        heatmap=[]
        for offset in range(28):
            day=activity_start+timedelta(days=offset)
            count=counts.get(day.isoformat(),0)
            heatmap.append(dict(day=day.strftime("%d %b"),count=count,level=0 if not count else 1 if count==1 else 2 if count<=3 else 3 if count<=6 else 4))
        priorities_count={p:sum(t["priority"]==p and t["status"]!="done" for t in active) for p in PRIORITIES}
        todo_count=sum(t["status"]=="todo" for t in active)
        doing_count=sum(t["status"]=="doing" for t in active)
        doing_end=round(100*(completed+doing_count)/len(active)) if active else 0
        return render_template(
            "dashboard.html", projects=projects, tasks=active[:6], upcoming=upcoming,
            assigned=assigned[:6], assigned_count=len(assigned), overdue=overdue,
            team_count=len(teams), shared_count=sum(p["team_id"] is not None for p in projects),
            total=len(active), completed=completed, doing=sum(t["status"]=="doing" for t in active),
            progress=round(100*completed/len(active)) if active else 0, widget_keys=dashboard_widget_keys(),
            writable_projects=writable_dashboard_projects(), week=week,max_week=max_week,chart_data=chart_data,
            days=days,selected_day=selected_day.isoformat(),selected_label=selected_day.strftime("%A, %d %B"),
            prev_week=(selected_day-timedelta(days=7)).isoformat(),next_week=(selected_day+timedelta(days=7)).isoformat(),
            day_tasks=day_tasks,day_done=sum(t["status"]=="done" for t in day_tasks),inbox=inbox,
            milestones=milestones,focus=focus, team_pulse=team_pulse,heatmap=heatmap,priorities_count=priorities_count,todo_count=todo_count,doing_end=doing_end,today_label=now.strftime("%A, %d %B %Y")
        )

    @app.get("/projects")
    @login_required
    def projects():
        q = request.args.get("q", "").strip()[:200]
        archived = int(request.args.get("archived") == "1")
        scope=request.args.get("scope","all")
        if scope not in ("all","personal"): abort(400)
        scope_sql=" AND projects.team_id IS NULL AND projects.user_id=?" if scope=="personal" else ""
        rows = get_db().execute(
            "SELECT projects.*, COUNT(tasks.id) AS task_count, "
            "COALESCE(SUM(tasks.status='done'),0) AS done_count FROM projects "
            "LEFT JOIN tasks ON tasks.project_id=projects.id "
            "WHERE " + access_sql() + " AND projects.archived=? AND projects.title LIKE ? " + scope_sql +
            " GROUP BY projects.id ORDER BY projects.id DESC",
            access_params() + [archived, f"%{q}%"] + ([g.user["id"]] if scope=="personal" else []),
        ).fetchall()
        return render_template("projects.html", projects=rows, q=q, archived=archived,scope=scope)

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
        project = accessible_project(project_id)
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
        return render_template("board.html", project=project, tasks=rows, milestones=milestones, can_edit=editable(project), is_owner=project["user_id"] == g.user["id"])

    @app.route("/projects/<int:project_id>/design", methods=["GET","POST"])
    @login_required
    def project_design(project_id):
        project = accessible_project(project_id)
        can_edit = editable(project)
        db = get_db()
        if request.method == "POST":
            if not can_edit:
                abort(403)
            try:
                keys = ("pitch", "core_loop", "platforms", "technical_plan", "release_plan")
                values = {key: field(key, 5000 if key != "platforms" else 200) for key in keys}
                with db:
                    db.execute("INSERT INTO project_designs(project_id,pitch,core_loop,platforms,technical_plan,release_plan) "
                               "VALUES (?,?,?,?,?,?) ON CONFLICT(project_id) DO UPDATE SET pitch=excluded.pitch,"
                               "core_loop=excluded.core_loop,platforms=excluded.platforms,technical_plan=excluded.technical_plan,"
                               "release_plan=excluded.release_plan,updated_at=CURRENT_TIMESTAMP",
                               (project_id, *(values[k] for k in keys)))
                    record(db,project_id,"Design plan updated",project["title"])
                flash("Design plan saved.", "success")
                return redirect(url_for("project_design",project_id=project_id))
            except ValueError as error:
                flash(str(error), "error")
                return render_template("design.html",project=project,can_edit=can_edit,values=request.form),400
        values = db.execute("SELECT * FROM project_designs WHERE project_id=?", (project_id,)).fetchone()
        return render_template("design.html",project=project,can_edit=can_edit,values=dict(values) if values else {})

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
            "SELECT id,title FROM projects WHERE " + access_sql() + " AND archived=0 ORDER BY title", access_params()
        ).fetchall()
        return render_template("tasks.html", tasks=rows, filters=filters, projects=project_rows)

    def task_form(task=None):
        db = get_db()
        projects = db.execute("SELECT * FROM projects WHERE " + access_sql(True) + " ORDER BY archived,title", access_params()).fetchall()
        milestones = db.execute(
            "SELECT milestones.* FROM milestones JOIN projects ON projects.id=milestones.project_id "
            "WHERE " + access_sql(True) + " ORDER BY milestones.title", access_params()
        ).fetchall()
        # Candidate assignees are listed only for editable projects; a selected
        # assignee is validated against the target workspace again on POST.
        assignees = []
        for pr in projects:
            if pr["team_id"]:
                members = db.execute("SELECT users.id, users.username FROM users JOIN team_members "
                                     "ON users.id=team_members.user_id WHERE team_members.team_id=? "
                                     "AND team_members.role IN ('owner','editor') ORDER BY username",
                                     (pr["team_id"],)).fetchall()
            else:
                members = db.execute("SELECT id,username FROM users WHERE id=?", (pr["user_id"],)).fetchall()
            assignees.extend({"project_id": pr["id"], "id": m["id"], "username": m["username"]} for m in members)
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
                target_project = accessible_project(project_id, edit=True)
                if task and task["project_id"] != project_id:
                    source_project = accessible_project(task["project_id"], edit=True)
                    if source_project["team_id"] != target_project["team_id"]:
                        raise ValueError("Move tasks within the same workspace. Use project sharing to change its audience.")
                assignee_id = None
                raw_assignee = request.form.get("assignee_id", "")
                if raw_assignee:
                    if not raw_assignee.isascii() or not raw_assignee.isdecimal() or len(raw_assignee)>18:
                        raise ValueError("Choose a valid assignee.")
                    assignee_id = int(raw_assignee)
                    if not any(a["id"] == assignee_id and a["project_id"] == project_id for a in assignees):
                        raise ValueError("Choose an editor in this project's workspace.")
                status = request.form.get("status", "todo")
                priority = request.form.get("priority", "medium")
                if status not in STATUSES or priority not in PRIORITIES:
                    raise ValueError("Please choose a valid status and priority.")
                due_date = valid_date(request.form.get("due_date"))
                scheduled_time = valid_time(request.form.get("scheduled_time", task["scheduled_time"] if task else ""))
                if scheduled_time and not due_date: raise ValueError("A scheduled time needs a due date.")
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
                    data = (project_id, milestone_id, title, description, status, priority, due_date, assignee_id, scheduled_time)
                    if task:
                        db.execute(
                            "UPDATE tasks SET project_id=?,milestone_id=?,title=?,description=?,"
                            "status=?,priority=?,due_date=?,assignee_id=?,scheduled_time=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                            data + (task["id"],),
                        )
                        if task["project_id"] != project_id:
                            db.execute("DELETE FROM task_issue_links WHERE task_id=?",(task["id"],))
                            record(db,task["project_id"],"Task moved",task["title"])
                    else:
                        db.execute(
                            "INSERT INTO tasks(project_id,milestone_id,title,description,status,priority,due_date,assignee_id,scheduled_time) "
                            "VALUES (?,?,?,?,?,?,?,?,?)", data,
                        )
                    record(db,project_id,"Task updated" if task else "Task created",title)
                flash("Task saved.", "success")
                return redirect(url_for("project_detail", project_id=project_id))
            except ValueError as error:
                flash(str(error), "error")
                return render_template("task_form.html", task=task, values=values,
                                       projects=projects, milestones=milestones, assignees=assignees), 400
        return render_template("task_form.html", task=task, values=values, projects=projects, milestones=milestones, assignees=assignees)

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
            record(db,task["project_id"],"Task status changed",task["title"]+" → "+STATUSES[status])
        if request.accept_mimetypes.best == "application/json":
            return jsonify(ok=True, status=status)
        return redirect(url_for("project_detail", project_id=task["project_id"]))

    @app.post("/tasks/<int:task_id>/delete")
    @login_required
    def task_delete(task_id):
        task = own_task(task_id)
        with get_db() as db:
            db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
            record(db,task["project_id"],"Task removed",task["title"])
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
                    record(db,project["id"],"Milestone updated" if milestone else "Milestone added",title)
                flash("Milestone saved.", "success")
                return redirect(url_for("project_detail", project_id=project["id"]))
            except ValueError as error:
                flash(str(error), "error")
                return render_template("milestone_form.html", project=project, milestone=milestone, values=values), 400
        return render_template("milestone_form.html", project=project, milestone=milestone, values=values)

    @app.route("/projects/<int:project_id>/milestones/new", methods=["GET", "POST"])
    @login_required
    def milestone_new(project_id):
        return milestone_form(accessible_project(project_id, edit=True))

    @app.route("/milestones/<int:milestone_id>/edit", methods=["GET", "POST"])
    @login_required
    def milestone_edit(milestone_id):
        milestone = get_db().execute("SELECT * FROM milestones WHERE id=?", (milestone_id,)).fetchone()
        if milestone is None:
            abort(404)
        return milestone_form(accessible_project(milestone["project_id"], edit=True), milestone)

    @app.post("/milestones/<int:milestone_id>/delete")
    @login_required
    def milestone_delete(milestone_id):
        milestone = get_db().execute("SELECT * FROM milestones WHERE id=?", (milestone_id,)).fetchone()
        if milestone is None:
            abort(404)
        accessible_project(milestone["project_id"], edit=True)
        with get_db() as db:
            db.execute("DELETE FROM milestones WHERE id=?", (milestone_id,))
            record(db,milestone["project_id"],"Milestone removed",milestone["title"])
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
            accessible_project(project_id)
            query += " AND tasks.project_id=?"
            params.append(project_id)
        rows = get_db().execute(query + " ORDER BY tasks.project_id,tasks.id", params).fetchall()
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(["Project", "Task", "Description", "Status", "Priority", "Due date", "Milestone", "Assignee"])
        for task in rows:
            values = [task["project_title"], task["title"], task["description"],
                      STATUSES[task["status"]], PRIORITIES[task["priority"]],
                      task["due_date"] or "", task["milestone_title"] or "", task["assignee_name"] or ""]
            writer.writerow(["'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value for value in values])
        return Response(stream.getvalue(), mimetype="text/csv", headers={
            "Content-Disposition": "attachment; filename=forgentric-tasks.csv"
        })

    @app.get("/teams")
    @login_required
    def teams():
        invitations = get_db().execute(
            "SELECT team_invites.*, teams.name FROM team_invites JOIN teams ON teams.id=team_invites.team_id "
            "WHERE team_invites.user_id=? ORDER BY team_invites.id DESC", (g.user["id"],)).fetchall()
        return render_template("teams.html", teams=my_teams(), invitations=invitations)

    @app.post("/teams/new")
    @login_required
    def team_new():
        try:
            name = field("name", 80, True)
            description = field("description", 500)
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("teams"))
        with get_db() as db:
            team_id = db.execute("INSERT INTO teams(name,description) VALUES (?,?)",
                                 (name, description)).lastrowid
            db.execute("INSERT INTO team_members(team_id,user_id,role) VALUES (?,?,'owner')",
                       (team_id, g.user["id"]))
            db.execute("INSERT INTO team_activity(team_id,actor_id,action) VALUES(?,?,?)",(team_id,g.user["id"],"Team created"))
        return redirect(url_for("team_detail", team_id=team_id))

    def require_team(team_id, owner=False):
        role = team_role(team_id)
        if not role:
            abort(404)
        if owner and role != "owner":
            abort(403)
        return get_db().execute("SELECT * FROM teams WHERE id=?", (team_id,)).fetchone(), role

    @app.get("/teams/<int:team_id>")
    @login_required
    def team_detail(team_id):
        team, role = require_team(team_id)
        db = get_db()
        members = db.execute(
            "SELECT users.id,users.username,team_members.role FROM team_members JOIN users "
            "ON users.id=team_members.user_id WHERE team_id=? ORDER BY CASE role WHEN 'owner' THEN 0 "
            "WHEN 'editor' THEN 1 ELSE 2 END,username", (team_id,)).fetchall()
        pending = db.execute("SELECT team_invites.*,users.username FROM team_invites JOIN users "
                             "ON users.id=team_invites.user_id WHERE team_id=?", (team_id,)).fetchall() if role == "owner" else []
        projects = db.execute(
            "SELECT projects.*, COUNT(tasks.id) AS task_count, COALESCE(SUM(tasks.status='done'),0) AS done_count "
            "FROM projects LEFT JOIN tasks ON tasks.project_id=projects.id WHERE projects.team_id=? "
            "GROUP BY projects.id ORDER BY projects.archived,projects.title", (team_id,)).fetchall()
        history = db.execute("SELECT team_activity.*,users.username FROM team_activity LEFT JOIN users ON users.id=team_activity.actor_id WHERE team_id=? ORDER BY id DESC LIMIT 50",(team_id,)).fetchall()
        return render_template("team_detail.html", team=team, role=role, members=members,
                               pending=pending, projects=projects, history=history)

    @app.post("/teams/<int:team_id>/invite")
    @login_required
    def team_invite(team_id):
        require_team(team_id, owner=True)
        username = request.form.get("username", "").strip()
        role = request.form.get("role", "viewer")
        if role not in ("editor", "viewer"):
            abort(400, "Invalid team role.")
        db = get_db()
        account = db.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        if not account:
            flash("No Forgentric account found with that username.", "error")
        elif db.execute("SELECT 1 FROM team_members WHERE team_id=? AND user_id=?",
                        (team_id, account["id"])).fetchone():
            flash("That account is already a member.", "error")
        else:
            with db:
                db.execute("INSERT INTO team_invites(team_id,user_id,role) VALUES (?,?,?) "
                           "ON CONFLICT(team_id,user_id) DO UPDATE SET role=excluded.role",
                           (team_id, account["id"], role))
            flash("Invitation sent to their Teams page.", "success")
        return redirect(url_for("team_detail", team_id=team_id))

    @app.post("/teams/invitations/<int:invite_id>/<action>")
    @login_required
    def team_invitation(invite_id, action):
        db = get_db()
        with db:
            # BEGIN IMMEDIATE serializes acceptance against cancellation.
            db.execute("BEGIN IMMEDIATE")
            invite = db.execute("SELECT * FROM team_invites WHERE id=? AND user_id=?",
                                (invite_id, g.user["id"])).fetchone()
            if not invite:
                abort(404)
            if action not in ("accept", "decline"):
                abort(400)
            if action == "accept":
                db.execute("INSERT OR IGNORE INTO team_members(team_id,user_id,role) VALUES (?,?,?)",
                           (invite["team_id"], g.user["id"], invite["role"]))
                db.execute("INSERT INTO team_activity(team_id,actor_id,action) VALUES(?,?,?)",(invite["team_id"],g.user["id"],"Joined as "+invite["role"]))
            db.execute("DELETE FROM team_invites WHERE id=?", (invite_id,))
        flash("Invitation accepted." if action == "accept" else "Invitation declined.", "success")
        return redirect(url_for("team_detail", team_id=invite["team_id"]) if action == "accept" else url_for("teams"))

    @app.post("/teams/<int:team_id>/invitations/<int:invite_id>/cancel")
    @login_required
    def team_cancel_invite(team_id, invite_id):
        require_team(team_id, owner=True)
        with get_db() as db:
            db.execute("DELETE FROM team_invites WHERE id=? AND team_id=?", (invite_id, team_id))
        return redirect(url_for("team_detail", team_id=team_id))

    @app.post("/teams/<int:team_id>/members/<int:user_id>/remove")
    @login_required
    def team_remove(team_id, user_id):
        _, role = require_team(team_id)
        db = get_db()
        member = db.execute("SELECT role FROM team_members WHERE team_id=? AND user_id=?", (team_id,user_id)).fetchone()
        if not member:
            abort(404)
        if member["role"] == "owner" or (role != "owner" and user_id != g.user["id"]):
            abort(403)
        with db:
            # On leaving, keep the departing member's own projects private.
            db.execute("UPDATE tasks SET assignee_id=NULL WHERE project_id IN "
                       "(SELECT id FROM projects WHERE team_id=? AND user_id=?)", (team_id,user_id))
            db.execute("UPDATE tasks SET assignee_id=NULL WHERE assignee_id=? AND project_id IN "
                       "(SELECT id FROM projects WHERE team_id=?)", (user_id,team_id))
            db.execute("DELETE FROM staff_reviews WHERE task_id IN (SELECT tasks.id FROM tasks JOIN projects ON projects.id=tasks.project_id WHERE projects.team_id=? AND projects.user_id=?)",(team_id,user_id))
            db.execute("DELETE FROM staff_time WHERE task_id IN (SELECT tasks.id FROM tasks JOIN projects ON projects.id=tasks.project_id WHERE projects.team_id=? AND projects.user_id=?)",(team_id,user_id))
            db.execute("UPDATE projects SET team_id=NULL WHERE team_id=? AND user_id=?", (team_id,user_id))
            db.execute("DELETE FROM team_members WHERE team_id=? AND user_id=?", (team_id,user_id))
            db.execute("INSERT INTO team_activity(team_id,actor_id,action) VALUES(?,?,?)",(team_id,g.user["id"],"Left the team" if user_id==g.user["id"] else "Removed a member"))
        flash("Membership ended; the departing member's projects are private again.", "success")
        return redirect(url_for("teams") if user_id == g.user["id"] else url_for("team_detail", team_id=team_id))

    @app.post("/teams/<int:team_id>/delete")
    @login_required
    def team_delete(team_id):
        require_team(team_id, owner=True)
        with get_db() as db:
            db.execute("UPDATE tasks SET assignee_id=NULL WHERE project_id IN (SELECT id FROM projects WHERE team_id=?)", (team_id,))
            db.execute("UPDATE projects SET team_id=NULL WHERE team_id=?", (team_id,))
            db.execute("DELETE FROM teams WHERE id=?", (team_id,))
        flash("Team removed. Every owner keeps their projects privately.", "success")
        return redirect(url_for("teams"))

    @app.get("/analytics")
    @login_required
    def analytics():
        query, params = task_query()
        rows = get_db().execute(query + " AND projects.archived=0", params).fetchall()
        counts = {status: sum(t["status"] == status for t in rows) for status in STATUSES}
        priority_counts = {p: sum(t["priority"] == p and t["status"] != "done" for t in rows) for p in PRIORITIES}
        overdue = [t for t in rows if t["status"] != "done" and t["due_date"] and t["due_date"] < date.today().isoformat()]
        assigned = [t for t in rows if t["assignee_id"] == g.user["id"] and t["status"] != "done"]
        stats = {}
        for task in rows:
            item = stats.setdefault(task["project_id"], {"name": task["project_title"], "done": 0, "total": 0})
            item["total"] += 1
            item["done"] += int(task["status"] == "done")
        return render_template("analytics.html", counts=counts, priority_counts=priority_counts,
                               overdue=overdue, assigned=assigned, stats=stats.values(), total=len(rows))

    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        if request.method == "POST":
            current = request.form.get("current_password", "")
            new = request.form.get("password", "")
            confirmation = request.form.get("confirmation", "")
            hashed = get_db().execute("SELECT password_hash FROM users WHERE id=?", (g.user["id"],)).fetchone()[0]
            if not check_password_hash(hashed, current):
                flash("The current password is incorrect.", "error")
            elif not 8 <= len(new) <= 200 or new != confirmation:
                flash("Use a matching password with 8–200 characters.", "error")
            else:
                with get_db() as db:
                    db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new),g.user["id"]))
                session.clear()
                flash("Password changed. Please sign in again.", "success")
                return redirect(url_for("login"))
            return render_template("settings.html"), 400
        return render_template("settings.html")

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(409)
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
            user_id = db.execute("INSERT INTO users(username,password_hash) VALUES (?,?)", ("demo", generate_password_hash("ForgentricDemo!2026"))).lastrowid
            p1 = db.execute("INSERT INTO projects(user_id,title,description,engine,due_date) VALUES (?,?,?,?,?)", (user_id, "Cultivation World", "An exploration and progression game. Build a first playable slice before expanding the world.", "Roblox", (date.today()+timedelta(days=21)).isoformat())).lastrowid
            p2 = db.execute("INSERT INTO projects(user_id,title,description,engine) VALUES (?,?,?,?)", (user_id, "Ranked Arena UI", "Make rank progression clear, readable and satisfying.", "Interface design")).lastrowid
            db.execute("INSERT INTO project_designs(project_id,pitch,core_loop,platforms,technical_plan,release_plan) VALUES (?,?,?,?,?,?)",
                       (p1, "Explore a cultivation world and progress through realms.", "Explore, meditate, unlock abilities, and overcome new challenges.",
                        "Roblox", "Prototype server-validated progression and a readable UI.", "First playable village, a closed progression loop, and multiplayer QA."))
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
        click.echo("Demo ready. Username: demo | Password: ForgentricDemo!2026")

    install(app,get_db,login_required,accessible_project,editable,own_project,task_query,access_sql,access_params,valid_date,field)
    def staff_field(*args):
        try: return field(*args)
        except ValueError as error: abort(400,str(error))
    def staff_date(value):
        try: return valid_date(value)
        except ValueError as error: abort(400,str(error))
    install_staff(app,get_db,login_required,require_team,staff_date,staff_field)

    with app.app_context():
        g.app_database = app.config["DATABASE"]
        db = get_db()
        db.executescript(Path(app.root_path, "schema.sql").read_text(encoding="utf-8"))
        # Upgrade existing v1 databases in-place without recreating or losing rows.
        with db:
            if "team_id" not in {row["name"] for row in db.execute("PRAGMA table_info(projects)")}:
                db.execute("ALTER TABLE projects ADD COLUMN team_id INTEGER REFERENCES teams(id) ON DELETE SET NULL")
            if "assignee_id" not in {row["name"] for row in db.execute("PRAGMA table_info(tasks)")}:
                db.execute("ALTER TABLE tasks ADD COLUMN assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL")
            db.execute("CREATE INDEX IF NOT EXISTS projects_team ON projects(team_id)")
            columns={row["name"] for row in db.execute("PRAGMA table_info(tasks)")}
            if "scheduled_time" not in columns:
                db.execute("ALTER TABLE tasks ADD COLUMN scheduled_time TEXT")
            if "completed_at" not in columns:
                db.execute("ALTER TABLE tasks ADD COLUMN completed_at TEXT")
            # Preserve old data; record genuine completion timestamps only from this version onward.
            db.execute("""CREATE TRIGGER IF NOT EXISTS tasks_completion_insert AFTER INSERT ON tasks
                WHEN NEW.status='done' BEGIN UPDATE tasks SET completed_at=CURRENT_TIMESTAMP WHERE id=NEW.id; END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS tasks_completion_update AFTER UPDATE OF status ON tasks
                WHEN NEW.status<>OLD.status BEGIN UPDATE tasks SET completed_at=CASE WHEN NEW.status='done' THEN CURRENT_TIMESTAMP ELSE NULL END WHERE id=NEW.id; END""")

    return app


if __name__ == "__main__":
    create_app().run()
