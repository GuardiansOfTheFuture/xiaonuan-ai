"""Playwright -> local admin FastAPI -> temporary SQLite. Never contacts a model."""
import os
import secrets
import unittest
from contextlib import ExitStack
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect

from backend.api.routes import admin
from backend.models import UserModel, ConversationModel, MessageModel
from tests import mobile_runtime

HOST = "https://management.invalid"
ASSETS = Path(__file__).resolve().parents[1] / "admin"


class AdminUI(unittest.TestCase):
    def setUp(self):
        test = mobile_runtime.Mobile()
        self.addCleanup(test.doCleanups)
        test.setUp()
        stack = self.enterContext(ExitStack())
        self.password = secrets.token_hex(16)
        stack.enter_context(patch.object(admin.settings, "admin_username", "sample"))
        stack.enter_context(patch.object(admin.settings, "admin_password", self.password))
        stack.enter_context(patch.object(admin, "async_session", test.factory))
        docs = {}

        def process(path, name):
            self.assertEqual(Path(path).read_text(), "example")
            docs["local"] = dict(document_id="local", file_name=name, file_type="md",
                                 chunk_count=2, status="ready")
            return docs["local"]

        for name, func in {
            "get_document_summary": lambda: (list(docs.values()), 2 * len(docs)),
            "get_document_list": lambda: list(docs.values()),
            "process_document": process,
            "get_document_chunks": lambda _: [dict(content=txt, meta=dict(chunk_index=i))
                                                for i, txt in enumerate(["海岸", "湖边"])],
            "delete_by_doc_id": docs.pop,
        }.items():
            stack.enter_context(patch.object(admin, name, func))

        async def seed():
            async with test.factory() as db:
                db.add(UserModel(id="sample", nickname="夜航"))
                for i in range(11):
                    when = datetime(2026, 1, 15, 12) - timedelta(days=i)
                    conv = ConversationModel(
                        id=str(i), user_id="sample", character_id="pure", message_count=2,
                        title="海岸" + str(i), created_at=when, updated_at=when,
                    )
                    db.add(conv)
                    for role, msg in [("user", "什么时候出海？"), ("assistant", "等天亮。")]:
                        db.add(MessageModel(conversation=conv, role=role, content=msg))
                await db.commit()

        test.client.portal.call(seed)
        app = FastAPI()
        app.include_router(admin.router)
        client = stack.enter_context(TestClient(app))
        driver = stack.enter_context(sync_playwright())
        browser = driver.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        stack.callback(browser.close)
        p = self.page = browser.new_page(viewport={"width": 1440, "height": 960}, locale="zh-CN")
        p.set_default_timeout(5000)
        self.errors = []
        self.fail = None

        def route(r):
            req = r.request
            url = urlsplit(req.url)
            if url.netloc != "management.invalid":
                return r.abort()
            if url.path.startswith("/admin/"):
                path = ASSETS / (url.path.split("/")[-1] or "index.html")
                return r.fulfill(path=path) if path.is_file() else r.abort()
            if not url.path.startswith("/api/v1/admin/"):
                return r.abort()
            if self.fail and url.path.endswith(self.fail):
                return r.fulfill(status=503, json={"detail": "读取失败"})
            res = client.request(req.method, url.path + "?" + url.query,
                                 headers={k: v for k, v in req.headers.items()
                                          if k in ("authorization", "content-type")},
                                 content=req.post_data_buffer)
            r.fulfill(status=res.status_code, json=res.json())

        p.on("pageerror", lambda e: self.errors.append(str(e)))
        p.on("dialog", lambda d: d.accept())
        p.route("**/*", route)
        p.goto(HOST + "/admin/")

    def login(self):
        p = self.page
        p.fill("#account", "sample")
        p.fill("#password", self.password)
        p.click(".primary")
        expect(p.locator(".thread")).to_have_count(5)
        expect(p.locator("[data-metric=conversations] b")).to_have_text("11")

    def tearDown(self):
        self.assertFalse(self.errors)

    def test_dashboard_details_search_retry_and_logout(self):
        p = self.page
        p.fill("#account", "sample")
        p.fill("#password", "wrong")
        p.click("#reveal")
        expect(p.locator("#password")).to_have_attribute("type", "text")
        p.click(".primary")
        expect(p.locator("#login-message")).not_to_be_empty()
        self.login()
        p.click("#collapse")
        expect(p.locator("#menu")).to_be_focused()
        p.keyboard.press("Enter")
        p.locator(".thread").first.click()
        expect(p.locator("#detail article")).to_have_count(2)
        expect(p.locator(".matches")).to_be_empty()
        p.fill("dialog input", "天亮")
        expect(p.locator(".matches")).to_have_text("1 / 2")
        p.keyboard.press("Escape")
        p.click(".link")
        expect(p.locator("button.columns")).to_have_count(10)
        self.assertLessEqual(p.locator(".pager").bounding_box()["y"] + 44, 960)
        p.get_by_text("下一页").click()
        expect(p.locator("button.columns")).to_have_count(1)
        before = p.locator("div.columns span").evaluate_all("rows=>rows.map(e=>e.getBoundingClientRect().x)")
        p.fill(".search input", "不存在")
        p.keyboard.press("Enter")
        expect(p.locator(".empty")).to_be_visible()
        self.assertEqual(before, p.locator("div.columns span").evaluate_all(
            "rows=>rows.map(e=>e.getBoundingClientRect().x)"))
        p.click(".clear")
        expect(p.locator("button.columns")).to_have_count(10)
        self.fail = "dashboard"
        p.click("[data-page=dashboard]")
        expect(p.locator(".retry")).to_be_visible()
        self.fail = None
        p.click(".retry button")
        expect(p.locator(".stats")).to_be_visible()
        p.click("#logout")
        expect(p.locator("#entry")).to_be_visible()
        self.assertIsNone(p.evaluate("sessionStorage.getItem('xn_admin')"))

    def test_mobile_documents_user_and_expiry(self):
        p = self.page
        p.set_viewport_size({"width": 320, "height": 640})
        self.login()
        p.click("#menu")
        expect(p.locator("#collapse")).to_be_focused()
        p.keyboard.press("Shift+Tab")
        expect(p.locator("#logout")).to_be_focused()
        p.keyboard.press("Escape")
        expect(p.locator("#menu")).to_be_focused()
        p.click("[data-metric=knowledge]")
        expect(p.locator(".empty")).to_be_visible()
        p.set_input_files("input[type=file]", {"name": "sample.md", "mimeType": "text/markdown",
                                                "buffer": b"example"})
        expect(p.locator("tbody")).to_contain_text("sample.md")
        p.get_by_text("查看分块").click()
        p.fill("dialog input", "湖")
        expect(p.locator(".matches")).to_have_text("1 / 2")
        p.click("#close")
        p.click(".danger")
        expect(p.locator(".empty")).to_be_visible()
        p.click("#menu")
        p.click("summary")
        p.click("[data-page=users]")
        p.fill(".search input", "夜航")
        p.keyboard.press("Enter")
        expect(p.locator("tbody tr")).to_have_count(1)
        p.get_by_text("停用", exact=True).click()
        expect(p.locator("tbody")).to_contain_text("已停用")
        p.get_by_text("启用", exact=True).click()
        expect(p.locator("tbody")).to_contain_text("正常")
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        p.evaluate("sessionStorage.setItem('xn_admin','expired')")
        p.reload()
        expect(p.locator("#login-message")).to_contain_text("已过期")
        expect(p.locator("#content")).to_be_empty()
