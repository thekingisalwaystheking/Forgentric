"""Developer workspace extensions: data, permissions and regressions."""
import io
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import patch
from app import create_app
from advanced import fetch_repository

class AdvancedTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Path(self.tmp.name)/"db.sqlite"
        self.app=create_app({"TESTING":True,"DATABASE":str(self.db),"SECRET_KEY":"test-key"})
        self.owner,self.viewer,self.editor,self.stranger=[self.app.test_client() for _ in range(4)]
        for client,name in ((self.owner,"owner"),(self.viewer,"viewer"),(self.editor,"editor"),(self.stranger,"stranger")):
            client.get("/register")
            self.assertEqual(self.post(client,"/register",{"username":name,"password":"TestingPass123","confirmation":"TestingPass123"}).status_code,302)
            client.get("/")

    def tearDown(self): self.tmp.cleanup()

    def post(self,client,path,data=None,follow=False):
        with client.session_transaction() as session: token=session["csrf"]
        return client.post(path,data={"csrf_token":token,**(data or {})},follow_redirects=follow)

    def query(self,sql,params=()):
        with closing(sqlite3.connect(self.db)) as db: return db.execute(sql,params).fetchall()

    def project(self,shared=False,template="blank"):
        team=""
        if shared:
            self.post(self.owner,"/teams/new",{"name":"Build team"})
            team=self.query("SELECT id FROM teams")[0][0]
            for client,name,role in ((self.viewer,"viewer","viewer"),(self.editor,"editor","editor")):
                self.post(self.owner,f"/teams/{team}/invite",{"username":name,"role":role})
                invite=self.query("SELECT team_invites.id FROM team_invites JOIN users ON users.id=team_invites.user_id WHERE username=?",(name,))[0][0]
                self.post(client,f"/teams/invitations/{invite}/accept")
        result=self.post(self.owner,"/projects/new",{"title":"Private title","engine":"Roblox","team_id":str(team),"template":template,"due_date":date.today().isoformat()})
        self.assertEqual(result.status_code,302)
        return int(result.location.rsplit("/",1)[-1])

    def task(self,project):
        self.post(self.owner,"/tasks/new",{"project_id":str(project),"title":"Task alpha","status":"todo","priority":"high","due_date":date.today().isoformat()})
        return self.query("SELECT id FROM tasks")[0][0]

    def test_preferences_per_account_persist_and_validate(self):
        settings={"theme":"light","accent":"violet","density":"compact","motion":"reduced","reminder_days":"3"}
        self.assertEqual(self.post(self.owner,"/settings/appearance",settings).status_code,302)
        self.assertIn(b'data-theme="light"', self.owner.get("/").data)
        self.assertIn(b'data-theme="emerald"', self.viewer.get("/").data)
        self.assertIn(b'data-accent="violet"', self.owner.get("/settings").data)
        self.assertEqual(self.post(self.owner,"/settings/appearance",dict(settings,theme="invalid")).status_code,400)
        self.assertEqual(self.query("SELECT theme FROM user_preferences"),[("light",)])

    def test_template_calendar_reminder_and_activity_privacy(self):
        p=self.project(template="game")
        self.assertEqual(self.query("SELECT COUNT(*) FROM milestones"),[(5,)])
        self.task(p)
        for page in ("/calendar","/notifications",f"/projects/{p}/studio"):
            self.assertEqual(self.owner.get(page).status_code,200)
            self.assertIn(b"Private title",self.owner.get(page).data)
        for page in ("/calendar","/notifications"):
            self.assertNotIn(b"Private title",self.stranger.get(page).data)
        self.assertEqual(self.stranger.get(f"/projects/{p}/studio").status_code,404)
        self.assertEqual(self.owner.get("/calendar?month=bogus").status_code,400)

    def test_studio_roles_item_lifecycle(self):
        p=self.project(shared=True); path=f"/projects/{p}/studio"
        data={"kind":"bug","status":"planned","title":"Collision bug","details":"Fix collision in level one"}
        self.assertEqual(self.post(self.viewer,path+"/items",data).status_code,403)
        self.assertEqual(self.post(self.stranger,path+"/items",data).status_code,404)
        self.assertEqual(self.post(self.editor,path+"/items",data).status_code,302)
        item=self.query("SELECT id FROM studio_items")[0][0]
        self.assertIn(b"Collision bug",self.viewer.get(path).data)
        self.assertEqual(self.post(self.editor,path+f"/items/{item}",dict(data,status="done",title="Fixed bug")).status_code,302)
        self.assertEqual(self.query("SELECT status,title FROM studio_items"),[("done","Fixed bug")])
        self.assertEqual(self.post(self.owner,path+f"/items/{item}",{"action":"delete"}).status_code,302)
        self.assertEqual(self.query("SELECT COUNT(*) FROM studio_items"),[(0,)])

    def test_files_download_only_authorized_and_limits(self):
        p=self.project(shared=True); path=f"/projects/{p}/studio/files"
        self.assertEqual(self.post(self.viewer,path,{"attachment":(io.BytesIO(b"test"),"test.txt")}).status_code,403)
        self.assertEqual(self.post(self.editor,path,{"attachment":(io.BytesIO(b"test"),"test.html")}).status_code,400)
        content=b"test"*40000
        self.assertEqual(self.post(self.editor,path,{"attachment":(io.BytesIO(content),"notes.txt")}).status_code,302)
        file_id=self.query("SELECT id FROM project_files")[0][0]
        r=self.viewer.get(path+f"/{file_id}")
        self.assertEqual(r.data,content); self.assertIn("attachment",r.headers["Content-Disposition"]);r.close()
        self.assertEqual(self.stranger.get(path+f"/{file_id}").status_code,404)
        self.assertEqual(self.post(self.viewer,path+f"/{file_id}/delete").status_code,403)
        self.assertEqual(self.post(self.owner,path+f"/{file_id}/delete").status_code,302)

    def test_discussion_and_issue_link_roles(self):
        p=self.project(shared=True);t=self.task(p);path=f"/tasks/{t}/discussion"
        self.assertEqual(self.stranger.get(path).status_code,404)
        self.assertEqual(self.post(self.viewer,path,{"comment":"no"}).status_code,403)
        self.assertEqual(self.post(self.editor,path,{"comment":"<script>alert(1)</script>"}).status_code,302)
        self.assertIn(b"&lt;script&gt;",self.viewer.get(path).data)
        self.assertEqual(self.post(self.editor,f"/projects/{p}/repository",{"repository":"a/b"}).status_code,403)
        self.assertEqual(self.post(self.owner,f"/projects/{p}/repository",{"repository":"https://evil.com/a/b"}).status_code,400)
        self.assertEqual(self.post(self.owner,f"/projects/{p}/repository",{"repository":"test/repo"}).status_code,302)
        self.assertEqual(self.post(self.editor,f"/tasks/{t}/issue",{"issue_number":"12"}).status_code,302)
        self.assertIn(b"github.com/test/repo/issues/12", self.viewer.get(path).data)
        self.post(self.owner,f"/projects/{p}/repository",{"repository":"other/repo"})
        self.assertEqual(self.query("SELECT COUNT(*) FROM task_issue_links"),[(0,)])

    def test_repository_refresh_mock_and_throttle(self):
        p=self.project(shared=True); path=f"/projects/{p}/repository"
        self.post(self.owner,path,{"repository":"test/repo"})
        snapshot={"description":"Example snapshot","stars":1,"items":{"commits":[{"title":"Commit title","ref":"abc"}],"issues":None}}
        with patch("advanced.fetch_repository",return_value=snapshot) as mock:
            self.assertEqual(self.post(self.viewer,path+"/refresh").status_code,403)
            self.assertEqual(self.post(self.editor,path+"/refresh").status_code,302)
            self.assertEqual(self.post(self.editor,path+"/refresh").status_code,302)
            mock.assert_called_once_with("test/repo")
        self.assertIn(b"Commit title",self.owner.get(f"/projects/{p}/studio").data)
        self.assertIn(b"Temporarily unavailable",self.owner.get(f"/projects/{p}/studio").data)
        with self.assertRaises(ValueError): fetch_repository("a/..")

    def test_backup_restore_round_trip_never_overwrites(self):
        p=self.project();self.task(p)
        runner=self.app.test_cli_runner()
        backup=Path(self.tmp.name)/"backup.sqlite"
        restored=Path(self.tmp.name)/"restored.sqlite"
        result=runner.invoke(args=["backup-db",str(backup)])
        self.assertEqual(result.exit_code,0,result.output)
        self.assertNotEqual(runner.invoke(args=["backup-db",str(backup)]).exit_code,0)
        result=runner.invoke(args=["restore-db",str(backup),str(restored)])
        self.assertEqual(result.exit_code,0,result.output)
        self.assertNotEqual(runner.invoke(args=["restore-db",str(backup),str(self.db)]).exit_code,0)
        with closing(sqlite3.connect(restored)) as db:
            self.assertEqual(db.execute("SELECT title FROM tasks").fetchone()[0],"Task alpha")
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")

if __name__=="__main__": unittest.main()
