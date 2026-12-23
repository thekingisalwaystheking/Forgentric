"""Public-product and collaboration regression tests."""
import tempfile
import unittest
import sqlite3
from contextlib import closing
from pathlib import Path

from app import create_app


class CollaborationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "data.sqlite")
        self.app = create_app({"TESTING": True, "DATABASE": self.db, "SECRET_KEY": "test-only"})
        self.owner, self.editor, self.viewer, self.stranger = (self.app.test_client() for _ in range(4))
        for client, name in zip((self.owner, self.editor, self.viewer, self.stranger),
                                ("owner", "editor", "viewer", "stranger")):
            client.get("/register")
            self.assertEqual(self.post(client, "/register", {"username":name, "password":"TestPassword!42",
                 "confirmation":"TestPassword!42"}, follow=True).status_code, 200)

    def tearDown(self):
        self.tmp.cleanup()

    def post(self, client, path, data=None, follow=False):
        with client.session_transaction() as state:
            token = state["csrf"]
        return client.post(path, data={"csrf_token":token, **(data or {})}, follow_redirects=follow)

    def query(self, sql, params=()):
        with closing(sqlite3.connect(self.db)) as db, db:
            return db.execute(sql, params).fetchall()

    def team(self):
        r = self.post(self.owner, "/teams/new", {"name":"Example studio"}, True)
        self.assertEqual(r.status_code, 200)
        return self.query("SELECT id FROM teams")[0][0]

    def invite(self, team_id, name, role):
        self.assertEqual(self.post(self.owner, f"/teams/{team_id}/invite",
                                  {"username":name,"role":role}).status_code, 302)
        return self.query("SELECT team_invites.id FROM team_invites JOIN users ON users.id=team_invites.user_id WHERE username=?", (name,))[0][0]

    def project(self, team_id="", name="Shared game"):
        r = self.post(self.owner, "/projects/new",
                      {"title":name,"engine":"Roblox","team_id":str(team_id)})
        self.assertEqual(r.status_code, 302)
        return int(r.location.split("/")[-1])

    def task(self, client, project_id, **fields):
        r = self.post(client, "/tasks/new", {"project_id":str(project_id),"title":"Prototype",
                     "status":"todo","priority":"high", **fields})
        return r

    def test_public_and_auth_existing_private_workspace(self):
        c = self.app.test_client()
        for url in ("/","/about","/login","/register"):
            self.assertEqual(c.get(url).status_code, 200)
        self.assertIn(b"From a spark", c.get("/").data)
        self.assertIn(b"journey-scene", c.get("/about").data)
        self.assertIn(b"Let's make progress", self.owner.get("/").data)
        self.assertEqual(c.get("/teams").status_code, 302)

    def test_invitation_acceptance_role_permissions_and_export(self):
        team = self.team()
        project = self.project(team)
        editor_invite = self.invite(team,"editor","editor")
        viewer_invite = self.invite(team,"viewer","viewer")
        self.assertEqual(self.editor.get(f"/projects/{project}").status_code,404)
        self.assertEqual(self.post(self.stranger,f"/teams/invitations/{editor_invite}/accept").status_code,404)
        self.assertEqual(self.post(self.editor,f"/teams/invitations/{editor_invite}/accept",follow=True).status_code,200)
        self.assertEqual(self.post(self.viewer,f"/teams/invitations/{viewer_invite}/accept",follow=True).status_code,200)
        self.assertEqual(self.editor.get(f"/projects/{project}").status_code,200)
        editor_id=self.query("SELECT id FROM users WHERE username='editor'")[0][0]
        self.assertEqual(self.task(self.editor,project,assignee_id=str(editor_id)).status_code,302)
        task=self.query("SELECT id FROM tasks")[0][0]
        self.assertEqual(self.query("SELECT assignee_id FROM tasks")[0][0],editor_id)
        self.assertEqual(self.post(self.editor,f"/tasks/{task}/status",{"status":"done"}).status_code,302)
        self.assertEqual(self.viewer.get(f"/projects/{project}").status_code,200)
        self.assertIn(b"Viewer access",self.viewer.get(f"/projects/{project}").data)
        self.assertNotIn(b"Edit / share project",self.viewer.get(f"/projects/{project}").data)
        self.assertEqual(self.viewer.get(f"/tasks/{task}/edit").status_code,403)
        self.assertEqual(self.post(self.viewer,f"/tasks/{task}/status",{"status":"todo"}).status_code,403)
        self.assertEqual(self.task(self.viewer,project).status_code,403)
        self.assertEqual(self.editor.get(f"/projects/{project}/edit").status_code,403)
        self.assertEqual(self.post(self.editor,f"/projects/{project}/delete").status_code,403)
        self.assertEqual(self.post(self.editor,f"/teams/{team}/invite",{"username":"stranger","role":"editor"}).status_code,403)
        self.assertIn(b"Prototype", self.viewer.get(f"/export.csv?project={project}").data)
        self.assertEqual(self.stranger.get(f"/export.csv?project={project}").status_code,404)
        self.assertNotIn(b"Shared game", self.stranger.get("/analytics").data)
        self.assertNotIn(b"Prototype", self.stranger.get("/tasks").data)
        self.assertIn(b"Shared game", self.editor.get("/analytics").data)
        self.assertEqual(self.viewer.get("/teams").status_code,200)

    def test_private_projects_cannot_be_shared_by_non_member(self):
        team=self.team()
        self.assertEqual(self.post(self.stranger,"/projects/new",
            {"title":"Injected","team_id":str(team)}).status_code,400)
        project=self.project()
        self.assertEqual(self.editor.get(f"/projects/{project}").status_code,404)

    def test_removal_revokes_access_and_preserves_departing_owners_work(self):
        team=self.team()
        invite=self.invite(team,"editor","editor")
        self.post(self.editor,f"/teams/invitations/{invite}/accept",follow=True)
        shared=self.project(team)
        self.post(self.editor,"/projects/new",{"title":"Editor's game","team_id":str(team)})
        editor_project=self.query("SELECT id FROM projects WHERE title=?",("Editor's game",))[0][0]
        editor_id=self.query("SELECT id FROM users WHERE username='editor'")[0][0]
        self.assertEqual(self.task(self.editor,shared,assignee_id=str(editor_id)).status_code,302)
        self.assertEqual(self.owner.get(f"/projects/{editor_project}").status_code,200)
        self.assertEqual(self.post(self.owner,f"/teams/{team}/members/{editor_id}/remove").status_code,302)
        self.assertEqual(self.editor.get(f"/projects/{shared}").status_code,404)
        self.assertEqual(self.owner.get(f"/projects/{editor_project}").status_code,404)
        self.assertEqual(self.editor.get(f"/projects/{editor_project}").status_code,200)
        self.assertIsNone(self.query("SELECT assignee_id FROM tasks")[0][0])

    def test_invalid_assignee_and_cross_workspace_task_move(self):
        team=self.team()
        project=self.project(team)
        private=self.project("", "Private")
        stranger=self.query("SELECT id FROM users WHERE username='stranger'")[0][0]
        self.assertEqual(self.task(self.owner,project,assignee_id=str(stranger)).status_code,400)
        self.assertEqual(self.task(self.owner,project).status_code,302)
        task=self.query("SELECT id FROM tasks")[0][0]
        r=self.post(self.owner,f"/tasks/{task}/edit",{"project_id":str(private),"title":"Try move","status":"todo","priority":"high"})
        self.assertEqual(r.status_code,400)
        self.assertEqual(self.query("SELECT project_id FROM tasks")[0][0],project)

    def test_decline_and_cancel_invitation(self):
        team=self.team()
        invite=self.invite(team,"editor","editor")
        self.assertEqual(self.post(self.editor,f"/teams/invitations/{invite}/decline").status_code,302)
        self.assertEqual(self.editor.get(f"/teams/{team}").status_code,404)
        invite=self.invite(team,"editor","editor")
        self.assertEqual(self.post(self.owner,f"/teams/{team}/invitations/{invite}/cancel").status_code,302)
        self.assertEqual(self.post(self.editor,f"/teams/invitations/{invite}/accept").status_code,404)

    def test_delete_team_keeps_projects(self):
        team=self.team()
        p=self.project(team)
        self.task(self.owner,p)
        self.assertEqual(self.post(self.owner,f"/teams/{team}/delete").status_code,302)
        self.assertEqual(self.owner.get(f"/projects/{p}").status_code,200)
        self.assertIsNone(self.query("SELECT team_id FROM projects")[0][0])
        self.assertEqual(len(self.query("SELECT id FROM tasks")),1)

    def test_password_change(self):
        self.assertEqual(self.owner.get("/settings").status_code,200)
        self.assertEqual(self.post(self.owner,"/settings",{"current_password":"wrong","password":"NewPassword!1","confirmation":"NewPassword!1"}).status_code,400)
        self.assertEqual(self.post(self.owner,"/settings",{"current_password":"TestPassword!42","password":"NewPassword!1","confirmation":"NewPassword!1"},True).status_code,200)
        self.assertEqual(self.post(self.owner,"/login",{"username":"owner","password":"NewPassword!1"},True).status_code,200)

    def test_game_design_plan_shared_roles_and_lifecycle(self):
        team = self.team()
        project = self.project(team)
        editor_invite = self.invite(team, "editor", "editor")
        viewer_invite = self.invite(team, "viewer", "viewer")
        self.post(self.editor, f"/teams/invitations/{editor_invite}/accept", follow=True)
        self.post(self.viewer, f"/teams/invitations/{viewer_invite}/accept", follow=True)
        route = f"/projects/{project}/design"
        self.assertEqual(self.stranger.get(route).status_code, 404)
        self.assertEqual(self.editor.get(route).status_code, 200)
        content = {"pitch":"Explore the cultivation world", "core_loop":"Explore and grow", "platforms":"Roblox",
                   "technical_plan":"Prototype server validation", "release_plan":"First playable village"}
        self.assertEqual(self.post(self.editor, route, content).status_code, 302)
        self.assertIn(b"Explore the cultivation world", self.viewer.get(route).data)
        self.assertEqual(self.post(self.viewer, route, {"pitch":"unapproved edit"}).status_code, 403)
        self.assertIn(b"Explore the cultivation world", self.owner.get(route).data)
        self.post(self.owner, f"/projects/{project}/delete")
        self.assertFalse(self.query("SELECT project_id FROM project_designs"))

    def test_v1_schema_migration(self):
        # Simulate the original schema; the migration is additive and can rerun.
        v1=str(Path(self.tmp.name)/"v1.sqlite")
        sql=Path("schema.sql").read_text().split("-- Forgentric v2 collaboration")[0]
        with closing(sqlite3.connect(v1)) as db, db:
            db.executescript(sql)
            db.execute("INSERT INTO users(username,password_hash) VALUES ('old','hash')")
            db.execute("INSERT INTO projects(user_id,title) VALUES (1,'Original game')")
            db.execute("INSERT INTO tasks(project_id,title) VALUES (1,'Original task')")
        for _ in range(2):
            create_app({"TESTING":True,"DATABASE":v1,"SECRET_KEY":"migration-test"})
        with closing(sqlite3.connect(v1)) as db, db:
            self.assertEqual(db.execute("SELECT title,team_id FROM projects").fetchone(),("Original game",None))
            self.assertEqual(db.execute("SELECT title,assignee_id FROM tasks").fetchone(),("Original task",None))


if __name__ == "__main__":
    unittest.main()
