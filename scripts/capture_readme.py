"""Capture real Forgentric UI from a disposable demo instance, never personal data."""
import os
import sqlite3
import tempfile
import threading
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright

def main():
    output=Path("docs/screenshots")
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        db_path=Path(tmp)/"demo.sqlite"
        app=create_app({"DATABASE":str(db_path),"SECRET_KEY":"local-screenshot-only","TESTING":True})
        seeded=app.test_cli_runner().invoke(args=["seed-demo"])
        if seeded.exit_code: raise RuntimeError(seeded.output)
        with sqlite3.connect(db_path) as db:
            user=db.execute("SELECT id FROM users WHERE username='demo'").fetchone()[0]
            team=db.execute("INSERT INTO teams(name,description) VALUES('Example Studio','Demo workspace for a fictional indie team')").lastrowid
            db.execute("INSERT INTO team_members VALUES(?,?,'owner')",(team,user))
            dept=db.execute("INSERT INTO departments(team_id,name) VALUES(?,'Engineering')",(team,)).lastrowid
            db.execute("INSERT INTO staff_profiles VALUES(?,?,?,'Studio Lead','available',0)",(team,user,dept))
            project=db.execute("SELECT id FROM projects WHERE user_id=? ORDER BY id LIMIT 1",(user,)).fetchone()[0]
            db.execute("UPDATE projects SET team_id=? WHERE id=?",(team,project))
            db.execute("UPDATE tasks SET assignee_id=? WHERE project_id=?",(user,project))
            db.execute("INSERT INTO staff_posts(team_id,author_id,kind,body) VALUES(?,?,'announcement','The first playable milestone is ready for review.')",(team,user))
            db.execute("INSERT INTO staff_wiki(team_id,title,body) VALUES(?,'Development guidelines','Keep tasks small and test each release.')",(team,))
        server=make_server("127.0.0.1",0,app)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        url=f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
                def shot(name):
                    page.wait_for_timeout(350)
                    page.screenshot(path=str(output/(name+".png")),animations="disabled")
                page.goto(url);shot("homepage")
                page.goto(url+"/login")
                page.locator("input[name=username]").fill("demo")
                page.locator("input[name=password]").fill("ForgentricDemo!2026")
                page.locator("form button[type=submit]").first.click()
                page.wait_for_url(url+"/")
                shot("dashboard")
                page.goto(url+f"/teams/{team}/workspace");shot("staff")
                page.goto(url+"/settings")
                page.locator('input[name=theme][value=light]').check()
                page.locator("#appearance-form button").click()
                page.wait_for_url(url+"/settings")
                page.goto(url+"/");shot("light-theme")
                phone=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1,is_mobile=True,has_touch=True)
                phone.goto(url);phone.wait_for_timeout(300)
                phone.screenshot(path=str(output/"mobile.png"),animations="disabled")
                browser.close()
        finally:
            server.shutdown();thread.join(5)
            db.close()
    print("Captured five actual UI screenshots.")
if __name__=="__main__": main()
