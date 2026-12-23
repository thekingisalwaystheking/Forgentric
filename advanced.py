"""Forgentric developer workspace extensions. All project access is checked in app.py."""
import calendar
import io
import json
import os
import re
import sqlite3
import time
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError

import click
from flask import abort, flash, g, redirect, render_template, request, send_file, url_for
from werkzeug.utils import secure_filename

THEMES = ("emerald", "light", "midnight", "obsidian", "system")
ACCENTS = ("default", "mint", "blue", "violet", "amber", "rose")
DENSITIES = ("comfortable", "compact")
MOTIONS = ("system", "full", "reduced")
KINDS = {"asset":"Assets", "bug":"Bugs", "level":"Levels", "playtest":"Playtests",
         "mechanic":"Mechanics", "release":"Releases", "document":"Documents"}
STUDIO_STATES = {"planned":"Planned", "active":"In progress", "done":"Done"}
FILE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".pdf", ".txt", ".md", ".csv", ".json", ".zip"}
FILE_LIMIT = 5 * 1024 * 1024
PROJECT_FILE_LIMIT = 50 * 1024 * 1024
REPO_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}\Z")


def preferences(db, user_id):
    row = db.execute("SELECT * FROM user_preferences WHERE user_id=?", (user_id,)).fetchone()
    return dict(row) if row else dict(theme="emerald", accent="default", density="comfortable", motion="system", reminder_days=7)


def record(db, project_id, action, detail):
    db.execute("INSERT INTO project_activity(project_id,actor_id,action,detail) VALUES(?,?,?,?)",
               (project_id, g.user["id"], action, detail[:240]))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_repository(repo):
    """Read only public GitHub data. No user-supplied host, tokens, or redirects."""
    if not REPO_PATTERN.fullmatch(repo) or repo.split("/")[1] in (".", ".."):
        raise ValueError("Invalid GitHub repository.")
    opener = build_opener(NoRedirect())
    def get(path):
        req = Request("https://api.github.com/repos/" + repo + path,
                      headers={"Accept":"application/vnd.github+json", "User-Agent":"Forgentric/2.1"})
        with opener.open(req, timeout=5) as response:
            data = response.read(1_000_001)
            if len(data) > 1_000_000:
                raise ValueError("GitHub response too large.")
            return json.loads(data)
    # Store only fields displayed in the workspace. Do not trust returned links.
    meta = get("")
    if meta.get("private") or meta.get("full_name","").lower() != repo.lower():
        raise ValueError("Only public repositories are supported.")
    items = {}
    for key, suffix in (("commits","/commits?per_page=5"), ("issues","/issues?state=open&per_page=5"),
                        ("pulls","/pulls?state=open&per_page=5"), ("contributors","/contributors?per_page=5"),
                        ("releases","/releases?per_page=5")):
        try:
            rows = get(suffix)
            if not isinstance(rows, list):
                raise ValueError("Unexpected GitHub response.")
            if key == "commits":
                items[key] = [{"title":str(x["commit"]["message"]).split("\n")[0][:180], "ref":str(x["sha"])[:40]} for x in rows]
            elif key in ("issues","pulls"):
                items[key] = [{"title":str(x["title"])[:180], "ref":int(x["number"])} for x in rows if key != "issues" or "pull_request" not in x]
            elif key == "contributors":
                items[key] = [{"title":str(x.get("login","Unknown"))[:80], "ref":int(x.get("contributions",0))} for x in rows]
            else:
                items[key] = [{"title":str(x.get("name") or x.get("tag_name"))[:180], "ref":str(x.get("tag_name",""))[:100]} for x in rows]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            items[key] = None
    return {"description":str(meta.get("description") or "")[:500], "stars":int(meta.get("stargazers_count",0)), "items":items}


