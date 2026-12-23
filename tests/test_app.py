

import csv
import io
import re
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path

from app import create_app


class ForgentricTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.database = str(Path(self.directory.name) / "test.sqlite")
        self.app = create_app({"TESTING": True, "DATABASE": self.database, "SECRET_KEY": "test-only-secret"})
        self.client = self.app.test_client()
        self.register(self.client, "alice")

    def tearDown(self):
        self.directory.cleanup()

    def token(self, client):
        with client.session_transaction() as session:
            return session["csrf"]

    def post(self, path, data=None, client=None, follow=False):
        client = client or self.client
        values = {"csrf_token": self.token(client)}
        values.update(data or {})
        return client.post(path, data=values, follow_redirects=follow)

    def register(self, client, username):
        client.get("/register")
        response = self.post("/register", {"username": username, "password": "StrongExample123!", "confirmation": "StrongExample123!"}, client, True)
        self.assertEqual(response.status_code, 200)

    def project(self, title="Village prototype"):
        self.client.get("/projects/new")
        response = self.post("/projects/new", {"title": title, "description": "Build a small playable village.", "engine": "Roblox"})
        self.assertEqual(response.status_code, 302)
        return int(re.search(r"/projects/(\d+)$", response.location)[1])

    def query(self, statement, values=()):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.row_factory = sqlite3.Row
            return db.execute(statement, values).fetchall()

    def task(self, project_id, **overrides):
        self.client.get("/tasks/new")
        data = dict(project_id=str(project_id), title="Build starting area", description="Include a spawn point.", status="todo", priority="high", due_date="2027-01-15")
        data.update(overrides)
        response = self.post("/tasks/new", data)
        self.assertEqual(response.status_code, 302)
        return self.query("SELECT MAX(id) AS id FROM tasks")[0]["id"]

    def test_account_password_hash_and_login(self):
        stored = self.query("SELECT password_hash FROM users WHERE username='alice'")[0][0]
        self.assertNotEqual(stored, "StrongExample123!")
        self.post("/logout", follow=True)
        bad = self.post("/login", {"username": "alice", "password": "wrong"})
        self.assertEqual(bad.status_code, 400)
        good = self.post("/login", {"username": "ALICE", "password": "StrongExample123!"}, follow=True)
        self.assertEqual(good.status_code, 200)
        self.assertIn(b"Let's make progress", good.data)

    def test_duplicate_username_rejected_case_insensitively(self):
        other = self.app.test_client()
        other.get("/register")
        response = self.post("/register", {"username": "ALICE", "password": "StrongExample123!", "confirmation": "StrongExample123!"}, other)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(self.query("SELECT id FROM users")), 1)

    def test_unauthenticated_redirect_and_csrf(self):
        other = self.app.test_client()
        self.assertEqual(other.get("/projects").status_code, 302)
        self.assertEqual(self.client.post("/projects/new", data={"title": "Missing token"}).status_code, 400)
        self.assertFalse(self.query("SELECT id FROM projects"))

    def test_full_project_task_and_milestone_lifecycle(self):
        project_id = self.project()
        self.client.get(f"/projects/{project_id}/milestones/new")
        response = self.post(f"/projects/{project_id}/milestones/new", {"title": "First playable", "due_date": "2027-01-20"})
        self.assertEqual(response.status_code, 302)
        milestone_id = self.query("SELECT id FROM milestones")[0][0]
        task_id = self.task(project_id, milestone_id=str(milestone_id))
        board = self.client.get(f"/projects/{project_id}")
        self.assertEqual(board.status_code, 200)
        self.assertIn(b"First playable", board.data)
        self.assertEqual(self.client.get(f"/tasks/{task_id}/edit").status_code, 200)
        response = self.post(f"/tasks/{task_id}/status", {"status": "done"}, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.query("SELECT status FROM tasks WHERE id=?", (task_id,))[0][0], "done")
        self.assertIn(b"100%", response.data)
        response = self.post(f"/tasks/{task_id}/edit", {"project_id": str(project_id), "title": "Edited task", "description": "Updated", "status": "doing", "priority": "medium", "milestone_id": str(milestone_id)})
        self.assertEqual(response.status_code, 302)
        self.post(f"/milestones/{milestone_id}/delete")
        self.assertIsNone(self.query("SELECT milestone_id FROM tasks WHERE id=?", (task_id,))[0][0])
        self.post(f"/tasks/{task_id}/delete")
        self.assertFalse(self.query("SELECT id FROM tasks"))
        self.post(f"/projects/{project_id}/delete")
        self.assertFalse(self.query("SELECT id FROM projects"))

    def test_cross_account_read_write_and_export_are_blocked(self):
        project_id = self.project()
        task_id = self.task(project_id)
        other = self.app.test_client()
        self.register(other, "bob")
        for path in (f"/projects/{project_id}", f"/projects/{project_id}/edit", f"/tasks/{task_id}/edit", f"/export.csv?project={project_id}"):
            self.assertEqual(other.get(path).status_code, 404)
        for path, data in ((f"/tasks/{task_id}/status", {"status": "done"}), (f"/tasks/{task_id}/delete", {}), (f"/projects/{project_id}/delete", {}), ("/tasks/new", {"project_id": str(project_id), "title": "Injected", "status": "todo", "priority": "low"})):
            self.assertEqual(self.post(path, data, other).status_code, 404)
        self.assertNotIn(b"Village prototype", other.get("/").data)
        self.assertNotIn(b"Village prototype", other.get("/tasks").data)
        self.assertNotIn(b"Village prototype", other.get("/export.csv").data)
        self.assertEqual(self.query("SELECT status FROM tasks WHERE id=?", (task_id,))[0][0], "todo")

    def test_milestone_cannot_be_attached_to_another_project(self):
        first = self.project("First")
        second = self.project("Second")
        self.client.get(f"/projects/{first}/milestones/new")
        self.post(f"/projects/{first}/milestones/new", {"title": "First goal"})
        milestone_id = self.query("SELECT id FROM milestones")[0][0]
        response = self.post("/tasks/new", {"project_id": str(second), "milestone_id": str(milestone_id), "title": "Wrong link", "status": "todo", "priority": "high"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(self.query("SELECT id FROM tasks"))

    def test_search_filters_and_archiving(self):
        project_id = self.project()
        self.task(project_id)
        self.task(project_id, title="Write dialogue", priority="low", status="done")
        page = self.client.get("/tasks?q=starting&priority=high&status=todo")
        self.assertIn(b"Build starting area", page.data)
        self.assertNotIn(b"Write dialogue", page.data)
        archived = self.post(f"/projects/{project_id}/edit", {"title": "Village prototype", "engine": "Roblox", "archived": "1"})
        self.assertEqual(archived.status_code, 302)
        self.assertNotIn(b"Village prototype", self.client.get("/").data)
        self.assertNotIn(b"Build starting area", self.client.get("/tasks").data)
        self.assertIn(b"Village prototype", self.client.get("/projects?archived=1").data)

    def test_invalid_fields_and_dates_do_not_create_tasks(self):
        project_id = self.project()
        for changes in ({"title": ""}, {"status": "hacked"}, {"priority": "urgent"}, {"due_date": "2027-02-30"}, {"due_date": "not-a-date"}, {"title": "a" * 161}):
            data = {"project_id": str(project_id), "title": "Valid title", "status": "todo", "priority": "medium"}
            data.update(changes)
            self.assertEqual(self.post("/tasks/new", data).status_code, 400)
        self.assertFalse(self.query("SELECT id FROM tasks"))

    def test_json_status_update_and_invalid_status(self):
        project_id = self.project()
        task_id = self.task(project_id)
        response = self.client.post(f"/tasks/{task_id}/status", data={"csrf_token": self.token(self.client), "status": "doing"}, headers={"Accept": "application/json"})
        self.assertEqual(response.json, {"ok": True, "status": "doing"})
        self.assertEqual(self.post(f"/tasks/{task_id}/status", {"status": "bad"}).status_code, 400)

    def test_export_is_private_valid_csv_and_neutralises_formulas(self):
        project_id = self.project("=SUM(1,2)")
        self.task(project_id, title='Task with a comma, and "quotes"', description="=1+1")
        response = self.client.get("/export.csv")
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response.headers["Content-Disposition"])
        rows = list(csv.reader(io.StringIO(response.get_data(as_text=True))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][0], "'=SUM(1,2)")
        self.assertEqual(rows[1][1], 'Task with a comma, and "quotes"')
        self.assertEqual(rows[1][2], "'=1+1")

    def test_html_is_escaped_and_search_is_parameterised(self):
        project_id = self.project("<script>alert(1)</script>")
        page = self.client.get(f"/projects/{project_id}")
        self.assertNotIn(b"<script>alert(1)</script>", page.data)
        self.assertIn(b"&lt;script&gt;", page.data)
        self.assertEqual(self.client.get("/projects?q=%27%20OR%201=1--").status_code, 200)
        self.assertEqual(len(self.query("SELECT id FROM users")), 1)

    def test_project_delete_cascades(self):
        project_id = self.project()
        self.task(project_id)
        self.post(f"/projects/{project_id}/delete")
        self.assertFalse(self.query("SELECT id FROM tasks"))

    def test_demo_command_is_repeatable_and_pages_render(self):
        runner = self.app.test_cli_runner()
        first = runner.invoke(args=["seed-demo"])
        self.assertEqual(first.exit_code, 0, first.output)
        self.assertIn("Demo ready", first.output)
        second = runner.invoke(args=["seed-demo"])
        self.assertEqual(second.exit_code, 0, second.output)
        self.assertIn("No data was changed", second.output)
        self.post("/logout", follow=True)
        self.post("/login", {"username": "demo", "password": "ForgentricDemo!2026"}, follow=True)
        for path in ("/", "/projects", "/tasks", "/projects/new", "/tasks/new"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_data_persists_across_app_instances(self):
        project_id = self.project("Saved work")
        self.task(project_id)
        second_app = create_app({"TESTING": True, "DATABASE": self.database, "SECRET_KEY": "other-test-secret"})
        client = second_app.test_client()
        client.get("/login")
        response = self.post("/login", {"username": "alice", "password": "StrongExample123!"}, client, True)
        self.assertIn(b"Saved work", response.data)


if __name__ == "__main__":
    unittest.main()
