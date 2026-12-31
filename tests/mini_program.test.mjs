import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { chatStream } from '../mini-program/utils/ws.js';

function launch(wx) {
  let app;
  const code = readFileSync(new URL('../mini-program/app.js', import.meta.url), 'utf8');
  runInNewContext(code, { wx, App: config => { app = config; } });
  app.onLaunch();
  return app;
}

test('launch and a simultaneous request share one WeChat login, with no random device ID', async () => {
  const requests = [];
  const wx = {
    login: ({success}) => success({code: 'one-time-code'}),
    request: options => requests.push(options),
  };
  const app = launch(wx);
  const existing = app.doLogin();
  assert.equal(requests.length, 1);
  assert.match(requests[0].url, /\/auth\/login$/);
  assert.equal(JSON.stringify(requests[0].data), '{"code":"one-time-code"}');
  requests[0].success({statusCode: 200, data: {token: 'session'}});
  assert.equal(await existing, true);
  assert.equal(await app.doLogin(), true);
  assert.equal(requests.length, 1);
  assert.equal(app.globalData.token, 'session');
});

test('failed login ends cleanly, and the next attempt can fetch a fresh code', async () => {
  let attempts = 0;
  const wx = {
    login: ({success, fail}) => ++attempts === 1 ? fail() : success({code: 'fresh'}),
    request: ({success}) => success({statusCode: 200, data: {token: 'new'}}),
  };
  const app = launch(wx);
  assert.equal(await app.globalData.loginPromise, false);
  assert.equal(app.globalData.token, '');
  assert.equal(await app.doLogin(), true);
  assert.equal(attempts, 2);
});

test('a cancelled turn never reaches a new role and an expired session is not replayed', () => {
  const sockets = [], sent = [], events = [];
  const app = {globalData: {token: 'a', wsBase: 'wss://example.invalid'}};
  let role = 'pure';
  globalThis.getApp = () => app;
  globalThis.wx = {
    getStorageSync: () => role,
    connectSocket() {
      const s = {
        readyState: 1, onOpen(cb) { this.open = cb; }, onMessage(cb) { this.receive = cb; },
        onClose(cb) { this.closed = cb; }, onError(cb) { this.error = cb; },
        send({data}) { sent.push(JSON.parse(data)); }, close() { this.closed(); },
      };
      sockets.push(s);
      return s;
    },
  };
  try {
    const cancel = chatStream('/记忆', e => events.push(e), 'old');
    sockets[0].open();
    cancel();
    role = 'sweet';
    chatStream('你好', e => events.push(e), '');
    sockets[1].open();
    sockets[0].receive({data: '{"type":"token","content":"old"}'});
    assert.deepEqual(events, []);
    assert.deepEqual(sent[1], {token: 'a', message: '你好', character_id: 'sweet', conversation_id: ''});
    sockets[1].receive({data: '{"type":"done"}'});
    chatStream('再见', e => events.push(e), 'new');
    sockets[1].receive({data: '{"type":"error","code":401}'});
    assert.equal(app.globalData.token, '');
    assert.equal(sent.length, 3);
    assert.deepEqual(events.map(e => e.type), ['done', 'error']);
  } finally {
    delete globalThis.getApp;
    delete globalThis.wx;
  }
});

function chatPage(overrides = {}) {
  let page
  const code = readFileSync(new URL('../mini-program/pages/chat/chat.js', import.meta.url), 'utf8')
  runInNewContext(code.replace(/^import .*$/gm, ''), {
    Page: value => { page = value },
    wx: {createInnerAudioContext: () => ({stop(){}}), showToast(){}},
    ...overrides
  })
  page.setData = updates => Object.assign(page.data, updates)
  return page
}

test('closing history and selecting a preference shortcut preserve a draft', () => {
  const page = chatPage()
  page.setData({showHistory:true, convId:'old', messages:[{content:'历史'}], inputText:'草稿'})
  page.closeHistory()
  assert.equal(page.data.showHistory, false)
  assert.equal(page.data.convId, 'old')
  assert.equal(page.data.messages.length, 1)
  const e = {currentTarget:{dataset:{command:'/记忆'}}}
  page.prepare(e)
  assert.equal(page.data.inputText, '草稿')
  page.setData({inputText:''})
  page.prepare(e)
  assert.equal(page.data.inputText, '/记忆')
})

test('switching chats while login is pending cannot send the new draft', async () => {
  let resolve, calls=0
  const login = new Promise(r=>{resolve=r})
  const page = chatPage({getApp:()=>({doLogin:()=>login}), chatStream:()=>calls++})
  page.setData({inputText:'相同草稿'})
  const pending=page.send()
  page.newConv()
  page.setData({inputText:'相同草稿'})
  resolve(true)
  await pending
  assert.equal(calls,0)
  assert.equal(page.data.inputText,'相同草稿')
})

test('an interrupted turn restores unsent text without automatic replay', async () => {
  let cb
  const page=chatPage({getApp:()=>({doLogin:async()=>true}),chatStream:(text,callback)=>{cb=callback}})
  page.setData({inputText:'保留这段文字'})
  await page.send()
  cb({type:'error',content:'连接中断'})
  assert.equal(page.data.messages.length,0)
  assert.equal(page.data.inputText,'保留这段文字')
  assert.equal(page.data.sending,false)
})
