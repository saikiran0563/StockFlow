"""Browser smoke test against a fresh disposable StockFlow demo stack."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE = os.getenv("STOCKFLOW_SMOKE_URL", "http://127.0.0.1:8080")
PASSWORD = "StockFlowDemo123!"
OUT = Path("artifacts")
OUT.mkdir(exist_ok=True)

def login(page, username):
    page.get_by_label("Username", exact=True).fill(username)
    page.get_by_label("Password", exact=True).fill(PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="Order pipeline")).to_be_visible()

def nav(page, name):
    page.get_by_role("navigation").get_by_role("button", name=name).click()
    expect(page.get_by_role("heading", name=name, exact=True).first).to_be_visible()

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    page.goto(BASE)
    login(page, "admin")
    page.screenshot(path=str(OUT / "dashboard.png"), full_page=True)
    nav(page, "Orders")
    page.locator('select[name="customer"]').select_option(label="Apex Retail")
    page.locator('select[name="warehouse"]').select_option(label="Hyderabad Central")
    page.locator('select[name="product0"]').select_option(label="USB-C Dock")
    page.get_by_label("Quantity", exact=True).fill("2")
    page.get_by_role("button", name="Create draft").click()
    expect(page.get_by_text("Draft order created.", exact=True)).to_be_visible()
    row = page.get_by_role("row").filter(has_text="Apex Retail").filter(has_text="DRAFT").first
    expect(row).to_be_visible()
    order_id = row.locator("td").first.inner_text()
    row = page.get_by_role("row").filter(has=page.get_by_role("cell", name=order_id, exact=True))
    row.get_by_role("button", name="Confirm", exact=True).click()
    expect(row.get_by_text("CONFIRMED", exact=True)).to_be_visible()
    row.get_by_role("button", name="Ship", exact=True).click()
    expect(row.get_by_text("SHIPPED", exact=True)).to_be_visible()
    page.screenshot(path=str(OUT / "orders.png"), full_page=True)
    nav(page, "Inventory")
    expect(page.get_by_role("heading", name="Stock balances")).to_be_visible()
    expect(page.get_by_role("cell").filter(has_text="USB-C Dock").first).to_be_visible()
    with page.expect_download() as download:
        page.get_by_role("button", name="Export CSV").click()
    assert download.value.suggested_filename.endswith(".csv")
    page.get_by_role("button", name="Sign out").click()
    login(page, "viewer")
    expect(page.get_by_role("navigation").get_by_role("button", name="Users")).to_have_count(0)
    expect(page.get_by_role("navigation").get_by_role("button", name="Audit trail")).to_have_count(0)
    nav(page, "Orders")
    expect(page.get_by_role("heading", name="Create sales order")).to_have_count(0)
    expect(page.get_by_role("button", name="Confirm", exact=True)).to_have_count(0)
    page.get_by_role("button", name="Sign out").click()
    for role in ("manager", "sales", "warehouse"):
        login(page, role)
        expect(page.get_by_role("navigation").get_by_role("button", name="Users")).to_have_count(0)
        expect(page.get_by_role("navigation").get_by_role("button", name="Audit trail")).to_have_count(1 if role == "manager" else 0)
        nav(page, "Products")
        expect(page.get_by_role("heading", name="Add product")).to_have_count(1 if role == "manager" else 0)
        nav(page, "Orders")
        expect(page.get_by_role("heading", name="Create sales order")).to_have_count(0 if role == "warehouse" else 1)
        nav(page, "Inventory")
        expect(page.get_by_role("heading", name="Record stock movement")).to_have_count(0 if role == "sales" else 1)
        page.get_by_role("button", name="Sign out").click()
    browser.close()
    print("Browser smoke passed: login, orders, shipment, inventory export, viewer permissions")
