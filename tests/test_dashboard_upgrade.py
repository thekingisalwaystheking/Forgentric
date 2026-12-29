import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from app import create_app
from dashboard_tools import parse_command, weekly_data, DEFAULT_WIDGETS

class DashboardUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.app=create_app({"TESTING":True,"DATABASE":str(Path(self.tmp.name)/"test.sqlite"),"SECRET_KEY":"test"})
        self.client=self.app.test_client()
        self.register(self.client,"alice")
        self.project=self.add_project(self.client,"Cultivation World")
        self.second=self.add_project(self.client,"Ranked Arena UI")
    def tearDown(self): self.tmp.cleanup()
    def post(self,client,path,**kwargs):
        with client.session_transaction() as session: csrf=session["csrf"]
        return client.post(path,data={"csrf_token":csrf,**kwargs},headers={"Accept":"application/json"})
    def register(self,client,name):
        client.get("/register")
        self.post(client,"/register",username=name,password="StrongExample123!",confirmation="StrongExample123!")
        client.get("/")
    def add_project(self,client,title):
        r=self.post(client,"/projects/new",title=title,engine="Roblox")
        return int(r.location.rsplit("/",1)[1])
    def test_parser_projects_and_schedule(self):
        drafts=parse_command("Work on Cultivation World this morning, then test Ranked Arena UI tomorrow at 4 PM high priority",
            [{"id":1,"title":"Cultivation World"},{"id":2,"title":"Ranked Arena UI"}],date(2026,12,29))
        self.assertEqual([d["project_id"] for d in drafts],[1,2])
        self.assertEqual([d["due_date"] for d in drafts],["2026-12-29","2026-12-30"])
        self.assertEqual([d["scheduled_time"] for d in drafts],["09:00","16:00"])
        self.assertEqual(drafts[1]["priority"],"high")
    def test_preview_save_and_completion(self):
        r=self.post(self.client,"/dashboard/command/preview",command="Build Cultivation World today at 4 PM; test Ranked Arena UI tomorrow")
        self.assertEqual(r.status_code,200)
        drafts=r.json["tasks"]
        self.assertEqual(drafts[0]["project_id"],self.project)
        self.assertEqual(drafts[0]["scheduled_time"],"16:00")
        self.assertEqual(self.post(self.client,"/dashboard/command/save",tasks=json.dumps(drafts)).json["count"],2)
        page=self.client.get("/")
        self.assertIn(b"Build Cultivation World",page.data)
        self.assertIn(b"16:00",page.data)
        self.assertEqual(self.post(self.client,"/tasks/1/status",status="done").status_code,200)
        self.assertIn(b"10 <span>XP",self.client.get("/").data)
    def test_batch_is_atomic_and_private(self):
        other=self.app.test_client()
        self.register(other,"bob")
        private=self.add_project(other,"Private")
        good={"project_id":self.project,"title":"Good","priority":"medium"}
        bad={**good,"project_id":private,"title":"Private task"}
        r=self.post(self.client,"/dashboard/command/save",tasks=json.dumps([good,bad]))
        self.assertEqual(r.status_code,400)
        self.assertNotIn(b"Good",self.client.get("/tasks").data)
        self.assertNotIn(b"Private task",other.get("/tasks").data)
    def test_widget_selection_and_focus(self):
        r=self.post(self.client,"/dashboard/widgets",widget="weekly")
        self.assertEqual(r.status_code,302)
        page=self.client.get("/")
        self.assertIn(b"Weekly progress",page.data)
        self.assertNotIn(b"Daily plan",page.data)
        self.post(self.client,"/dashboard/widgets",reset="1")
        self.assertIn(b"Daily plan",self.client.get("/").data)
        self.post(self.client,"/dashboard/focus",project_id=self.project,minutes="45",day=date.today().isoformat())
        self.assertIn(b"45<small>m",self.client.get("/").data)
    def test_canvas_and_chart_range(self):
        import re
        page=self.client.get("/")
        self.assertIn(b'class="fg-topnav"',page.data)
        self.assertIn(b'Growth & score',page.data)
        self.assertEqual(len(DEFAULT_WIDGETS),13)
        payload=re.search(rb'id="fg-chart-data">(.*?)</script>',page.data,re.S)
        history=json.loads(payload.group(1))
        self.assertEqual(len(history),28)
        self.assertEqual(history[-1]["day"],date.today().isoformat())
        for period in (7,14,28):
            self.assertIn(f'data-chart-period="{period}"'.encode(),page.data)
        studio=self.client.get("/dashboard/widgets")
        self.assertIn(b'Widget studio',studio.data)
        self.assertIn(b'value="score"',studio.data)

    def test_chart_uses_real_completion_dates(self):
        tasks=[dict(created_at="2026-12-01 10:00",completed_at="2026-12-29 09:00",due_date=None,status="done"),
               dict(created_at="2026-12-28 10:00",completed_at=None,due_date=None,status="done")]
        history=weekly_data(tasks,date(2026,12,29),28)
        self.assertEqual(sum(day["completed"] for day in history),1)
        self.assertEqual(history[-1]["completed"],1)
        self.assertEqual(sum(day["created"] for day in history),1)

    def test_invalid_time_and_csrf(self):
        r=self.post(self.client,"/dashboard/command/preview",command="Test Cultivation World at 99:00")
        self.assertEqual(r.status_code,400)
        r=self.client.post("/dashboard/command/preview",data={"command":"Test"})
        self.assertEqual(r.status_code,400)

if __name__=="__main__":unittest.main()
