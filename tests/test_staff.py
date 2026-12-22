"""Organization hub permission and lifecycle regression tests."""
import sqlite3, tempfile, unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from app import create_app

class StaffTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/"db.sqlite"
        self.app=create_app({"TESTING":True,"SECRET_KEY":"test-only","DATABASE":str(self.path)})
        self.owner,self.editor,self.viewer,self.outsider=[self.app.test_client() for _ in range(4)]
        self.clients=(self.owner,self.editor,self.viewer,self.outsider)
        for client,name in zip(self.clients,("owner","editor","viewer","outsider")):
            client.get("/register")
            self.post(client,"/register",{"username":name,"password":"TestPassword123!","confirmation":"TestPassword123!"})
            client.get("/")
        self.post(self.owner,"/teams/new",{"name":"Example Studio"})
        self.team=self.query("SELECT id FROM teams")[0][0]
        self.base=f"/teams/{self.team}/workspace"
        for client,name,role in ((self.editor,"editor","editor"),(self.viewer,"viewer","viewer")):
            self.post(self.owner,f"/teams/{self.team}/invite",{"username":name,"role":role})
            invite=self.query("SELECT team_invites.id FROM team_invites JOIN users ON users.id=team_invites.user_id WHERE username=?",(name,))[0][0]
            self.post(client,f"/teams/invitations/{invite}/accept")
        self.editor_id=self.query("SELECT id FROM users WHERE username='editor'")[0][0]
        r=self.post(self.owner,"/projects/new",{"title":"Shared prototype","engine":"Roblox","team_id":str(self.team)})
        self.project=int(r.location.rsplit("/",1)[-1])
        self.post(self.owner,"/tasks/new",{"project_id":str(self.project),"title":"Assigned task","assignee_id":str(self.editor_id),"status":"todo"})
        self.task=self.query("SELECT id FROM tasks")[0][0]
    def tearDown(self): self.tmp.cleanup()
    def query(self,sql,args=()):
        with closing(sqlite3.connect(self.path)) as db: return db.execute(sql,args).fetchall()
    def post(self,client,url,data=None):
        with client.session_transaction() as session: token=session["csrf"]
        return client.post(url,data={**(data or {}),"csrf_token":token})
    def test_hub_roles_and_live_digest(self):
        self.assertEqual(self.outsider.get(self.base).status_code,404)
        self.assertEqual(self.viewer.get(self.base).status_code,200)
        self.assertIn(b"Assigned task",self.editor.get(self.base).data)
        self.assertNotIn(b"Shared prototype",self.owner.get("/projects?scope=personal").data)
        self.assertEqual(self.outsider.get(self.base+"/check").status_code,404)
        old=self.editor.get(self.base+"/check").json["version"]
        self.assertEqual(self.post(self.viewer,self.base+"/post",{"kind":"announcement","body":"No"}).status_code,403)
        self.assertEqual(self.post(self.owner,self.base+"/post",{"kind":"announcement","body":"Ship today"}).status_code,302)
        self.assertIn(b"Ship today",self.viewer.get(self.base).data)
        self.assertNotEqual(old,self.editor.get(self.base+"/check").json["version"])
        self.assertEqual(self.post(self.viewer,self.base+"/post",{"kind":"message","body":"Test <script>"}).status_code,302)
        self.assertIn(b"Test &lt;script&gt;",self.owner.get(self.base).data)
        self.assertEqual(self.post(self.outsider,self.base+"/post",{"kind":"message","body":"No"}).status_code,404)
    def test_departments_and_manager_grants(self):
        self.assertEqual(self.post(self.editor,self.base+"/department",{"name":"QA"}).status_code,403)
        self.assertEqual(self.post(self.owner,self.base+"/department",{"name":"QA"}).status_code,302)
        dep=self.query("SELECT id FROM departments")[0][0]
        self.assertEqual(self.post(self.editor,self.base+f"/profile/{self.editor_id}",{"availability":"busy","manager":"1","title":"Boss"}).status_code,302)
        self.assertEqual(self.query("SELECT manager,title,availability FROM staff_profiles"),[(0,"","busy")])
        self.assertEqual(self.post(self.owner,self.base+f"/profile/{self.editor_id}",{"manager":"1","title":"QA Lead","department_id":str(dep)}).status_code,302)
        self.assertEqual(self.query("SELECT manager,title FROM staff_profiles"),[(1,"QA Lead")])
        self.assertEqual(self.post(self.editor,self.base+"/post",{"kind":"announcement","body":"Manager update"}).status_code,302)
        self.assertEqual(self.post(self.editor,self.base+"/department",{"name":"Art"}).status_code,302)
        self.assertEqual(self.post(self.editor,f"/teams/{self.team}/delete",{}).status_code,403)
        self.assertEqual(self.post(self.owner,f"/teams/{self.team}/members/{self.editor_id}/remove",{}).status_code,302)
        self.assertEqual(self.editor.get(self.base).status_code,404)
        self.assertEqual(self.query("SELECT COUNT(*) FROM staff_profiles"),[(0,)])
    def test_wiki_versions_and_conflict(self):
        url=self.base+"/wiki"
        self.assertEqual(self.post(self.viewer,url,{"title":"Guide","body":"Read only"}).status_code,403)
        r=self.post(self.editor,url,{"title":"Guide","body":"First version"});self.assertEqual(r.status_code,302)
        path=r.location
        self.assertEqual(self.post(self.editor,path,{"revision":"1","title":"Guide","body":"Second version"}).status_code,302)
        self.assertEqual(self.post(self.editor,path,{"revision":"1","title":"Guide","body":"Stale"}).status_code,409)
        self.assertIn(b"First version",self.viewer.get(path).data)
        self.assertIn(b"Second version",self.viewer.get(path).data)
        self.assertEqual(self.outsider.get(path).status_code,404)
    def test_review_and_time_privacy(self):
        path=self.base+f"/review/{self.task}"
        self.assertEqual(self.post(self.viewer,path,{"note":"No"}).status_code,403)
        self.assertEqual(self.post(self.editor,path,{"note":"Ready for review"}).status_code,302)
        self.assertEqual(self.post(self.editor,path,{"note":"Duplicate"}).status_code,409)
        review=self.query("SELECT id FROM staff_reviews")[0][0]
        decision=self.base+f"/decision/{review}"
        self.assertEqual(self.post(self.editor,decision,{"decision":"approved"}).status_code,403)
        self.assertEqual(self.post(self.owner,decision,{"decision":"approved"}).status_code,302)
        self.assertEqual(self.query("SELECT status FROM staff_reviews"),[("approved",)])
        log=self.base+f"/time/{self.task}"
        self.assertEqual(self.post(self.editor,log,{"minutes":"45","day":date.today().isoformat(),"note":"Private time note"}).status_code,302)
        self.assertEqual(self.post(self.editor,log,{"minutes":"1440","day":date.today().isoformat()}).status_code,400)
        self.assertIn(b"Private time note",self.owner.get(self.base).data)
        self.assertNotIn(b"Private time note",self.viewer.get(self.base).data)
        self.assertIn(b"Private time note",self.editor.get(self.base).data)
        self.post(self.owner,f"/projects/{self.project}/edit",{"title":"Private again","engine":"Roblox","team_id":""})
        self.assertNotIn(b"Ready for review",self.viewer.get(self.base).data)
        self.assertEqual(self.query("SELECT COUNT(*) FROM staff_reviews"),[(0,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM staff_time"),[(0,)])
if __name__=="__main__": unittest.main()
