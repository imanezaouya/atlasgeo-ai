"""Capture actual application views. Install playwright and its Chromium before use."""
from pathlib import Path
from playwright.sync_api import sync_playwright
p=Path(__file__).resolve().parents[1]/"screenshots"
p.mkdir(exist_ok=True)
with sync_playwright() as pw:
    b=pw.chromium.launch()
    page=b.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
    page.goto("http://127.0.0.1:8765/",wait_until="networkidle")
    page.wait_for_selector("#kpis .kpi")
    page.screenshot(path=str(p/"dashboard.png"),full_page=True)
    page.locator('button[data-view="map"]').click()
    page.wait_for_function("document.getElementById('lab-count').textContent.includes('DBSCAN')")
    page.screenshot(path=str(p/"geoai-lab.png"),full_page=True)
    b.close()