def install(app, get_db, login_required, accessible_project, editable, own_project,
            task_query, access_sql, access_params, valid_date, field):
    from flask import Response

    @app.post("/settings/appearance")
    @login_required
    def appearance():
        theme, accent, density, motion = (request.form.get(k) for k in ("theme","accent","density","motion"))
        days = request.form.get("reminder_days","7")
        if theme not in THEMES or accent not in ACCENTS or density not in DENSITIES or motion not in MOTIONS or days not in ("1","3","7","14"):
            abort(400,"Invalid appearance or reminder setting.")
        with get_db() as db:
            db.execute("INSERT INTO user_preferences VALUES(?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET theme=excluded.theme,accent=excluded.accent,density=excluded.density,motion=excluded.motion,reminder_days=excluded.reminder_days",
                       (g.user["id"],theme,accent,density,motion,int(days)))
        flash("Your preferences have been saved.","success")
        return redirect(url_for("settings"))

    def events():
        db = get_db()
        query, params = task_query()
        tasks = db.execute(query + " AND projects.archived=0 AND tasks.due_date IS NOT NULL ORDER BY tasks.due_date",params).fetchall()
        def scoped(table, kind, title):
            return [dict(day=r["due_date"], title=r["title"], project=r["project_title"], project_id=r["project_id"], kind=kind,status=r["status"]) for r in db.execute(
                f"SELECT {table}.due_date,{title} AS title,projects.id AS project_id,projects.title AS project_title," +
                ("studio_items.status" if table=="studio_items" else "CASE WHEN EXISTS (SELECT 1 FROM tasks WHERE tasks.milestone_id=milestones.id) AND NOT EXISTS (SELECT 1 FROM tasks WHERE tasks.milestone_id=milestones.id AND tasks.status!='done') THEN 'done' ELSE 'planned' END" if table=="milestones" else "'planned'") + " AS status FROM "+table+
                (" JOIN projects ON projects.id="+table+".project_id" if table!="projects" else "")+
                " WHERE "+access_sql()+" AND projects.archived=0 AND "+table+".due_date IS NOT NULL",access_params())]
        rows = [dict(day=t["due_date"],title=t["title"],project=t["project_title"],project_id=t["project_id"],kind="Task",status=t["status"]) for t in tasks]
        rows += scoped("projects","Project","projects.title") + scoped("milestones","Milestone","milestones.title") + scoped("studio_items","Studio","studio_items.title")
        return sorted(rows,key=lambda r:r["day"])

    @app.get("/calendar")
    @login_required
    def calendar_page():
        now = date.today()
        try:
            month = date.fromisoformat(request.args.get("month",now.strftime("%Y-%m"))+"-01")
            if not 1901 <= month.year <= 9998:
                raise ValueError()
        except ValueError:
            abort(400,"Invalid month.")
        days = calendar.Calendar(firstweekday=0).monthdatescalendar(month.year,month.month)
        rows = events()
        by_day = {}
        for event in rows:
            by_day.setdefault(event["day"],[]).append(event)
        prev_month=(month-timedelta(days=1)).strftime("%Y-%m")
        next_month=(month.replace(day=28)+timedelta(days=4)).strftime("%Y-%m")
        return render_template("calendar.html", weeks=days, by_day=by_day, month=month, prev_month=prev_month, next_month=next_month,
                               timeline=[r for r in rows if r["day"]>=now.isoformat()][:80])

    @app.get("/notifications")
    @login_required
    def notifications():
        db=get_db()
        horizon=(date.today()+timedelta(days=preferences(db,g.user["id"])["reminder_days"])).isoformat()
        reminders=[r for r in events() if r["day"]<=horizon and r["status"]!="done"]
        invites=db.execute("SELECT team_invites.*,teams.name FROM team_invites JOIN teams ON teams.id=team_invites.team_id WHERE user_id=?",(g.user["id"],)).fetchall()
        query,params=task_query()
        assigned=db.execute(query+" AND projects.archived=0 AND tasks.assignee_id=? AND tasks.status!='done' ORDER BY tasks.due_date IS NULL,tasks.due_date LIMIT 50",params+[g.user["id"]]).fetchall()
        activities=db.execute("SELECT project_activity.*, projects.title, users.username FROM project_activity JOIN projects ON projects.id=project_activity.project_id LEFT JOIN users ON users.id=project_activity.actor_id WHERE "+access_sql()+" ORDER BY project_activity.id DESC LIMIT 40",access_params()).fetchall()
        return render_template("notifications.html",reminders=reminders,invites=invites,activities=activities,assigned=assigned)

    @app.get("/projects/<int:project_id>/studio")
    @login_required
    def studio(project_id):
        project=accessible_project(project_id)
        db=get_db()
        items=db.execute("SELECT * FROM studio_items WHERE project_id=? ORDER BY status='done', due_date IS NULL,due_date,id DESC",(project_id,)).fetchall()
        files=db.execute("SELECT id,filename,length(content) AS size,created_at FROM project_files WHERE project_id=? ORDER BY id DESC",(project_id,)).fetchall()
        activity=db.execute("SELECT project_activity.*,users.username FROM project_activity LEFT JOIN users ON users.id=project_activity.actor_id WHERE project_id=? ORDER BY id DESC LIMIT 60",(project_id,)).fetchall()
        repo=db.execute("SELECT * FROM project_repositories WHERE project_id=?",(project_id,)).fetchone()
        snapshot=json.loads(repo["snapshot"]) if repo and repo["snapshot"] else None
        return render_template("studio.html", project=project, can_edit=editable(project), items=items, kinds=KINDS, states=STUDIO_STATES,
                               files=files, activity=activity, repo=repo,snapshot=snapshot,is_owner=project["user_id"]==g.user["id"])

    @app.post("/projects/<int:project_id>/studio/items")
    @login_required
    def studio_item(project_id):
        accessible_project(project_id,edit=True)
        try:
            kind=request.form.get("kind")
            status=request.form.get("status","planned")
            if kind not in KINDS or status not in STUDIO_STATES:
                raise ValueError("Choose a valid category and state.")
            title=field("title",160,True); details=field("details",5000); due=valid_date(request.form.get("due_date"))
        except ValueError as e:
            abort(400,str(e))
        with get_db() as db:
            db.execute("INSERT INTO studio_items(project_id,kind,title,details,status,due_date) VALUES(?,?,?,?,?,?)",(project_id,kind,title,details,status,due))
            record(db,project_id,"Studio item added",title)
        return redirect(url_for("studio",project_id=project_id))

    @app.post("/projects/<int:project_id>/studio/items/<int:item_id>")
    @login_required
    def studio_update(project_id,item_id):
        accessible_project(project_id,edit=True)
        db=get_db()
        item=db.execute("SELECT * FROM studio_items WHERE id=? AND project_id=?",(item_id,project_id)).fetchone()
        if not item: abort(404)
        with db:
            if request.form.get("action")=="delete":
                db.execute("DELETE FROM studio_items WHERE id=?",(item_id,)); record(db,project_id,"Studio item removed",item["title"])
            else:
                status=request.form.get("status")
                if status not in STUDIO_STATES: abort(400)
                try:
                    title=field("title",160,True); details=field("details",5000); due=valid_date(request.form.get("due_date"))
                except ValueError as e: abort(400,str(e))
                db.execute("UPDATE studio_items SET title=?,details=?,due_date=?,status=? WHERE id=?",(title,details,due,status,item_id))
                record(db,project_id,"Studio item updated",title)
        return redirect(url_for("studio",project_id=project_id))

    @app.post("/projects/<int:project_id>/studio/files")
    @login_required
    def studio_upload(project_id):
        accessible_project(project_id,edit=True)
        upload=request.files.get("attachment")
        if not upload: abort(400,"Choose a file.")
        name=secure_filename(upload.filename or "")[:150]
        if Path(name).suffix.lower() not in FILE_TYPES: abort(400,"File type not supported.")
        content=upload.stream.read(FILE_LIMIT+1)
        if not content or len(content)>FILE_LIMIT: abort(400,"Files must be 1 byte to 5 MB.")
        with get_db() as db:
            db.execute("BEGIN IMMEDIATE")
            size=db.execute("SELECT COALESCE(SUM(length(content)),0) FROM project_files WHERE project_id=?",(project_id,)).fetchone()[0]
            if size+len(content)>PROJECT_FILE_LIMIT: abort(400,"Project attachment limit is 50 MB.")
            db.execute("INSERT INTO project_files(project_id,author_id,filename,content) VALUES(?,?,?,?)",(project_id,g.user["id"],name,content))
            record(db,project_id,"Attachment added",name)
        return redirect(url_for("studio",project_id=project_id))

    @app.get("/projects/<int:project_id>/studio/files/<int:file_id>")
    @login_required
    def studio_download(project_id,file_id):
        accessible_project(project_id)
        row=get_db().execute("SELECT * FROM project_files WHERE id=? AND project_id=?",(file_id,project_id)).fetchone()
        if not row: abort(404)
        return send_file(io.BytesIO(row["content"]),mimetype="application/octet-stream",as_attachment=True,download_name=row["filename"])

    @app.post("/projects/<int:project_id>/studio/files/<int:file_id>/delete")
    @login_required
    def studio_remove_file(project_id,file_id):
        accessible_project(project_id,edit=True)
        with get_db() as db:
            row=db.execute("SELECT filename FROM project_files WHERE id=? AND project_id=?",(file_id,project_id)).fetchone()
            if not row: abort(404)
            db.execute("DELETE FROM project_files WHERE id=?",(file_id,));record(db,project_id,"Attachment removed",row["filename"])
        return redirect(url_for("studio",project_id=project_id))

    @app.route("/tasks/<int:task_id>/discussion",methods=["GET","POST"])
    @login_required
    def discussion(task_id):
        db=get_db()
        task=db.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
        if not task: abort(404)
        project=accessible_project(task["project_id"])
        edit=editable(project)
        if request.method=="POST":
            if not edit: abort(403)
            try: body=field("comment",3000,True)
            except ValueError as e: abort(400,str(e))
            with db:
                db.execute("INSERT INTO task_comments(task_id,author_id,body) VALUES(?,?,?)",(task_id,g.user["id"],body))
                record(db,project["id"],"Task comment added",task["title"])
            return redirect(url_for("discussion",task_id=task_id))
        comments=db.execute("SELECT task_comments.*,users.username FROM task_comments LEFT JOIN users ON users.id=task_comments.author_id WHERE task_id=? ORDER BY id",(task_id,)).fetchall()
        repo=db.execute("SELECT repository FROM project_repositories WHERE project_id=?",(project["id"],)).fetchone()
        issue=db.execute("SELECT issue_number FROM task_issue_links WHERE task_id=?",(task_id,)).fetchone()
        return render_template("discussion.html",task=task,project=project,can_edit=edit,comments=comments,repo=repo,issue=issue)

    @app.post("/tasks/<int:task_id>/issue")
    @login_required
    def link_issue(task_id):
        db=get_db(); task=db.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
        if not task: abort(404)
        accessible_project(task["project_id"],edit=True)
        if not db.execute("SELECT 1 FROM project_repositories WHERE project_id=?",(task["project_id"],)).fetchone(): abort(400,"Link a repository first.")
        raw=request.form.get("issue_number","").strip()
        with db:
            if not raw: db.execute("DELETE FROM task_issue_links WHERE task_id=?",(task_id,))
            else:
                if not re.fullmatch(r"[1-9][0-9]{0,9}",raw): abort(400,"Invalid issue number.")
                db.execute("INSERT INTO task_issue_links VALUES(?,?) ON CONFLICT(task_id) DO UPDATE SET issue_number=excluded.issue_number",(task_id,int(raw)))
            record(db,task["project_id"],"Issue link updated",task["title"])
        return redirect(url_for("discussion",task_id=task_id))

    @app.post("/projects/<int:project_id>/repository")
    @login_required
    def repository_link(project_id):
        own_project(project_id)
        repo=request.form.get("repository","").strip().removeprefix("https://github.com/").rstrip("/")
        if repo and (not REPO_PATTERN.fullmatch(repo) or repo.split("/")[1] in (".","..")): abort(400,"Use owner/repository or a GitHub repository URL.")
        with get_db() as db:
            old=db.execute("SELECT repository FROM project_repositories WHERE project_id=?",(project_id,)).fetchone()
            if old and old["repository"].lower()!=repo.lower():
                db.execute("DELETE FROM task_issue_links WHERE task_id IN (SELECT id FROM tasks WHERE project_id=?)",(project_id,))
            if repo:
                db.execute("INSERT INTO project_repositories(project_id,repository) VALUES(?,?) ON CONFLICT(project_id) DO UPDATE SET repository=excluded.repository,snapshot=NULL,refreshed_at=NULL",(project_id,repo))
            else: db.execute("DELETE FROM project_repositories WHERE project_id=?",(project_id,))
            record(db,project_id,"GitHub repository updated",repo or "Disconnected")
        return redirect(url_for("studio",project_id=project_id))

    @app.post("/projects/<int:project_id>/repository/refresh")
    @login_required
    def repository_refresh(project_id):
        accessible_project(project_id,edit=True)
        db=get_db()
        row=db.execute("SELECT * FROM project_repositories WHERE project_id=?",(project_id,)).fetchone()
        if not row: abort(404)
        now=int(time.time())
        # Claim refresh before network I/O to limit repeat calls, including errors.
        with db:
            changed=db.execute("UPDATE project_repositories SET refreshed_at=? WHERE project_id=? AND (refreshed_at IS NULL OR refreshed_at<=?)",(now,project_id,now-300)).rowcount
        if not changed:
            flash("Please wait five minutes between refreshes.","error")
        else:
            try:
                snapshot=fetch_repository(row["repository"])
                with db:
                    db.execute("UPDATE project_repositories SET snapshot=? WHERE project_id=? AND repository=? AND refreshed_at=?",(json.dumps(snapshot),project_id,row["repository"],now))
                flash("GitHub snapshot refreshed.","success")
            except (OSError,ValueError,KeyError,TypeError,AttributeError,URLError):
                flash("GitHub could not be reached or this repository is not public. Previous data was retained.","error")
        return redirect(url_for("studio",project_id=project_id))

    @app.cli.command("backup-db")
    @click.argument("destination",type=click.Path(path_type=Path))
    def backup_db(destination):
        """Create a consistent full SQLite backup in a new, private file."""
        dest=destination.resolve()
        if dest.exists(): raise click.ClickException("Destination exists. Choose a new file.")
        created=False
        try:
            fd=os.open(dest,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            created=True
            os.close(fd)
            with closing(sqlite3.connect(dest)) as target:
                get_db().backup(target)
                if target.execute("PRAGMA integrity_check").fetchone()[0]!="ok": raise ValueError("Backup integrity check failed.")
        except Exception as exc:
            if created: dest.unlink(missing_ok=True)
            raise click.ClickException(str(exc)) from exc
        click.echo("Backup created. Contains all account and attachment data; keep it private.")

    @app.cli.command("restore-db")
    @click.argument("source",type=click.Path(exists=True,path_type=Path))
    @click.argument("destination",type=click.Path(path_type=Path))
    def restore_db(source,destination):
        """Validate a backup and restore to a NEW file; never replace a running database."""
        source=source.resolve(); dest=destination.resolve()
        if dest.exists(): raise click.ClickException("Destination exists; restore to a new file only.")
        created=False
        try:
            with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as src:
                if src.execute("PRAGMA integrity_check").fetchone()[0]!="ok": raise ValueError("Invalid database.")
                tables={r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not {"users","projects","tasks","milestones"}.issubset(tables): raise ValueError("Not a Forgentric database.")
                fd=os.open(dest,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                created=True
                os.close(fd)
                with closing(sqlite3.connect(dest)) as target: src.backup(target)
        except Exception as exc:
            if created: dest.unlink(missing_ok=True)
            raise click.ClickException(str(exc)) from exc
        click.echo("Restored to a new file. Stop Forgentric before replacing its live database; keep the original as a backup, then restart.")
