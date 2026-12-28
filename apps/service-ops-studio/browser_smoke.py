"""Optional actual Chromium browser acceptance test, no external application requests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
import socket, subprocess, sys, time, os
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parent
def capture(page,name):
    # Only the synthetic test data is captured; off by default.
    destination=os.getenv("STUDIO_SCREENSHOT_DIR")
    if destination:
        directory=Path(destination);directory.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(directory/(name+".jpg")),type="jpeg",quality=70,full_page=False)

def run():
    with TemporaryDirectory() as tmp:
        with socket.socket() as s:
            s.bind(("127.0.0.1",0)); port=s.getsockname()[1]
        base=f"http://127.0.0.1:{port}"
        server=subprocess.Popen([sys.executable,str(ROOT/"app.py"),"--seed","--db",str(Path(tmp)/"test.sqlite3"),"--port",str(port)],cwd=ROOT)
        try:
            for _ in range(100):
                try:
                    with urlopen(base+"/api/state",timeout=.5): break
                except OSError: time.sleep(.1)
            else: raise RuntimeError("Local server did not start")
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True)
                page=browser.new_page(viewport={"width":1440,"height":900},accept_downloads=True)
                page.set_default_timeout(10000)
                errors=[];external=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("request",lambda req:external.append(req.url) if not req.url.startswith(base+"/") and not req.url.startswith("blob:") else None)
                page.goto(base+"/")
                expect(page.get_by_role("heading",name="Operations overview")).to_be_visible()
                expect(page.get_by_text("Blocked changes",exact=True)).to_be_visible()
                capture(page,"studio-overview-v012")
                # Integrated specialist review with real API calls and report export.
                page.get_by_role("button",name="Review center",exact=True).click()
                expect(page.get_by_role("heading",name="Specialist reviews")).to_be_visible()
                page.get_by_role("button",name="Run review",exact=True).click()
                expect(page.locator(".review-card").first).to_be_visible()
                expect(page.get_by_role("heading",name="#3 · Demo portal timeout")).to_be_visible()
                capture(page,"studio-operations-review")
                page.get_by_label("Review scope",exact=True).select_option("3")
                page.get_by_role("button",name="Run review",exact=True).click()
                expect(page.locator(".review-card")).to_have_count(1)
                page.get_by_text("Evidence details",exact=True).click()
                expect(page.get_by_text("Priority advice",exact=False).first).to_be_visible()
                with page.expect_download() as review_download:
                    page.get_by_role("button",name="Export review JSON").click()
                assert review_download.value.suggested_filename=="specialist-review.json"
                page.get_by_role("textbox",name="Filter review findings").fill("no match here")
                expect(page.get_by_text("No matching records in this scope.")).to_be_visible()
                page.get_by_role("textbox",name="Filter review findings").fill("")
                page.get_by_label("Review area",exact=True).select_option("governance")
                page.get_by_label("Review scope",exact=True).select_option("4")
                page.get_by_role("button",name="Run review",exact=True).click()
                expect(page.get_by_role("heading",name="#4 · Upgrade demo simulator")).to_be_visible()
                expect(page.get_by_role("heading",name="Evidence gaps")).to_be_visible()
                capture(page,"studio-governance-review")
                page.get_by_role("button",name="Open record",exact=True).click()
                expect(page.get_by_role("heading",name="Record workspace")).to_be_visible()
                page.get_by_role("button",name="Specialist review",exact=True).click()
                expect(page.get_by_label("Review area",exact=True)).to_have_value("governance")
                expect(page.get_by_label("Review scope",exact=True)).to_have_value("4")
                page.get_by_role("button",name="Overview",exact=True).click()
                # Real create, text-only rendering, and edit.
                page.get_by_role("button",name="+ New record",exact=True).click()
                title="<img src=x onerror=alert(1)> smoke incident"
                page.get_by_label("Title",exact=True).fill(title)
                page.get_by_label("Owner",exact=True).fill("Demo operator")
                page.get_by_label("Impact level",exact=True).select_option("high")
                page.get_by_label("Urgency level",exact=True).select_option("medium")
                page.get_by_role("button",name="Save record").click()
                expect(page.get_by_role("heading",name="Record workspace")).to_be_visible()
                expect(page.get_by_role("heading",name=title,exact=False)).to_be_visible()
                assert page.locator("img[src=x]").count()==0
                page.get_by_role("button",name="Edit",exact=True).click()
                page.get_by_label("Title",exact=True).fill("Smoke incident edited")
                page.get_by_role("button",name="Save record").click()
                expect(page.get_by_role("heading",name="Smoke incident edited",exact=False)).to_be_visible()
                page.get_by_label("Required rationale").fill("Smoke review")
                page.get_by_role("button",name="Apply transition").click()
                expect(page.get_by_text("review",exact=True)).to_be_visible()
                # Link/unlink and confirm graph.
                page.get_by_label("Target record").select_option(label="#1 Example payment simulator")
                page.get_by_label("Relationship (source → target)").select_option("affects")
                page.get_by_role("button",name="Add link").click()
                expect(page.get_by_role("button",name="Remove link")).to_be_visible()
                page.get_by_role("button",name="Trace impact").click()
                expect(page.get_by_text("Example payment simulator",exact=False).last).to_be_visible()
                page.once("dialog",lambda d:d.accept())
                page.get_by_role("button",name="Remove link").click()
                expect(page.get_by_role("button",name="Remove link")).to_have_count(0)
                # Listing, filtering and download.
                page.get_by_role("button",name="All records",exact=True).click()
                page.get_by_role("textbox",name="Search records").fill("Smoke incident edited")
                expect(page.locator("tbody tr")).to_have_count(1)
                with page.expect_download() as download:
                    page.get_by_role("button",name="Export filtered JSON").click()
                assert download.value.suggested_filename=="serviceops-records.json"
                page.get_by_role("button",name="Change calendar",exact=True).click()
                expect(page.get_by_text("Upgrade demo simulator",exact=True)).to_be_visible()
                page.get_by_role("button",name="Open",exact=True).first.click()
                page.get_by_role("button",name="Check readiness").click()
                expect(page.get_by_role("heading",name="Readiness blocked")).to_be_visible()
                page.get_by_role("button",name="Ask adviser").click()
                page.get_by_role("button",name="Run read-only adviser").click()
                expect(page.get_by_text("Advisory only.",exact=False)).to_be_visible()
                page.get_by_role("button",name="Audit history",exact=True).click()
                expect(page.get_by_text("Smoke review",exact=False)).to_be_visible()
                # Mobile viewport constraints.
                page.set_viewport_size({"width":390,"height":844})
                page.get_by_role("button",name="Overview",exact=True).click()
                expect(page.get_by_role("heading",name="Operations overview")).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),"Mobile page overflows"
                page.get_by_role("button",name="Review center",exact=True).click()
                page.get_by_role("button",name="Run review",exact=True).click()
                expect(page.locator(".review-card").first).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),"Mobile review overflows"
                assert not errors,errors
                assert not external,external
                browser.close()
            print("PASS: Real Chromium desktop/mobile workflow, specialist review scopes, evidence details, review export/filter, XSS text rendering, edit, transition, link/unlink, record filter/export, calendar, readiness, adviser and audit.")
        finally:
            server.terminate()
            try: server.wait(timeout=5)
            except subprocess.TimeoutExpired: server.kill();server.wait()
if __name__=="__main__": run()
