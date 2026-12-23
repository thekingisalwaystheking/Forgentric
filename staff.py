"""Organization hub layered over existing, verified Forgentric team membership."""
import hashlib
import json
import sqlite3
from datetime import date
from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

AVAILABILITY={"available":"Available","busy":"Busy","away":"Away"}


def install_staff(app,get_db,login_required,require_team,valid_date,field):
    def hub_access(team_id,manage=False):
        team,role=require_team(team_id)
        profile=get_db().execute("SELECT * FROM staff_profiles WHERE team_id=? AND user_id=?",(team_id,g.user["id"])).fetchone()
        manager=role=="owner" or (role=="editor" and profile and profile["manager"]==1)
        if manage and not manager: abort(403)
        return team, role, bool(manager)

    def task_in_team(team_id,task_id):
        task=get_db().execute("SELECT tasks.*,projects.title AS project_title FROM tasks JOIN projects ON projects.id=tasks.project_id WHERE tasks.id=? AND projects.team_id=? AND projects.archived=0",(task_id,team_id)).fetchone()
        if not task: abort(404)
        return task

    def activity(db,team_id,action):
        db.execute("INSERT INTO team_activity(team_id,actor_id,action) VALUES(?,?,?)",(team_id,g.user["id"],action))

    def team_data(team_id,manager):
        db=get_db()
        member_rows=db.execute("""SELECT users.id,users.username,team_members.role,staff_profiles.title,
             staff_profiles.availability,staff_profiles.manager,staff_profiles.department_id,departments.name AS department,
             (SELECT COUNT(*) FROM tasks JOIN projects ON projects.id=tasks.project_id WHERE projects.team_id=team_members.team_id AND projects.archived=0 AND tasks.assignee_id=users.id AND tasks.status!='done') AS open_count
             FROM team_members JOIN users ON users.id=team_members.user_id LEFT JOIN staff_profiles ON staff_profiles.team_id=team_members.team_id AND staff_profiles.user_id=users.id
             LEFT JOIN departments ON departments.id=staff_profiles.department_id AND departments.team_id=team_members.team_id
             WHERE team_members.team_id=? ORDER BY users.username""",(team_id,)).fetchall()
        tasks=db.execute("SELECT tasks.*,projects.title AS project_title,users.username AS assignee FROM tasks JOIN projects ON projects.id=tasks.project_id LEFT JOIN users ON users.id=tasks.assignee_id WHERE projects.team_id=? AND projects.archived=0 ORDER BY tasks.due_date IS NULL,tasks.due_date,tasks.id DESC",(team_id,)).fetchall()
        posts=db.execute("SELECT staff_posts.*,users.username FROM staff_posts LEFT JOIN users ON users.id=staff_posts.author_id WHERE team_id=? ORDER BY id DESC LIMIT 100",(team_id,)).fetchall()
        pages=db.execute("SELECT * FROM staff_wiki WHERE team_id=? ORDER BY title",(team_id,)).fetchall()
        reviews=db.execute("""SELECT staff_reviews.*,tasks.title,users.username,reviewer.username AS reviewer FROM staff_reviews
           JOIN tasks ON tasks.id=staff_reviews.task_id JOIN projects ON projects.id=tasks.project_id
           LEFT JOIN users ON users.id=staff_reviews.author_id LEFT JOIN users reviewer ON reviewer.id=staff_reviews.reviewer_id
           WHERE staff_reviews.team_id=? AND projects.team_id=staff_reviews.team_id ORDER BY staff_reviews.id DESC LIMIT 100""",(team_id,)).fetchall()
        hours=db.execute("""SELECT staff_time.*,tasks.title,users.username FROM staff_time
           JOIN tasks ON tasks.id=staff_time.task_id JOIN projects ON projects.id=tasks.project_id
           JOIN users ON users.id=staff_time.user_id WHERE staff_time.team_id=? AND projects.team_id=staff_time.team_id
           AND (?=1 OR staff_time.user_id=?) ORDER BY staff_time.day DESC,staff_time.id DESC LIMIT 100""",(team_id,int(manager),g.user["id"])).fetchall()
        return dict(members=member_rows,tasks=tasks,posts=posts,pages=pages,reviews=reviews,hours=hours,
                    departments=db.execute("SELECT * FROM departments WHERE team_id=? ORDER BY name",(team_id,)).fetchall())

    @app.get("/teams/<int:team_id>/workspace")
    @login_required
    def staff_hub(team_id):
        team,role,manager=hub_access(team_id)
        data=team_data(team_id,manager)
        return render_template("staff.html",team=team,role=role,manager=manager,availability=AVAILABILITY,
            assigned=[t for t in data["tasks"] if t["assignee_id"]==g.user["id"]],
            my_profile=next(m for m in data["members"] if m["id"]==g.user["id"]),**data)

    @app.get("/teams/<int:team_id>/workspace/check")
    @login_required
    def staff_check(team_id):
        _,_,manager=hub_access(team_id)
        content=team_data(team_id,manager)
        # Return a digest only; the page prompts for refresh instead of destroying unsaved work.
        digest=hashlib.sha256(json.dumps({k:[dict(x) for x in rows] for k,rows in content.items()},sort_keys=True,default=str).encode()).hexdigest()
        return jsonify(version=digest)

    @app.post("/teams/<int:team_id>/workspace/department")
    @login_required
    def staff_department(team_id):
        hub_access(team_id,True)
        name=field("name",80,True)
        try:
            with get_db() as db:
                db.execute("INSERT INTO departments(team_id,name) VALUES(?,?)",(team_id,name))
                activity(db,team_id,"Department added")
        except sqlite3.IntegrityError:
            flash("A department with that name already exists.","error")
        return redirect(url_for("staff_hub",team_id=team_id))

    @app.post("/teams/<int:team_id>/workspace/profile/<int:user_id>")
    @login_required
    def staff_profile(team_id,user_id):
        _,role,manager=hub_access(team_id)
        db=get_db()
        target=db.execute("SELECT role FROM team_members WHERE team_id=? AND user_id=?",(team_id,user_id)).fetchone()
        if not target: abort(404)
        current=db.execute("SELECT * FROM staff_profiles WHERE team_id=? AND user_id=?",(team_id,user_id)).fetchone()
        if user_id!=g.user["id"] and not manager: abort(403)
        if target["role"]=="owner" and role!="owner" and user_id!=g.user["id"]: abort(403)
        title=(current["title"] if current else "")
        department=(current["department_id"] if current else None)
        is_manager=(current["manager"] if current else 0)
        if manager:
            title=field("title",80)
            raw=request.form.get("department_id","")
            if raw:
                if not raw.isascii() or not raw.isdecimal() or len(raw)>18: abort(400)
                department=int(raw)
                if not db.execute("SELECT 1 FROM departments WHERE id=? AND team_id=?",(department,team_id)).fetchone(): abort(400)
            else: department=None
        if role=="owner":
            is_manager=int(request.form.get("manager")=="1" and target["role"]=="editor")
        available=request.form.get("availability",current["availability"] if current else "available") if user_id==g.user["id"] else (current["availability"] if current else "available")
        if available not in AVAILABILITY: abort(400)
        with db:
            db.execute("INSERT INTO staff_profiles VALUES(?,?,?,?,?,?) ON CONFLICT(team_id,user_id) DO UPDATE SET department_id=excluded.department_id,title=excluded.title,availability=excluded.availability,manager=excluded.manager",(team_id,user_id,department,title,available,is_manager))
            activity(db,team_id,"Staff profile updated")
        return redirect(url_for("staff_hub",team_id=team_id))

    @app.post("/teams/<int:team_id>/workspace/post")
    @login_required
    def staff_post(team_id):
        _,_,manager=hub_access(team_id)
        kind=request.form.get("kind")
        if kind not in ("announcement","message"): abort(400)
        if kind=="announcement" and not manager: abort(403)
        body=field("body",3000,True)
        with get_db() as db:
            db.execute("INSERT INTO staff_posts(team_id,author_id,kind,body) VALUES(?,?,?,?)",(team_id,g.user["id"],kind,body))
        return redirect(url_for("staff_hub",team_id=team_id))

    @app.post("/teams/<int:team_id>/workspace/wiki")
    @login_required
    def staff_wiki_new(team_id):
        _,role,_=hub_access(team_id)
        if role=="viewer": abort(403)
        title=field("title",120,True);body=field("body",10000,True)
        with get_db() as db:
            page=db.execute("INSERT INTO staff_wiki(team_id,title,body) VALUES(?,?,?)",(team_id,title,body)).lastrowid
            db.execute("INSERT INTO staff_wiki_revisions(page_id,revision,title,body,actor_id) VALUES(?,1,?,?,?)",(page,title,body,g.user["id"]))
        return redirect(url_for("staff_wiki_page",team_id=team_id,page_id=page))

    @app.route("/teams/<int:team_id>/workspace/wiki/<int:page_id>",methods=["GET","POST"])
    @login_required
    def staff_wiki_page(team_id,page_id):
        team,role,_=hub_access(team_id)
        db=get_db()
        page=db.execute("SELECT * FROM staff_wiki WHERE id=? AND team_id=?",(page_id,team_id)).fetchone()
        if not page: abort(404)
        if request.method=="POST":
            if role=="viewer": abort(403)
            revision=request.form.get("revision","")
            if not revision.isdecimal() or len(revision)>10: abort(400)
            title=field("title",120,True);body=field("body",10000,True)
            with db:
                updated=db.execute("UPDATE staff_wiki SET title=?,body=?,revision=revision+1,updated_at=CURRENT_TIMESTAMP WHERE id=? AND team_id=? AND revision=?",(title,body,page_id,team_id,int(revision))).rowcount
                if not updated: abort(409,"Page changed. Reload and copy your changes before retrying.")
                db.execute("INSERT INTO staff_wiki_revisions(page_id,revision,title,body,actor_id) VALUES(?,?,?,?,?)",(page_id,int(revision)+1,title,body,g.user["id"]))
            return redirect(url_for("staff_wiki_page",team_id=team_id,page_id=page_id))
        versions=db.execute("SELECT staff_wiki_revisions.*,users.username FROM staff_wiki_revisions LEFT JOIN users ON users.id=staff_wiki_revisions.actor_id WHERE page_id=? ORDER BY revision DESC LIMIT 30",(page_id,)).fetchall()
        return render_template("staff_wiki.html",team=team,page=page,versions=versions,can_edit=role!="viewer")

    @app.post("/teams/<int:team_id>/workspace/review/<int:task_id>")
    @login_required
    def staff_submit(team_id,task_id):
        _,role,_=hub_access(team_id)
        task=task_in_team(team_id,task_id)
        if role=="viewer" or task["assignee_id"]!=g.user["id"]: abort(403)
        note=field("note",3000,True)
        with get_db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM staff_reviews WHERE team_id=? AND task_id=? AND status='pending'",(team_id,task_id)).fetchone(): abort(409,"A review is already pending.")
            db.execute("INSERT INTO staff_reviews(team_id,task_id,author_id,note) VALUES(?,?,?,?)",(team_id,task_id,g.user["id"],note))
        return redirect(url_for("staff_hub",team_id=team_id))

    @app.post("/teams/<int:team_id>/workspace/decision/<int:review_id>")
    @login_required
    def staff_decision(team_id,review_id):
        hub_access(team_id,True)
        db=get_db()
        row=db.execute("SELECT * FROM staff_reviews WHERE id=? AND team_id=?",(review_id,team_id)).fetchone()
        if not row: abort(404)
        task_in_team(team_id,row["task_id"])
        if row["author_id"]==g.user["id"]: abort(403,"A separate reviewer must approve your work.")
        decision=request.form.get("decision")
        if decision not in ("approved","changes"): abort(400)
        feedback=field("feedback",3000,decision=="changes")
        with db:
            if not db.execute("UPDATE staff_reviews SET status=?,reviewer_id=?,feedback=? WHERE id=? AND team_id=? AND status='pending'",(decision,g.user["id"],feedback,review_id,team_id)).rowcount: abort(409)
        return redirect(url_for("staff_hub",team_id=team_id))

    @app.post("/teams/<int:team_id>/workspace/time/<int:task_id>")
    @login_required
    def staff_log_time(team_id,task_id):
        _,role,_=hub_access(team_id)
        task=task_in_team(team_id,task_id)
        if role=="viewer" or task["assignee_id"]!=g.user["id"]: abort(403)
        raw=request.form.get("minutes","")
        if not raw.isascii() or not raw.isdecimal() or len(raw)>4 or not 1<=int(raw)<=1440: abort(400)
        day=valid_date(request.form.get("day"))
        if not day or day>date.today().isoformat(): abort(400)
        note=field("note",500)
        with get_db() as db:
            db.execute("BEGIN IMMEDIATE")
            total=db.execute("SELECT COALESCE(SUM(minutes),0) FROM staff_time WHERE user_id=? AND day=?",(g.user["id"],day)).fetchone()[0]
            if total+int(raw)>1440: abort(400,"Daily time cannot exceed 24 hours.")
            db.execute("INSERT INTO staff_time(team_id,task_id,user_id,day,minutes,note) VALUES(?,?,?,?,?,?)",(team_id,task_id,g.user["id"],day,int(raw),note))
        return redirect(url_for("staff_hub",team_id=team_id))

    @app.post("/teams/<int:team_id>/workspace/time/delete/<int:entry_id>")
    @login_required
    def staff_time_delete(team_id,entry_id):
        hub_access(team_id)
        with get_db() as db:
            if not db.execute("DELETE FROM staff_time WHERE id=? AND team_id=? AND user_id=?",(entry_id,team_id,g.user["id"])).rowcount: abort(404)
        return redirect(url_for("staff_hub",team_id=team_id))
