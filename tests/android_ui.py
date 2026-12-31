"""Browser checks against APK assets, local FastAPI and SQLite. No internet or model."""
import json
import os

import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect
from tests import mobile_runtime

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(os.environ.get("APK_ASSETS", ROOT / "android/assets"))
CAPTURES = os.environ.get("UI_CAPTURE")
HOST = "https://appassets.androidplatform.net"
SERVER = "https://preview.invalid"


class AndroidUI(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        driver = stack.enter_context(sync_playwright())
        browser = driver.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        stack.callback(browser.close)
        page = self.page = browser.new_page(viewport={"width": 390, "height": 844}, locale="zh-CN")
        page.set_default_timeout(4500)
        self.errors = []
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        def assets(route):
            name = route.request.url.split("/")[-1]
            if name and Path(name).name == name and (ASSETS / name).is_file():
                route.fulfill(path=ASSETS / name)
            else:
                route.abort()
        page.route("**/*", lambda r: r.abort())
        page.route(HOST + "/*", assets)
        page.goto(HOST + "/index.html")

    def shot(self, name):
        p = self.page
        # Waiting on Image.decode avoids string evaluation under the app's strict CSP.
        p.evaluate("() => Promise.all(Array.from(document.images, image => image.decode()))")
        self.assertTrue(p.evaluate("Array.from(document.images).every(i => i.naturalWidth > 0)"))
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        self.assertFalse(self.errors)
        if CAPTURES:
            p.evaluate("document.querySelector('aside').hidden = true")
            p.screenshot(path=Path(CAPTURES) / (name+".png"), animations="disabled", full_page=True)

    def exit_app(self):
        p = self.page
        p.click("[data-tab=profile]")
        p.click("#exit")
        if p.locator("#confirmExit").is_visible():
            p.click("#confirmExit")
        expect(p.locator("#username")).to_be_visible()

    def test_offline(self):
        p = self.page
        self.shot("小暖-登录")
        p.click("#switch")
        self.shot("小暖-注册")
        p.click("#switch")
        p.click("#tryout")
        self.shot("小暖-伙伴")
        for role in ["sweet", "mature", "spicy", "pure"]:
            p.click(f'[data-cid="{role}"]')
            expect(p.locator(".opener")).to_have_count(1)
            if role != "pure":
                p.click("#back")
        self.shot("小暖-对话开场")
        p.click("[data-demo='0']")
        p.click("[data-demo='1']")
        self.shot("小暖-体验对话")
        p.click("#saved")
        p.click("[data-fact='0']")
        p.click("[data-source='0']")
        expect(p.locator("blockquote")).to_contain_text("阿远")
        self.shot("小暖-记忆原话")
        p.click("[data-edit='0']")
        p.fill("#correction", "阿宁")
        p.get_by_text("保存纠正").click()
        expect(p.locator(".fact").first).to_have_text("阿宁")
        p.click("[data-fact='0']")
        expect(p.locator("[data-source='0']")).to_have_count(0)
        p.click("#dismiss")
        p.click("[data-fact='1']")
        p.click("[data-del='1']")
        p.get_by_text("确认忘记").click()
        expect(p.locator(".fact")).to_have_count(2)
        p.click("#toggle")
        expect(p.locator("#toggle")).to_have_attribute("aria-checked","false")
        p.click("#back")
        p.click("[data-demo='2']")
        p.click("#more")
        expect(p.locator(".fact")).to_have_count(2)
        p.click("#back")
        p.click("#back")
        p.click("[data-cid=sweet]")
        p.click("#more")
        expect(p.locator(".fact")).to_have_count(0)
        expect(p.locator("#toggle")).to_have_attribute("aria-checked","true")
        p.click("#back")
        p.click("#back")
        self.exit_app()
        p.click("#tryout")
        p.click("[data-cid=pure]")
        p.click("#more")
        expect(p.locator(".fact")).to_have_count(0)
        self.assertFalse(self.errors)

    def test_followups_find_and_new_conversation(self):
        p = self.page
        p.set_viewport_size({"width": 320, "height": 568})
        p.click("#tryout")
        p.click("[data-cid=pure]")
        expect(p.locator(".demos")).to_have_count(0)
        p.click("[data-demo='1']")
        expect(p.locator("[data-demo='1']")).to_have_count(0)
        p.click("[data-follow='1']")
        p.click("[data-demo='0']")
        p.click("#options")
        p.click("#findMessages")
        p.fill("#textQuery", "阿远")
        expect(p.locator(".search-bar small")).to_have_text("2/2")
        p.click("#earlier")
        expect(p.locator(".search-bar small")).to_have_text("1/2")
        p.fill("#textQuery", "不存在")
        expect(p.locator(".hit")).to_have_count(0)
        p.fill("#textQuery", "黑白")
        expect(p.locator(".hit")).to_contain_text("黑白")
        self.shot("小暖-查找消息")
        p.evaluate("window.backPage()")
        expect(p.locator(".demos")).to_be_visible()
        p.click("#options")
        p.click("#new")
        expect(p.locator(".opener")).to_be_visible()
        p.click("#back")
        expect(p.locator(".contacts > button")).to_have_count(1)
        expect(p.locator(".starters button")).to_have_count(3)
        p.click("[data-cid=pure]")
        expect(p.locator(".message")).to_have_count(6)
        p.click("#options")
        p.click("#new")
        p.click("[data-demo='2']")
        p.click("#options")
        p.click("#history")
        expect(p.locator(".record")).to_have_count(2)
        p.locator(".record").last.click()
        expect(p.locator(".message")).to_have_count(6)

    def test_reading_history_does_not_replace_recent_chat(self):
        p = self.page
        p.click("#tryout")
        p.click("[data-cid=pure]")
        p.click("[data-demo='0']")
        p.click("#options")
        p.click("#new")
        p.click("[data-demo='1']")
        p.click("#options")
        p.click("#history")
        p.locator(".record").last.click()
        expect(p.locator(".bubble").first).to_contain_text("花茶")
        p.click("#back")
        expect(p.locator("[data-cid=pure]")).to_contain_text("胶卷")
        p.click("[data-cid=pure]")
        expect(p.locator(".bubble").first).to_contain_text("胶片")
        p.click("#options")
        p.click("#history")
        p.locator(".record").last.click()
        p.click("[data-follow='0']")
        p.click("#back")
        expect(p.locator("[data-cid=pure]")).to_contain_text("茉莉")
        self.assertFalse(self.errors)

    def test_form_errors_and_touch(self):
        p = self.page
        p.set_viewport_size(dict(width=320, height=640))
        p.click("#switch")
        p.click(".primary")
        expect(p.locator("#username-error")).to_be_visible()
        p.fill("#username", "sample")
        expect(p.locator("#username-error")).to_have_count(0)
        p.fill("#pwd", "test-passphrase")
        p.fill("#confirm", "something-else")
        p.fill("#address", "http://preview.invalid")
        p.click(".primary")
        expect(p.locator("#confirm-error")).to_be_visible()
        p.fill("#confirm", "test-passphrase")
        p.click(".primary")
        expect(p.locator("#address-error")).to_be_visible()
        p.fill("#address", SERVER)
        p.click(".primary")
        expect(p.locator("#address-error")).to_contain_text("连接失败")
        p.click("#switch")
        p.click("#tryout")
        self.assertTrue(p.evaluate(
            """Array.from(document.querySelectorAll("input,button")).every(
            e => e.offsetWidth>=44 && e.offsetHeight>=44)"""
        ))
        p.click("[data-tab=home]")
        p.click("[data-save=rain]")
        p.click("#saves")
        expect(p.locator("aside")).to_be_hidden()

    def test_small_screen(self):
        p = self.page
        for width, height in [(320, 568), (360, 720), (430, 932)]:
            p.set_viewport_size(dict(width=width, height=height))
            p.click("#tryout")
            self.shot("小暖-伙伴-"+str(width))
            p.click("[data-cid=sweet]")
            p.click("[data-demo='0']")
            p.click("#more")
            p.click("[data-fact='0']")
            p.click("[data-source='0']")
            self.shot("小暖-记忆-"+str(width))
            p.click("#dismiss")
            p.click("#back")
            p.click("#back")
            self.exit_app()

    def test_discovery(self):
        p = self.page
        p.click("#tryout")
        p.click("[data-tab=home]")
        p.click("[data-tag=计划]")
        p.click("#filter")
        expect(p.locator(".post")).to_have_count(2)
        p.fill("input", "胶片")
        p.click("#clear")
        p.click("#filter")
        p.fill("input", "下雨")
        expect(p.locator(".post")).to_have_count(1)
        p.click("[data-save=rain]")
        p.click("#saves")
        self.shot("小暖-收藏")
        p.click("[data-open=rain]")
        p.click("[data-pick=pure]")
        self.shot("小暖-话题")
        p.click("#begin")
        expect(p.locator(".identity")).to_contain_text("清禾")
        expect(p.locator(".message")).to_have_count(2)
        p.evaluate("window.backPage()")
        expect(p.locator(".scene")).to_be_visible()
        expect(p.locator("[data-pick=pure]")).to_have_attribute("aria-pressed", "true")
        p.click("#back")
        p.click("#back")
        p.click("[data-tab=inbox]")
        self.shot("小暖-消息")
        p.click("[data-person=pure]")
        expect(p.locator(".bubble").first).to_contain_text("今天有点累")
        p.click('[data-demo="0"]')
        p.click("#back")
        p.click("[data-tab=profile]")
        self.shot("小暖-我的")
        p.click("[data-person=pure]")
        expect(p.locator(".fact")).to_have_count(2)
        p.fill("#findMemory", "花茶")
        expect(p.locator(".fact:visible")).to_have_count(1)
        p.fill("#findMemory", "不存在")
        expect(p.locator("#noFacts")).to_be_visible()
        p.fill("#findMemory", "阿远")
        expect(p.locator(".fact:visible")).to_have_text("阿远")
        p.click("#back")
        p.click("#myPins")
        p.click("[data-save=rain]")
        expect(p.locator(".post")).to_have_count(0)
        p.click("#clear")
        p.click("[data-save=sea]")
        self.exit_app()
        p.click("#tryout")
        p.click("[data-tab=home]")
        p.click("#saves")
        expect(p.locator(".post")).to_have_count(0)
        self.assertIsNone(p.evaluate("localStorage.key(0)"))
        self.assertFalse(self.errors)

    def test_retry_old_server_expiry_and_long_thread(self):
        p = self.page
        p.set_viewport_size({"width": 320, "height": 640})
        attempts = []
        mode = {"old": False, "expired": False}
        long_line = "慢门拍摄" * 160
        quote = "<b>样例文字</b>"
        turns = [{"role": "assistant" if i % 2 else "user", "content": long_line}
                 for i in range(20)] + [{"role": "assistant", "content": quote}]

        def handle(route):
            r = route.request
            headers = {"access-control-allow-origin": HOST,
                       "access-control-allow-headers": "Content-Type,Authorization"}
            if r.method == "OPTIONS":
                route.fulfill(status=204, headers=headers)
                return
            path = urlsplit(r.url).path
            status = 200
            if path.endswith("/login"):
                data = {"token": "sample"}
            elif path.endswith("/inbox"):
                attempts.append(1)
                status = 404 if mode["old"] else 503 if len(attempts) == 1 else 200
                data = [{"role": "pure", "cid": "recent", "preview": quote}]
            elif mode["expired"]:
                status, data = 401, {}
            elif path.endswith("/memory-status"):
                data = {"enabled": True, "automatic": []}
            elif path.endswith("/history"):
                data = [{"id": "recent", "title": quote, "message_count": len(turns),
                         "created_at": "2026-12-29 08:00:00"}]
            elif path.endswith("/history/recent"):
                data = turns
            elif path.endswith("/logout"):
                data = {"ok": True}
            else:
                status, data = 404, {}
            route.fulfill(status=status, headers=headers, json=data)

        def login():
            p.fill("#username", "sample")
            p.fill("#pwd", "test-passphrase")
            p.fill("#address", SERVER)
            p.click(".primary")

        p.route(SERVER + "/**", handle)
        login()
        p.click("#retryInbox")
        expect(p.locator(".contacts")).to_contain_text(quote)
        p.click("[data-cid=pure]")
        expect(p.locator(".bubble")).to_have_count(len(turns))
        expect(p.locator(".bubble").last).to_have_text(quote)
        expect(p.locator(".bubble b")).to_have_count(0)
        p.locator(".thread").evaluate("el=>el.scrollTop=0")
        p.click("#jump")
        expect(p.locator(".bubble").last).to_be_in_viewport()
        p.fill("#message", "还在输入")
        p.locator("#message").dispatch_event("keydown", {"key": "Enter", "isComposing": True})
        expect(p.locator("#message")).to_have_value("还在输入")
        p.set_viewport_size({"width": 320, "height": 338})
        expect(p.locator("#send")).to_be_in_viewport()
        p.click("#back")
        expect(p.locator(".draft")).to_contain_text("还在输入")
        self.exit_app()
        mode["old"] = True
        login()
        p.click("[data-cid=pure]")
        expect(p.locator(".opener")).to_be_visible()
        p.click("#options")
        p.click("#history")
        p.click(".record")
        expect(p.locator(".bubble").last).to_have_text(quote)
        mode["expired"] = True
        p.click("#more")
        expect(p.locator("#username")).to_be_visible()
        expect(p.locator("aside")).to_contain_text("登录已过期")
        self.assertNotIn(quote, p.inner_text("body"))
        self.assertFalse(self.errors)

    def test_connected(self):
        from backend.agents import orchestrator as graph, memory_agent
        p = self.page
        service = mobile_runtime.Mobile()
        self.addCleanup(service.doCleanups)
        service.setUp()
        stack = self.enterContext(ExitStack())
        async def empty(state):
            return {}
        async def reply(state):
            yield dict(type="token", content="你好，阿远。")
            yield dict(type="token", content="最近做了什么陶艺作品？")
            yield dict(type="done")
        msg = "以后叫我阿远吧，我的兴趣爱好是陶艺。"
        data = {"items":[dict(key="称呼", quote="以后叫我阿远", value="阿远", confidence=.98),
                         dict(key="兴趣爱好", quote="我的兴趣爱好是陶艺", value="陶艺", confidence=.97)]}
        llm = AsyncMock()
        llm.ainvoke.return_value = SimpleNamespace(content=json.dumps(data,ensure_ascii=False))
        for name in ("perception_node", "persona_node", "knowledge_retrieval_node"):
            stack.enter_context(patch.object(graph, name, empty))
        stack.enter_context(patch.object(graph, "response_stream", reply))
        stack.enter_context(patch.object(memory_agent, "get_llm", return_value=llm))
        stack.enter_context(patch.object(graph, "preparation", graph.build_graph(stream=True)))
        stack.enter_context(patch("backend.services.chat_persistence.get_character_async",
                                  return_value={"name":"清禾","avatar":"qingchun.png"}))
        def handle(route):
            r = route.request
            headers = {"access-control-allow-origin":HOST, "access-control-allow-headers":"Content-Type,Authorization"}
            if r.method == "OPTIONS":
                route.fulfill(status=204,headers=headers)
                return
            res = service.client.request(r.method,r.url[len(SERVER):],content=r.post_data,
                headers={"authorization": r.headers.get("authorization",""), "content-type":"application/json"})
            route.fulfill(status=res.status_code,headers=headers,json=res.json())
        p.route(SERVER+"/**", handle)
        def socket(ws):
            def receive(payload):
                if json.loads(payload)["message"] == "断线测试":
                    ws.close()
                    return
                with service.client.websocket_connect("/ws/v1/gf/chat") as client:
                    client.send_text(payload)
                    while True:
                        event=client.receive_json()
                        ws.send(json.dumps(event,ensure_ascii=False))
                        if event["type"] in ("done","error"):
                            break
            ws.on_message(receive)
        p.route_web_socket("wss://preview.invalid/**",socket)
        p.reload()
        p.click("#switch")
        p.fill("#username", "sample")
        p.fill("#pwd", "test-passphrase")
        p.fill("#confirm", "test-passphrase")
        p.fill("#address", SERVER)
        p.click(".primary")
        p.click("[data-cid=pure]")
        p.fill("textarea", msg)
        p.click("footer button")
        expect(p.locator("#saved")).to_be_visible()
        self.shot("小暖-聊天")
        sent_at = p.inner_text(".thread time")
        p.fill("textarea", "还没发出的想法")
        p.click("#saved")
        p.locator("[data-fact]").first.click()
        p.locator("[data-source]").first.click()
        expect(p.locator("blockquote")).to_contain_text(msg)
        self.shot("小暖-记忆")
        p.click("#dismiss")
        p.click("#back")
        expect(p.locator("textarea")).to_have_value("还没发出的想法")
        p.click("#options")
        p.click("#history")
        expect(p.locator(".record")).to_have_count(1)
        p.fill("input", "阿远")
        p.click(".record")
        expect(p.locator(".message")).to_have_count(2)
        p.click("#back")
        p.click("[data-cid=sweet]")
        expect(p.locator("textarea")).to_have_value("")
        p.click("#back")
        p.click("[data-cid=pure]")
        expect(p.locator("textarea")).to_have_value("还没发出的想法")
        p.click("#back")
        p.click("[data-tab=home]")
        p.click("[data-open=hike]")
        p.click("[data-save=hike]")
        p.click("[data-pick=pure]")
        p.click("#begin")
        self.assertTrue(p.input_value("textarea").startswith("还没发出的想法\n"))
        self.assertIn("第一步", p.input_value("textarea"))
        expect(p.locator(".message")).to_have_count(2)
        p.fill("textarea", "断线测试")
        p.click("footer button")
        expect(p.locator(".failure")).to_be_visible()
        expect(p.locator("textarea")).to_have_value("断线测试")
        p.click("#back")
        p.click("#back")
        self.exit_app()
        expect(p.locator("#username")).to_be_visible()
        p.fill("#username", "sample")
        p.fill("#pwd", "test-passphrase")
        p.click(".primary")
        expect(p.locator("[data-cid=pure]")).to_contain_text("陶艺")
        p.click("#lookup")
        p.fill("#inboxQuery", "陶艺")
        expect(p.locator("[data-person]")).to_have_count(1)
        p.click("#lookup")
        p.click("[data-cid=pure]")
        expect(p.locator(".message")).to_have_count(2)
        expect(p.locator("#message")).to_have_value("")
        self.shot("小暖-恢复对话")
        restored = p.inner_text(".thread time")
        self.assertRegex(restored, r"^[0-9]{2}:[0-9]{2}$")
        minutes = lambda t: int(t[:2]) * 60 + int(t[3:])
        self.assertLessEqual(abs(minutes(restored) - minutes(sent_at)), 1)
        # A new thread's unsent text must not land in the preceding conversation.
        p.click("#options")
        p.click("#new")
        p.fill("textarea", "留在新对话")
        p.click("#back")
        expect(p.locator("[data-cid=pure]")).to_contain_text("留在新对话")
        p.click("[data-cid=pure]")
        expect(p.locator("#message")).to_have_value("留在新对话")
        expect(p.locator(".message")).to_have_count(0)
        p.fill("textarea", "")
        p.click("#back")
        p.click("[data-cid=pure]")
        expect(p.locator(".message")).to_have_count(2)
        p.click("#back")
        p.click("[data-tab=home]")
        p.click("#saves")
        expect(p.locator("[data-open=hike]")).to_have_count(1)
        self.assertFalse(p.evaluate("JSON.stringify(localStorage).includes('还没发出')"))
        self.assertFalse(self.errors)
