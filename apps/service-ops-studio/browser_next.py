"""Real Chromium acceptance for the v0.2.0 local UI; only fictional data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
import os, socket, subprocess, sys,time
from playwright.sync_api import sync_playwright,expect
import engine as E
import auth as A
from browser_smoke import capture,ROOT

def run():
    with TemporaryDirectory() as temp:
        path=Path(temp)/"studio.sqlite3"
        db=E.connect(path);E.seed(db);auth=A.AuthStore(db)
        auth.bootstrap_admin("demo-admin","Synthetic-Test-Password-01")
        auth.create_user("demo-requester","Synthetic-Test-Password-02","requester","demo-admin")
        auth.create_user("demo-viewer","Synthetic-Test-Password-03","viewer","demo-admin")
        db.close()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        base=f"http://127.0.0.1:{port}"
        server=subprocess.Popen([sys.executable,str(ROOT/"app.py"),"--protected","--db",str(path),"--port",str(port)],cwd=ROOT)
        try:
            for _ in range(100):
                try:
                    with urlopen(base+"/api/session",timeout=.5):break
                except OSError:time.sleep(.1)
            else:raise RuntimeError("Server did not start")
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True)
                page=browser.new_page(viewport={"width":1440,"height":900})
                page.set_default_timeout(12000)
                errors=[];external=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("request",lambda req:external.append(req.url) if not req.url.startswith(base+"/") and not req.url.startswith("blob:") else None)
                page.goto(base)
                def login(user,password):
                    page.get_by_label("Username",exact=True).fill(user)
                    page.get_by_label("Password",exact=True).fill(password)
                    page.get_by_role("button",name="Sign in",exact=True).click()
                login("demo-admin","Synthetic-Test-Password-01")
                expect(page.get_by_role("heading",name="Operations overview")).to_be_visible()
                page.get_by_role("button",name="ITSM chatbot",exact=True).click()
                page.get_by_label("Question",exact=True).fill("demo portal timeout")
                page.get_by_role("button",name="Ask chatbot").click()
                expect(page.get_by_role("heading",name="#6 · Troubleshoot demo timeout")).to_be_visible()
                capture(page,"studio-chatbot-v020")
                page.get_by_role("button",name="AI agent workspace",exact=True).click()
                page.get_by_role("button",name="Run agent plan").click()
                expect(page.get_by_text("Actions performed: none",exact=True)).to_be_visible()
                capture(page,"studio-agent-workspace-v020")
                page.get_by_role("button",name="Workflow designer",exact=True).click()
                expect(page.get_by_label("Distinct approval quorum")).to_be_visible()
                page.get_by_role("button",name="CMDB import",exact=True).click()
                page.get_by_role("button",name="Validate import").click()
                expect(page.get_by_role("heading",name="Import preview")).to_be_visible()
                page.get_by_role("button",name="Commit validated import").click()
                expect(page.get_by_role("heading",name="Import committed")).to_be_visible()
                page.get_by_role("button",name="SLA calendar",exact=True).click()
                expect(page.get_by_label("Calendar configuration JSON")).to_be_visible()
                page.get_by_role("button",name="Integrations",exact=True).click()
                page.get_by_role("button",name="Register manifest").click()
                expect(page.get_by_role("heading",name="Example review integration")).to_be_visible()
                page.get_by_role("button",name="Sign out",exact=True).click()
                login("demo-requester","Synthetic-Test-Password-02")
                expect(page.get_by_role("heading",name="Service portal")).to_be_visible()
                expect(page.get_by_role("heading",name="Example customer portal")).to_be_visible()
                page.get_by_label("Request details for Example customer portal").fill("Fictional sandbox access")
                page.get_by_role("button",name="Preview request").click()
                page.get_by_role("button",name="Confirm and submit request").click()
                expect(page.locator("#message")).to_contain_text("submitted.")
                expect(page.get_by_role("heading",name="My requests")).to_be_visible()
                expect(page.get_by_text("Service request: Example customer portal",exact=False).last).to_be_visible()
                expect(page.get_by_role("button",name="Confirm and submit request")).to_have_count(0)
                capture(page,"studio-service-portal-v020")
                page.set_viewport_size({"width":390,"height":844})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),"Mobile portal overflows"
                page.get_by_role("button",name="Sign out",exact=True).click()
                login("demo-viewer","Synthetic-Test-Password-03")
                expect(page.get_by_role("heading",name="Operations overview")).to_be_visible()
                expect(page.get_by_role("button",name="+ New record",exact=True)).to_be_disabled()
                assert page.get_by_role("button",name="User management",exact=True).count()==0
                assert not errors,errors
                assert not external,external
                browser.close()
            print("PASS: protected browser sign-in/logout, cited knowledge, agent plan, workflow designer, CMDB preview/commit, SLA calendar, manifest registry, requester and viewer UI; mobile overflow, zero external requests.")
        finally:
            server.terminate()
            try:server.wait(timeout=5)
            except subprocess.TimeoutExpired:server.kill();server.wait()
if __name__=="__main__":run()
