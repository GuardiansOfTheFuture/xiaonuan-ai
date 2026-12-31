"""Run with the application dependencies and aiosqlite, without a live model."""
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from backend.api.routes import mobile, gf_ws, auth
from backend.models import UserModel, ConversationModel, MessageModel
from backend.services.access import AccessStore


class Mobile(unittest.TestCase):
    def setUp(self):
        engine = create_async_engine("sqlite+aiosqlite://")
        @event.listens_for(engine.sync_engine, "connect")
        def prepare(db, _):
            from sqlalchemy.util.concurrency import await_only
            await_only(db.driver_connection._execute(db.driver_connection._conn.create_collation,
                      "utf8mb4_bin", lambda x, y: (x > y) - (x < y)))
        factory = async_sessionmaker(engine, expire_on_commit=False)
        self.factory = factory
        store = AccessStore()
        for mod, key, obj in [(mobile, "async_session", factory), (gf_ws, "async_session", factory),
                              (mobile, "access", store), (auth, "access", store)]:
            mock = patch.object(mod, key, obj)
            mock.start()
            self.addCleanup(mock.stop)
        app = FastAPI()
        app.include_router(mobile.router)
        app.include_router(gf_ws.router)
        self.client = self.enterContext(TestClient(app))
        async def start():
            async with engine.begin() as c:
                for model in [UserModel, ConversationModel, MessageModel]:
                    await c.run_sync(model.__table__.create)
                await c.execute(text("CREATE TABLE role_memory_state(user_id TEXT, character_id TEXT, enabled INTEGER, revision INTEGER, sources TEXT, PRIMARY KEY(user_id,character_id))"))
                await c.execute(text("CREATE TABLE mobile_accounts(username TEXT PRIMARY KEY,user_id TEXT UNIQUE,password_hash TEXT)"))
                await c.execute(text("""CREATE TABLE chat_preference(id INTEGER PRIMARY KEY, user_id TEXT,
                    character_id TEXT, pref_key TEXT, pref_value TEXT, updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id,character_id,pref_key))"""))
        self.client.portal.call(start)
        self.addCleanup(self.client.portal.call, engine.dispose)
        self.url = '/api/v1/mobile/'
        self.creds = {'username': 'trial', 'password': 'local-test-random'}
        self.token = self.client.post(self.url+'register', json=self.creds).json()['token']
        self.headers = {'Authorization': 'Bearer '+self.token}

    def test_inbox_latest_per_owner_and_role(self):
        url = self.url + "inbox"
        self.assertEqual(self.client.get(url, headers=self.headers).json(), [])
        self.assertIn(self.client.get(url).status_code, (401, 403))
        other = self.client.post(self.url+"register", json=dict(self.creds, username="separate")).json()
        async def seed():
            async with self.factory() as db:
                owner_ids = dict((await db.execute(text("SELECT username,user_id FROM mobile_accounts"))).all())
                for i, (name, role) in enumerate([
                    ("trial","pure"), ("trial","pure"), ("trial","mature"),
                    ("separate","pure"), ("trial","unknown"), ("trial","pure")
                ]):
                    db.add(ConversationModel(id=str(i), user_id=owner_ids[name], character_id=role))
                    if i != 5:
                        db.add(MessageModel(conversation_id=str(i), role="user", content=str(i)*120))
                await db.commit()
        self.client.portal.call(seed)
        res = self.client.get(url, headers=self.headers)
        self.assertEqual(res.headers["cache-control"], "private, no-store")
        self.assertTrue(all(r["time"].endswith("+00:00") for r in res.json()))
        self.assertEqual([(r["role"], r["cid"], r["preview"]) for r in res.json()],
                         [("mature","2","2"*96), ("pure","1","1"*96)])
        self.assertEqual([r["cid"] for r in self.client.get(url, headers={
            "Authorization": "Bearer " + other["token"]}).json()], ["3"])

    def test_account_lifecycle(self):
        post = self.client.post
        self.assertEqual(post(self.url+'register', json=self.creds).status_code, 409)
        self.assertEqual(post(self.url+'login', json=dict(self.creds, password='wrong-password')).status_code, 401)
        self.assertEqual(post(self.url+'login', json=self.creds).status_code, 200)
        self.assertEqual(post(self.url+'logout', headers=self.headers).status_code, 200)
        self.assertEqual(self.client.get(self.url+'pure/memory', headers=self.headers).status_code, 401)

    def test_roles_and_users(self):
        key = '称呼'
        for role in mobile.ACTIVE:
            r = self.client.post(self.url+role+'/memory',headers=self.headers,json=dict(action='set',key=key,value=role))
            self.assertEqual(r.status_code, 200, r.text)
        other = self.client.post(self.url+'register', json=dict(self.creds, username='other')).json()['token']
        for role in mobile.ACTIVE:
            url = self.url+role+'/memory'
            self.assertEqual(self.client.get(url, headers=self.headers).json(),[dict(key=key,value=role)])
            self.assertEqual(self.client.get(url, headers={'Authorization':'Bearer '+other}).json(),[])
        self.assertEqual(self.client.get(self.url+'unknown/memory',headers=self.headers).status_code,404)
        self.client.post(self.url+'pure/memory',headers=self.headers,json=dict(action='delete',key=key))
        self.assertEqual(self.client.get(self.url+'pure/memory',headers=self.headers).json(),[])

    def test_chat_recall_and_pause(self):
        calls = []
        async def stub(msg, history, cid, *, saved_preferences, learn=False):
            calls.append(saved_preferences)
            from types import SimpleNamespace
            yield SimpleNamespace(type='token',content='ok',model_dump_json=lambda:'{"type":"token","content":"ok"}')
            yield SimpleNamespace(type='done')
        self.client.post(self.url+'pure/memory',headers=self.headers,json=dict(action='set',key='方向',value='陶艺'))
        with patch.object(gf_ws,'chat_stream',stub), self.client.websocket_connect('/ws/v1/gf/chat') as ws:
            for role,use in [('pure', True), ('pure',False), ('sweet',True)]:
                ws.send_json(dict(token=self.token,character_id=role,message='方向',use_memory=use))
                first = ws.receive_json()
                self.assertEqual(first['type'],'conv',first)
                cid=first['content']
                self.assertEqual(ws.receive_json()['content'],'ok')
                self.assertEqual(ws.receive_json()['type'],'done')
        self.assertIn('陶艺',calls[0])
        self.assertEqual(calls[1:],['',''])
        self.assertEqual(self.client.get(self.url+'pure/history/'+cid,headers=self.headers).status_code,404)
        self.assertEqual(len(self.client.get(self.url+'sweet/history/'+cid,headers=self.headers).json()),2)

    def turn(self, msg, candidate, role="pure", use=True, conversation=""):
        """Real WebSocket, graph, parsing and storage. Replace only outside calls."""
        import json
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from backend.agents import orchestrator as graph
        from backend.agents import memory_agent
        seen = []
        async def empty(state):
            return {}
        async def reply(state):
            seen.append(state.get("saved_preferences"))
            yield dict(type="token",content="知道了")
            yield dict(type="done")
        llm=AsyncMock()
        llm.ainvoke.return_value=SimpleNamespace(content=json.dumps(dict(items=candidate),ensure_ascii=False))
        with patch.object(graph,'perception_node',empty),patch.object(graph,'persona_node',empty), \
                patch.object(graph,'knowledge_retrieval_node',empty),patch.object(graph,'response_stream',reply), \
                patch.object(memory_agent,'get_llm',return_value=llm), \
                patch.object(graph,'preparation',graph.build_graph(stream=True)), \
                self.client.websocket_connect('/ws/v1/gf/chat') as ws:
            ws.send_json(dict(token=self.token,character_id=role,message=msg,use_memory=use,
                              conversation_id=conversation,chat_history=[{"role":"user","content":"我叫伪造历史"}]))
            events=[]
            for _ in range(12):
                event=ws.receive_json()
                self.assertNotIn(event["type"],("error","memory_proposal"),event)
                events.append(event)
                if event["type"]=="done":
                    break
            self.assertEqual(events[-1]["type"],"done")
            return events,seen

    def notes(self, role="pure"):
        rows=self.client.get(self.url+role+'/memory',headers=self.headers).json()
        return {r['key']:r['value'] for r in rows}

    def test_automatic_save_recall_correction_and_forget(self):
        first='以后叫我阿远，我的兴趣爱好是陶艺。'
        events,_=self.turn(first,[
            dict(key='称呼',quote='以后叫我阿远',value='阿远',confidence=.97),
            dict(key='兴趣爱好',quote='我的兴趣爱好是陶艺',value='陶艺',confidence=.95)])
        self.assertEqual(events[-2],dict(type='memory_saved',keys=['称呼','兴趣爱好']))
        cid=events[0]['content']
        self.assertEqual(self.notes(),{"称呼":"阿远","兴趣爱好":"陶艺"})
        for role in ('sweet','mature','spicy'):
            self.assertEqual(self.notes(role),{})
        _,seen=self.turn("我的兴趣爱好是什么？",[])
        self.assertIn("陶艺",seen[0])
        update='以后叫我小远'
        self.turn(update,[dict(key='称呼',quote=update,value='小远',confidence=.97)])
        self.assertEqual(self.notes()['称呼'],'小远')
        self.turn('请忘记我的称呼',[])
        self.turn('我最近学得不错',[dict(key='称呼',quote='以后叫我阿远',value='阿远',confidence=1.)],conversation=cid)
        self.assertEqual(self.notes(),{"兴趣爱好":"陶艺"})

    def test_persistent_pause_and_stale_delete(self):
        msg='我叫小山'
        proposals=[dict(key='称呼',quote=msg,value='小山',confidence=.99)]
        url=self.url+'pure/memory-status'
        self.turn(msg,proposals)
        self.assertEqual(self.client.get(url,headers=self.headers).json()['automatic'],['称呼'])
        self.client.post(url,headers=self.headers,json={'enabled':False}).raise_for_status()
        events,seen=self.turn('以后叫我大山',[dict(key='称呼',quote='以后叫我大山',value='大山',confidence=1.)])
        self.assertEqual(seen,[''])
        self.assertEqual(self.notes(),{'称呼':'小山'})
        self.assertFalse(self.client.get(url,headers=self.headers).json()['enabled'])
        self.assertTrue(self.client.get(self.url+'sweet/memory-status',headers=self.headers).json()['enabled'])
        self.client.post(url,headers=self.headers,json={'enabled':True}).raise_for_status()
        self.client.post(self.url+'pure/memory',headers=self.headers,json=dict(action='delete',key='称呼'))
        from backend.services.auto_memory import apply_turn
        async def late():
            async with self.factory() as db:
                uid=await db.scalar(text("SELECT user_id FROM mobile_accounts WHERE username='trial'"))
                self.assertEqual(await apply_turn(db,uid,'pure',1,2,proposals),[])
        self.client.portal.call(late)
        self.assertEqual(self.notes(),{})

    def test_memory_source_belongs_to_current_user_role_and_slot(self):
        msg = "以后叫我小满"
        self.turn(msg, [dict(key="称呼", value="小满", quote=msg, confidence=.99)])
        path = self.url+"pure/memory-source/称呼"
        get = self.client.get
        result = get(path, headers=self.headers)
        self.assertEqual(result.json()["content"], msg)
        self.assertIn("no-store", result.headers["cache-control"])
        self.assertEqual(get(path.replace("pure", "sweet"), headers=self.headers).status_code, 404)
        other = self.client.post(self.url+"register", json=dict(self.creds, username="other")).json()["token"]
        self.assertEqual(get(path, headers={"Authorization": "Bearer "+other}).status_code, 404)
        self.assertEqual(get(path).status_code, 401)
        self.client.post(self.url+"pure/memory", headers=self.headers,
                         json=dict(action="set", key="称呼", value="小羽")).raise_for_status()
        self.assertEqual(get(path, headers=self.headers).status_code, 404)
        self.turn(msg, [dict(key="称呼", value="小满", quote=msg, confidence=.99)])
        self.assertEqual(get(path, headers=self.headers).status_code, 200)
        self.client.post(self.url+"pure/memory", headers=self.headers,
                         json=dict(action="delete", key="称呼")).raise_for_status()
        self.assertEqual(get(path, headers=self.headers).status_code, 404)

    def test_history_preview_is_short_and_role_local(self):
        text = "怎么整理上周的读书笔记？" * 8
        self.turn(text, [])
        self.turn("这条只属于小糖", [], role="sweet")
        with patch("backend.services.chat_persistence.get_character_async", return_value={"name":"清禾", "avatar":"a"}):
            items = self.client.get(self.url+"pure/history", headers=self.headers).json()
        self.assertEqual([r["title"] for r in items], [text[:48]])
        self.assertEqual(items[0]["message_count"], 2)

    def test_invalid_sensitive_negation_inference_and_opt_out(self):
        examples=[
            ('假设我叫阿远','称呼','阿远',.97),
            ('我今天想喝茶','饮品偏好','茶',.98),
            ('我的朋友喜欢跑步','运动偏好','跑步',.99),
            ('我不喜欢奶茶','饮品偏好','奶茶',.99),
            ('我的密码是123456','称呼','123456',1.),
            ('我叫小山，不要记住','称呼','小山',.95),
            ('我叫小山','称呼','小山',.3),
            ('我叫小山','称呼','不存在',1.),
            ('我叫小山','未允许的属性','小山',1.)]
        for msg,key,value,confidence in examples:
            self.turn(msg,[dict(key=key,value=value,quote=msg,confidence=confidence)])
        self.turn('我叫小山',[dict(key='称呼',value='小山',quote='我叫小山',confidence=1.)],use=False)
        self.assertEqual(self.notes(),{})

    def test_out_of_order_and_role_boundary(self):
        from backend.services.auto_memory import apply_turn
        async def race():
            async with self.factory() as db:
                uid=await db.scalar(text("SELECT user_id FROM mobile_accounts WHERE username='trial'"))
                db.add(ConversationModel(id='test',character_id='pure',user_id=uid))
                for n in (1,2):
                    db.add(MessageModel(id=n,conversation_id='test',role='user',content='以后叫我小'+str(n)))
                await db.commit()
            async def save(n,role):
                value='小'+str(n)
                async with self.factory() as db:
                    return await apply_turn(db,uid,role,n,0,[dict(key='称呼',quote='以后叫我'+value,
                                                                    value=value,confidence=.99)])
            self.assertEqual(await save(2,'sweet'),[])
            self.assertEqual(await save(2,'pure'),['称呼'])
            self.assertEqual(await save(1,'pure'),[])
        self.client.portal.call(race)
        self.assertEqual(self.notes(),{'称呼':'小2'})
        self.assertEqual(self.notes('sweet'),{})

    def test_negated_change_and_truncated_context(self):
        def propose(msg, quote, value):
            self.turn(msg, [dict(key="饮品偏好", quote=quote, value=value, confidence=.98)])
        propose("我喜欢咖啡", "我喜欢咖啡", "咖啡")
        propose("我不喝咖啡了", "我不喝咖啡了", "不喝咖啡")
        self.assertEqual(self.notes(), {"饮品偏好": "不喝咖啡"})
        propose("今天我改成喝奶茶", "我改成喝奶茶", "奶茶")
        propose("他叫我改成喝可乐", "我改成喝可乐", "可乐")
        self.assertEqual(self.notes(), {"饮品偏好": "不喝咖啡"})
