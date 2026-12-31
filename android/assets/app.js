'use strict'
const $ = (s) => document.querySelector(s)
const main = $('main')
const roster = [
  {
    id: 'pure',
    name: '清禾',
    photo: 'qingchun',
    style: '书、电影与摄影',
    topics: ['film', 'library', 'petals'],
  },
  { id: 'mature', name: '若琳', photo: 'yujie', style: '工作与选择', topics: ['moon', 'hike', 'rain'] },
  { id: 'sweet', name: '小糖', photo: 'tianmei', style: '生活与关系', topics: ['rain', 'sea', 'bread'] },
  { id: 'spicy', name: '辣辣', photo: 'lamei', style: '旅行与运动', topics: ['ride', 'hike', 'sea'] },
]
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => '&#' + c.charCodeAt(0) + ';')
const photo = (r) => `<img class="portrait" src="${r.photo}.webp" alt="">`
const brand = `<div class="brand">${mark}小暖</div>`
const buttonIcon = (id, label, glyph) =>
  `<button class="symbol" id="${id}" aria-label="${label}" title="${label}">${icon(glyph)}</button>`
const back = buttonIcon('back', '返回', 'back')
const dialog = $('dialog')
function panel(title, body) {
  dialog.innerHTML = `<header><h2 id="panel-title">${esc(title)}</h2>${buttonIcon('dismiss', '关闭', 'close')}</header>${body}`
  if (!dialog.open) dialog.showModal()
  else $('#dismiss').focus({ preventScroll: true })
  dialog.scrollTop = 0
  $('#dismiss').onclick = closePanel
  dialog.onclick = (e) => {
    if (e.target !== dialog || pending) return
    const r = dialog.getBoundingClientRect()
    if (e.clientY < r.top || e.clientX < r.left || e.clientX > r.right || e.clientY > r.bottom)
      closePanel()
  }
}
function closePanel() {
  dialog.close()
  dialog.replaceChildren()
}
const themeNames = { system: '跟随系统', light: '浅色', dark: '深色' }
let theme = localStorage.getItem('appearance') || 'system'
const themeName = () => themeNames[theme] || themeNames.system
function paintTheme() {
  const dark =
    theme === 'dark' ||
    (theme === 'system' && (window.nativeNight ?? matchMedia('(prefers-color-scheme: dark)').matches))
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  document.title = dark ? '小暖 · 深色' : '小暖'
}
paintTheme()
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', paintTheme)
function chooseTheme() {
  panel(
    '外观',
    Object.entries(themeNames)
      .map(
        ([key, label]) =>
          `<button class="option" data-theme-choice="${key}" aria-pressed="${theme === key}">${label}${theme === key ? icon('check') : ''}</button>`,
      )
      .join(''),
  )
  for (const b of dialog.querySelectorAll('[data-theme-choice]'))
    b.onclick = () => {
      theme = b.dataset.themeChoice
      if (!preview)
        try {
          localStorage.setItem('appearance', theme)
        } catch {
          toast('外观未保存')
        }
      paintTheme()
      closePanel()
      $('#theme small').textContent = themeName()
    }
}
let base = localStorage.getItem('origin') || '',
  token = '',
  who = '',
  role = '',
  preview = false
let epoch = 0,
  page = '',
  sock = null,
  toastTimer,
  pending = false
const paused = new Set()
const sessions = new Map()
const samples = new Map()
const partner = () => roster.find((r) => r.id === role)
const current = () => sessions.get(role)
const fresh = () => ({ cid: '', turns: [], draft: '', saved: [], error: '' })
const active = (el) => !!el?.isConnected
function toast(t) {
  clearTimeout(toastTimer)
  const note = $('aside')
  note.textContent = t
  note.hidden = false
  toastTimer = setTimeout(() => (note.hidden = true), 3000)
}
function clearError(field) {
  const target = field.getAttribute('aria-errormessage')
  if (target) document.getElementById(target)?.remove()
  field.removeAttribute('aria-invalid')
  field.removeAttribute('aria-errormessage')
}
function warn(field, message) {
  clearError(field)
  const text = document.createElement('span')
  text.id = field.id + '-error'
  text.className = 'field-error'
  text.setAttribute('role', 'alert')
  text.textContent = message
  const row = field.closest('.field') || field
  row.after(text)
  field.setAttribute('aria-errormessage', text.id)
  field.setAttribute('aria-invalid', 'true')
  field.addEventListener('input', () => clearError(field), { once: true })
  field.focus()
  row.scrollIntoView({ block: 'center' })
}
function show(name, body) {
  clearTimeout(toastTimer)
  $('aside').hidden = true
  epoch++
  page = name
  if (dialog.open) closePanel()
  main.className = name
  main.innerHTML = body
  window.scrollTo(0, 0)
}
function reset() {
  const old = sock
  sock = null
  old?.close()
  paused.clear()
  localHistory.clear()
  browse = blankBrowse()
  samples.clear()
  if (preview) {
    theme = localStorage.getItem('appearance') || 'system'
    paintTheme()
  }
  sessions.clear()
  token = who = role = ''
  preview = false
  $('aside').hidden = true
  auth()
}
// Local samples never use fetch, storage or the model. A corrected slot loses its source.
function offline(path, body) {
  const [id, action, key] = path.split('/')
  if (!samples.has(id)) samples.set(id, new Map())
  const entries = samples.get(id)
  if (action === 'memory-status') {
    if (body) body.enabled ? paused.delete(id) : paused.add(id)
    return {
      enabled: !paused.has(id),
      automatic: Array.from(entries)
        .filter(([, v]) => v.content)
        .map(([k]) => k),
    }
  }
  if (action === 'history') {
    const list = offlineHistory(id)
    return key ? list.find((t) => t.id === key)?.turns || [] : list
  }
  if (action === 'memory-source') return entries.get(decodeURIComponent(key))
  if (action !== 'memory') throw Error('在线操作需要登录')
  if (!body) return Array.from(entries, ([key, { value }]) => ({ key, value }))
  if (body.action === 'set') entries.set(body.key, { value: body.value })
  else entries.delete(body.key)
  return { message: '已更新本次体验的记忆' }
}
async function api(path, body) {
  if (preview) return offline(path, body)
  const version = epoch,
    timeout = new AbortController()
  const timer = setTimeout(() => timeout.abort(), 20000)
  let res, data
  try {
    res = await fetch(base + '/api/v1/mobile/' + path, {
      method: body ? 'POST' : 'GET',
      redirect: 'error',
      cache: 'no-store',
      signal: timeout.signal,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: 'Bearer ' + token } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    })
    data = await res.json().catch(() => null)
  } catch {
    throw Error('连接失败，请检查服务地址与网络')
  } finally {
    clearTimeout(timer)
  }
  if (version !== epoch) throw Error('页面已切换')
  if (res.status === 401 && token) {
    reset()
    toast('登录已过期，请重新登录')
    throw Error('登录已过期')
  }
  if (!res.ok || !data)
    throw Object.assign(Error(typeof data?.detail === 'string' ? data.detail : '请求未完成'), {
      status: res.status,
    })
  return data
}
// Block competing navigations during a write, and always restore previous disabled states.
async function run(action) {
  if (pending || sock) return
  pending = true
  const controls = [...main.querySelectorAll('button:enabled')]
  for (const b of controls) b.disabled = true
  main.setAttribute('aria-busy', 'true')
  const locked = [...dialog.querySelectorAll('button:enabled')]
  for (const b of locked) b.disabled = true
  const version = epoch
  try {
    await action()
  } catch (e) {
    if (version !== epoch) return
    if (page === 'login') {
      const field =
        /账号|用户名/.test(e.message) && !/密码/.test(e.message)
          ? '#username'
          : /密码/.test(e.message)
            ? '#pwd'
            : '#address'
      warn($(field), e.message)
    } else if (dialog.open) {
      const alert = dialog.querySelector('[role=alert]') || document.createElement('p')
      alert.setAttribute('role', 'alert')
      alert.className = 'failure'
      alert.textContent = e.message
      dialog.append(alert)
    } else toast(e.message)
  } finally {
    pending = false
    main.removeAttribute('aria-busy')
    for (const b of locked) if (active(b)) b.disabled = false
    for (const b of controls) if (active(b)) b.disabled = false
  }
}
function auth(reg = false, name = '', address = base) {
  show(
    'login',
    `<div class="landscape">${brand}</div>
    <section class="sheet">
     <div class="row"><h1>${reg ? '注册' : '登录'}</h1><button class="link" id="switch">${reg ? '返回登录' : '创建账号'}${icon('next')}</button></div>
     <form novalidate>
       <label for="username">账号</label><div class="field"><input id="username" value="${esc(name)}" autocomplete="username" autocapitalize="none" maxlength="32" required placeholder="${reg ? '3–32 位字母、数字或下划线' : ''}" pattern="[A-Za-z0-9_]{3,32}"></div>
       <label for="pwd">密码</label><div class="field"><input type="password" id="pwd" autocomplete="${reg ? 'new' : 'current'}-password" required minlength="10" maxlength="128" placeholder="${reg ? '至少 10 位' : ''}"><button class="symbol" type="button" aria-label="显示密码" id="reveal">${icon('eye')}</button></div>
       ${reg ? '<label for="confirm">确认密码</label><div class="field"><input type="password" id="confirm" autocomplete="new-password" required placeholder="再次输入密码"></div>' : ''}
       <label for="address">服务器</label><div class="field"><input id="address" type="url" value="${esc(address)}" required autocapitalize="none" autocorrect="off" spellcheck="false" placeholder="https://"></div>
       <button class="primary">${reg ? '注册并登录' : '登录'}</button>
     </form>
     <p class="privacy">所选服务器处理账号与消息，管理员可查看对话。</p>
     ${reg ? '' : `<button id="tryout">离线体验 ${icon('arrow')}</button>`}
    </section>`,
  )
  if (!reg)
    $('#tryout').onclick = () => {
      preview = true
      who = '访客'
      startBrowse()
    }
  $('#switch').onclick = () => auth(!reg, $('#username').value, $('#address').value)
  $('#reveal').onclick = (e) => {
    const field = $('#pwd')
    const visible = field.type === 'password'
    field.type = visible ? 'text' : 'password'
    e.currentTarget.innerHTML = icon(visible ? 'blind' : 'eye')
    e.currentTarget.setAttribute('aria-label', visible ? '隐藏密码' : '显示密码')
  }
  const form = $('form')
  form.noValidate = true
  const hints = {
    username: '请输入 3–32 位字母、数字或下划线',
    pwd: '密码需为 10–128 位',
    confirm: '请再次输入密码',
    address: '请填写有效的 HTTPS 服务根地址',
  }
  form.onsubmit = (e) => {
    e.preventDefault()
    for (const field of form.querySelectorAll('input')) {
      clearError(field)
      if (!field.validity.valid) return warn(field, hints[field.id])
    }
    if (!$('#pwd').value.trim()) return warn($('#pwd'), '密码不能全为空格')
    if (reg && $('#pwd').value !== $('#confirm').value) return warn($('#confirm'), '两次密码不一致')
    let url
    try {
      url = new URL($('#address').value)
    } catch {
      return warn($('#address'), '请检查服务地址')
    }
    if (
      url.protocol !== 'https:' ||
      url.username ||
      url.password ||
      url.pathname !== '/' ||
      url.search ||
      url.hash ||
      url.hostname === 'appassets.androidplatform.net'
    )
      return warn($('#address'), '请使用 HTTPS 服务根地址')
    run(async () => {
      base = url.origin
      const username = $('#username').value
      const data = await api(reg ? 'register' : 'login', { username, password: $('#pwd').value })
      if (!data.token) throw Error('服务响应无效')
      try {
        localStorage.setItem('origin', base)
      } catch {
        /* Session still works. */
      }
      token = data.token
      who = username
      startBrowse()
    })
  }
}
function setStatus(id, state) {
  if (state.enabled) paused.delete(id)
  else paused.add(id)
}
function logout() {
  run(async () => {
    if (preview) return reset()
    try {
      await api('logout', {})
      reset()
    } catch {
      reset()
      toast('已退出本机，远端会话可能仍有效')
    }
  })
}
// The offline mode plays complete sample turns. It never imitates a live composer.
const example = [
  {
    title: '我叫阿远，喜欢花茶',
    msg: '以后叫我阿远吧，我平时喜欢喝花茶。',
    reply: '阿远，你一般喝茉莉还是桂花？',
    facts: { 称呼: '阿远', 饮品偏好: '喜欢喝花茶' },
  },
  {
    title: '我喜欢拍胶片',
    msg: '我平时喜欢拍胶片，最喜欢拍傍晚的海。',
    reply: '我喜欢太阳刚落下去的那几分钟。天还有点亮，岸边的灯已经开了。你平时用哪款胶卷？',
    facts: { 兴趣爱好: '拍胶片' },
  },
  {
    title: '准备跑一次半马',
    msg: '我的长期目标是跑完半程马拉松。',
    reply: '你现在一次能跑多远？先看最近一个月的跑量，再定比赛时间。',
    facts: { 长期目标: '跑完半程马拉松' },
  },
]
const followUps = [
  {
    title: '茉莉，冷泡的',
    msg: '茉莉，冷泡的。',
    reply: '冷泡出来的茉莉香气很轻。我有时会往里面加一片柠檬。',
  },
  {
    title: '最近在用黑白卷',
    msg: '最近在用黑白卷。',
    reply: '那我会试着把防波堤也拍进去。白色的浪花落在黑色的岩石上，反差很漂亮。',
  },
  {
    title: '每次五公里',
    msg: '每次跑五公里，一周两次。',
    reply: '那先看看能不能稳定出门跑。比起纠结配速，我更在意第二天腿的感觉。',
  },
]
function demoChoices(s) {
  const last = s.turns[s.turns.length - 2]?.content
  const recent = example.findIndex((e) => e.msg === last)
  const used = new Set(s.turns.filter((t) => t.role === 'user').map((t) => t.content))
  const order = { pure: [1, 0, 2], mature: [2, 1, 0], sweet: [0, 1, 2], spicy: [2, 0, 1] }[role]
  const options = order.filter((i) => !used.has(example[i].msg))
  const answer = recent >= 0 ? `<button data-follow="${recent}">${followUps[recent].title}</button>` : ''
  const other = options.map((i) => `<button data-demo="${i}">${example[i].title}</button>`).join('')
  return answer + other || '<button id="another">新对话</button>'
}
function newChat() {
  const s = current()
  // Until the first send, the inbox should still return to the latest real conversation.
  sessions.set(role, {
    ...fresh(),
    opened: true,
    draft: s.draft,
    edited: s.edited,
    previous: s.previous || (s.turns.length ? s : undefined),
  })
  chat()
  $('#message')?.focus()
}
const localHistory = new Map()
let localId = 0
function offlineHistory(id) {
  return [...(localHistory.get(id)?.values() || [])].sort((a, b) => b.updated - a.updated)
}
function playExample(item) {
  if (!preview) return
  const s = current(),
    entries = samples.get(role)
  s.edited = Date.now()
  delete s.previous
  s.cid ||= 'demo' + ++localId
  s.turns.push(
    { role: 'user', content: item.msg, time: s.edited },
    { role: 'assistant', content: item.reply, time: s.edited },
  )
  if (!localHistory.has(role)) localHistory.set(role, new Map())
  const opened = s.turns[0].time
  localHistory
    .get(role)
    .set(s.cid, {
      id: s.cid,
      title: s.turns[0].content,
      turns: s.turns,
      message_count: s.turns.length,
      created_at: new Date(opened).toLocaleString('sv-SE'),
      time: opened,
      updated: s.edited,
    })
  s.saved = []
  if (!paused.has(role))
    for (const [key, value] of Object.entries(item.facts)) {
      if (entries.has(key)) continue
      entries.set(key, { value, content: item.msg })
      s.saved.push(key)
    }
  chat()
}
function chatActions() {
  const enabled = !paused.has(role)
  panel(
    partner().name,
    `<button class="option" id="new">${icon('plus')}新对话</button>
    ${current().turns.length ? `<button class="option" id="findMessages">${icon('search')}查找消息</button>` : ''}
    <button class="option" id="history">${icon('history')}历史对话</button>
    <button class="option" id="use">${icon(enabled ? 'pause' : 'resume')}${enabled ? '暂停记忆' : '启用记忆'}</button>`,
  )
  $('#new').onclick = newChat
  if ($('#findMessages')) $('#findMessages').onclick = findMessages
  $('#history').onclick = past
  $('#use').onclick = toggleMemory
}
function chat() {
  const r = partner(),
    s = current()
  const mode = [preview ? '离线示例' : '', paused.has(role) ? '记忆已暂停' : '']
    .filter(Boolean)
    .join(' · ')
  show(
    'chat',
    `<header>${back}<div class="identity">${photo(r)}<div><b>${r.name}</b>${mode ? `<small>${mode}</small>` : ''}</div></div>
    ${buttonIcon('more', '角色记忆', 'book')}${buttonIcon('options', '对话选项', 'dots')}</header>
    <div class="scroll-area"><div class="thread" role="log" aria-label="聊天记录"></div>
    <button class="jump" id="jump" aria-label="回到最新消息" hidden>${icon('down')}</button></div>
    <div class="bottom">
    ${s.error ? `<div role="alert" class="failure">${esc(s.error)}</div>` : ''}
    ${s.saved.length && !paused.has(role) ? `<button class="saved" id="saved">${icon('book')}<span>记忆已更新 · ${esc(s.saved.join('、'))}</span>${icon('next')}</button>` : ''}
    ${
      preview
        ? s.turns.length
          ? `<div class="demos">${demoChoices(s)}</div>`
          : ''
        : `<form><footer><textarea id="message" aria-label="消息" maxlength="2000" required rows="1" placeholder="消息"></textarea><button aria-label="发送" id="send" disabled>${icon('send')}</button></footer></form>`
    }
    </div>`,
  )
  $('#back').onclick = backFromChat
  $('#more').onclick = memory
  $('#options').onclick = chatActions
  if ($('#saved')) $('#saved').onclick = memory
  if (!preview) {
    const field = $('#message')
    field.value = s.draft
    field.oninput = () => {
      s.draft = field.value
      s.edited = Date.now()
      fit(field)
    }
    field.onkeydown = (e) => {
      if (
        e.key === 'Enter' &&
        !e.shiftKey &&
        !e.isComposing &&
        e.keyCode !== 229 &&
        matchMedia('(pointer: fine)').matches
      ) {
        e.preventDefault()
        send(field.value.trim())
      }
    }
    fit(field)
    $('form').onsubmit = (e) => {
      e.preventDefault()
      send(field.value.trim())
    }
  }
  const log = $('.thread')
  const jump = $('#jump')
  log.onscroll = () => {
    jump.hidden =
      !!$('#textQuery') ||
      log.scrollHeight - log.scrollTop - log.clientHeight < log.clientHeight * 0.55 + 48 ||
      !current().turns.length
  }
  jump.onclick = () => {
    log.scrollTop = log.scrollHeight
  }
  draw()
  if (preview) {
    for (const b of main.querySelectorAll('[data-demo]'))
      b.onclick = () => playExample(example[b.dataset.demo])
    const follow = $('[data-follow]')
    if (follow) follow.onclick = () => playExample({ ...followUps[follow.dataset.follow], facts: {} })
    if ($('#another')) $('#another').onclick = newChat
  }
}
// Search the loaded conversation only. No query or message text is sent to a service.
function findMessages() {
  closePanel()
  const top = $('.chat>header'),
    log = $('.thread')
  const before = log.scrollTop
  $('#jump').hidden = true
  const bar = document.createElement('header')
  bar.className = 'search-bar'
  bar.innerHTML =
    buttonIcon('endSearch', '关闭查找', 'back') +
    searchField('textQuery', '查找消息') +
    '<small aria-live="polite"></small>' +
    buttonIcon('earlier', '上一条', 'down') +
    buttonIcon('later', '下一条', 'down')
  top.hidden = true
  $('.bottom').hidden = true
  top.after(bar)
  const input = $('#textQuery'),
    matches = bar.querySelector('small')
  const rows = [...log.querySelectorAll('.bubble')]
  let hits = [],
    cursor = -1
  function select(index) {
    if (hits.length) {
      hits[cursor]?.classList.remove('hit')
      cursor = (index + hits.length) % hits.length
      const hit = hits[cursor]
      hit.classList.add('hit')
      hit.scrollIntoView({ block: 'center' })
    }
    matches.textContent = input.value.trim() ? (hits.length ? `${cursor + 1}/${hits.length}` : '0') : ''
    $('#earlier').disabled = $('#later').disabled = hits.length < 2
  }
  function close() {
    hits[cursor]?.classList.remove('hit')
    top.hidden = false
    $('.bottom').hidden = false
    bar.remove()
    log.scrollTop = before
    log.onscroll()
    $('#options').focus({ preventScroll: true })
  }
  input.oninput = () => {
    hits[cursor]?.classList.remove('hit')
    const query = input.value.toLowerCase().trim()
    hits = query ? rows.filter((b) => b.textContent.toLowerCase().includes(query)) : []
    cursor = -1
    select(hits.length - 1)
  }
  input.onkeydown = (e) => {
    if (e.isComposing) return
    if (e.key === 'Enter') select(cursor + (e.shiftKey ? -1 : 1))
    if (e.key === 'Escape') {
      e.preventDefault()
      close()
    }
  }
  $('#earlier').onclick = () => select(cursor - 1)
  $('#later').onclick = () => select(cursor + 1)
  $('#endSearch').onclick = close
  input.oninput()
  input.focus()
}
function fit(field) {
  $('#send').disabled = !field.value.trim() || !!sock
  const thread = $('.thread')
  const pinned = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 56
  field.rows = 1
  while (field.rows < 5 && field.scrollHeight > field.clientHeight + 2) field.rows++
  if (pinned) thread.scrollTop = thread.scrollHeight
}
function draw() {
  const thread = $('.thread'),
    r = partner(),
    s = current()
  thread.replaceChildren()
  if (!s.turns.length) {
    const suggestions = r.topics.map((id) => cards.find((c) => c.id === id))
    thread.innerHTML = `<section class="opener"><img class="cover" alt="" src="${suggestions[0].id}.webp">
       ${preview ? demoChoices(s) : suggestions.map((c, i) => `<button data-prompt="${i}"><span>${c.msg}</span>${icon('turn')}</button>`).join('')}</section>`
    for (const b of thread.querySelectorAll('[data-prompt]'))
      b.onclick = () => {
        const c = suggestions[b.dataset.prompt]
        const field = $('#message')
        const draft = field.value
        const next = draft ? draft + '\n' + c.msg : c.msg
        if (next.length > 2000) return toast('草稿已满')
        if (!draft.endsWith(c.msg)) field.value = next
        field.oninput()
        field.focus()
      }
    return
  }
  let lastTime = 0
  for (const t of s.turns) {
    const when = t.time
      ? new Date(typeof t.time === 'string' ? t.time.replace(' ', 'T') : t.time).getTime()
      : 0
    if (when && when - lastTime > 600000) {
      const date = document.createElement('time')
      date.textContent = niceTime(when)
      thread.append(date)
    }
    if (when) lastTime = when
    const el = document.createElement('div')
    el.className = 'message' + (t.role === 'user' ? ' mine' : '')
    if (t.role !== 'user') el.innerHTML = photo(r)
    const bubble = document.createElement('div')
    bubble.className = 'bubble'
    bubble.textContent = t.content
    if (t.incomplete) bubble.classList.add('incomplete')
    el.append(bubble)
    thread.append(el)
  }
  thread.scrollTop = thread.scrollHeight
}
function send(msg) {
  if (!msg || sock || pending || preview) return
  let ws
  try {
    ws = new WebSocket(base.replace(/^https:/, 'wss:') + '/ws/v1/gf/chat')
  } catch {
    return toast('无法建立连接，草稿已保留')
  }
  sock = ws
  const s = current(),
    reply = { role: 'assistant', content: '' }
  s.edited = Date.now()
  delete s.previous
  s.turns.push({ role: 'user', content: msg, time: s.edited }, reply)
  s.draft = ''
  s.saved = []
  s.error = ''
  $('textarea').value = ''
  fit($('textarea'))
  $('#saved')?.remove()
  $('.failure')?.remove()
  draw()
  const thread = $('.thread'),
    bubble = thread.lastChild.lastChild
  bubble.classList.add('typing')
  bubble.textContent = '正在回复…'
  main.querySelectorAll('button:not(#jump)').forEach((b) => (b.disabled = true))
  const stop = document.createElement('button')
  stop.className = 'stop'
  stop.textContent = '停止接收'
  stop.onclick = () => finish('接收已停止，请核对历史对话')
  $('.bottom').prepend(stop)
  const timer = setTimeout(() => finish('等待超时，请先核对历史对话。'), 150000)
  function finish(error = '') {
    if (sock !== ws) return
    clearTimeout(timer)
    sock = null
    ws.close()
    if (!reply.content) s.turns.pop()
    if (error) {
      s.error = error
      if (!reply.content) {
        s.turns.pop()
        if (!s.draft) s.draft = msg
        else s.turns.push({ role: 'user', content: msg, incomplete: true })
      } else reply.incomplete = true
    }
    if (!error && !reply.content) s.error = '未收到回复，请核对历史对话'
    const keep = thread.scrollHeight - thread.clientHeight - thread.scrollTop > 80
    const position = thread.scrollTop
    const focused = document.activeElement === $('textarea')
    chat()
    if (focused) $('textarea').focus({ preventScroll: true })
    if (keep) $('.thread').scrollTop = position
  }
  ws.onopen = () => {
    if (sock === ws)
      ws.send(
        JSON.stringify({
          token,
          character_id: role,
          conversation_id: s.cid,
          message: msg,
          use_memory: !paused.has(role),
        }),
      )
  }
  ws.onmessage = (ev) => {
    if (sock !== ws) return
    let m
    try {
      m = JSON.parse(ev.data)
    } catch {
      return finish('响应格式异常，请核对历史对话。')
    }
    if (m?.type === 'conv' && typeof m.content === 'string') s.cid = m.content
    if (m?.type === 'token' && typeof m.content === 'string') {
      const nearEnd = thread.scrollHeight - thread.clientHeight - thread.scrollTop < 64
      reply.content += m.content
      bubble.classList.remove('typing')
      bubble.textContent = reply.content
      if (nearEnd) thread.scrollTop = thread.scrollHeight
    }
    if (m?.type === 'error') {
      finish(m.content || '发送失败，请核对历史对话。')
      if (m.code === 401) {
        reset()
        toast('登录已过期，请重新登录')
      }
    }
    if (m?.type === 'memory_saved' && Array.isArray(m.keys)) s.saved = m.keys
    if (m?.type === 'done') finish()
  }
  ws.onclose = () => finish('连接中断，请先核对历史对话。')
}
function section(name, title) {
  show(
    name,
    `<header>${back}<h2>${esc(title)}</h2>${photo(partner())}</header><section aria-live="polite">正在加载…</section>`,
  )
  $('#back').onclick = browse.tab === 'profile' ? returnToFeed : chat
  return $('section')
}
function retry(container, error, again) {
  if (!active(container)) return
  container.innerHTML = `<div class="empty"><b>${esc(error.message)}</b><button class="link" id="retry">重试</button></div>`
  $('#retry').onclick = again
}
async function past() {
  const container = section('past', '历史对话')
  try {
    const list = await api(role + '/history')
    if (!active(container)) return
    container.innerHTML = searchField('pastQuery', '搜索对话标题') + '<div class="list"></div>'
    function refresh() {
      const q = $('#pastQuery').value.trim().toLowerCase()
      $('.list').innerHTML =
        list
          .map((t, i) => {
            const title = t.title || '新对话'
            if (!title.toLowerCase().includes(q)) return ''
            return `<button class="record" data-i="${i}"><span><b>${esc(title)}</b><small>${esc(localStamp(t))} · ${esc(t.message_count)} 条消息</small></span>${icon('next')}</button>`
          })
          .join('') || `<div class="empty">${q ? '没有匹配的对话' : '暂无对话'}</div>`
      for (const b of container.querySelectorAll('[data-i]'))
        b.onclick = () =>
          run(async () => {
            const id = list[b.dataset.i].id
            const turns = await api(role + '/history/' + encodeURIComponent(id))
            // Reading an older thread must not make it the most recent conversation.
            // Sending a message drops the snapshot in send() or playExample().
            const prior = current().previous || current()
            sessions.set(role, {
              ...fresh(),
              previous: prior.turns.length && prior.cid !== id ? prior : undefined,
              opened: true,
              cid: id,
              turns,
              draft: current().draft,
              edited: current().edited,
            })
            chat()
          })
    }
    $('#pastQuery').oninput = refresh
    refresh()
  } catch (e) {
    retry(container, e, past)
  }
}
function toggleMemory() {
  run(async () => {
    const state = await api(role + '/memory-status', { enabled: paused.has(role) })
    setStatus(role, state)
    current().saved = []
    if (page === 'memory') await memory()
    else chat()
    toast(state.enabled ? '已开启记忆' : '已暂停记忆读写')
  })
}
async function memory(q = '') {
  if (typeof q !== 'string') q = ''
  const container = section('memory', partner().name + '的记忆')
  try {
    const [rows, state] = await Promise.all([api(role + '/memory'), api(role + '/memory-status')])
    if (!active(container)) return
    current().saved = []
    setStatus(role, state)
    const auto = new Set(state.automatic)
    container.innerHTML = `<div class="memohead"><b>自动记忆</b>
       <button id="toggle" role="switch" aria-label="自动记忆" aria-checked="${state.enabled}"><i></i></button></div>
       ${state.enabled ? '' : '<p class="sub">已暂停读取和新增记忆。</p>'}
       <div class="row count"><h2>已保存</h2><small>${rows.length} / 32</small></div>
       ${rows.length > 1 ? searchField('findMemory', '搜索记忆', q) : ''}
       <div class="list">${rows.map((row, i) => `<button class="memory-row" data-fact="${i}"><span><small>${esc(row.key)}</small><b class="fact">${esc(row.value)}</b></span>${icon('next')}</button>`).join('') || `<div class="empty">${icon('book')}暂无记忆</div>`}</div><p class="empty" id="noFacts" role="status" hidden>没有匹配的记忆</p>`
    $('#toggle').onclick = toggleMemory
    const buttons = [...container.querySelectorAll('[data-fact]')]
    const field = $('#findMemory')
    if (field) {
      field.oninput = () => {
        q = field.value
        const term = q.trim().toLowerCase()
        buttons.forEach((b, i) => {
          b.hidden = ![rows[i].key, rows[i].value].some((text) => text.toLowerCase().includes(term))
        })
        $('#noFacts').hidden = buttons.some((b) => !b.hidden)
      }
      field.oninput()
    }
    for (const b of buttons)
      b.onclick = () => {
        const index = b.dataset.fact,
          row = rows[index]
        factDialog(row, index, auto.has(row.key), q)
      }
  } catch (e) {
    retry(container, e, memory)
  }
}
function factDialog(row, i, automatic, query) {
  const { key, value } = row
  const restore = () => factDialog(row, i, automatic, query)
  panel(
    key,
    `<p class="value">${esc(value)}</p>
    ${automatic ? `<button class="option" data-source="${i}" aria-expanded="false">${icon('chat')}查看原话</button>` : ''}
    <button class="option" data-edit="${i}">${icon('edit')}纠正</button>
    <button class="option" data-del="${i}">${icon('remove')}忘记</button>`,
  )
  if (automatic) {
    const b = $('[data-source]')
    b.onclick = async () => {
      const old = $('blockquote')
      if (old) {
        old.remove()
        b.setAttribute('aria-expanded', 'false')
        b.innerHTML = icon('chat') + '查看原话'
        return
      }
      b.disabled = true
      try {
        const source = await api(role + '/memory-source/' + encodeURIComponent(key))
        if (!active(b)) return
        if (!source?.content || source.value !== value) throw Error('记录已变化，请刷新')
        const quote = document.createElement('blockquote')
        quote.textContent = source.content
        if (source.created_at) {
          const date = document.createElement('small')
          date.textContent = localStamp(source)
          quote.append(date)
        }
        b.after(quote)
        b.setAttribute('aria-expanded', 'true')
        b.innerHTML = icon('chat') + '收起原话'
      } catch (e) {
        if (active(b)) b.textContent = e.message + ' · 重试'
      } finally {
        b.disabled = false
      }
    }
  }
  function change(action, data = '') {
    run(async () => {
      await api(role + '/memory', { action, key, value: data })
      await memory(query)
      toast(action === 'set' ? '已纠正' : '已忘记')
    })
  }
  $('[data-edit]').onclick = () => {
    panel(
      '纠正记忆',
      `<form novalidate><label for="correction">${esc(key)}</label>
      <div class="field"><input id="correction" maxlength="160" required></div>
      <div class="row controls"><button type="button" id="cancel">取消</button><button class="primary">保存纠正</button></div></form>`,
    )
    const input = $('#correction')
    input.value = value
    input.focus()
    $('#cancel').onclick = restore
    $('dialog form').onsubmit = (e) => {
      e.preventDefault()
      if (!input.value.trim()) return warn(input, '记忆内容不能为空')
      change('set', input.value.trim())
    }
  }
  $('[data-del]').onclick = () => {
    panel(
      '忘记「' + key + '」？',
      '<p>仅删除这条记忆，保留原对话。</p><div class="row controls"><button id="cancel">取消</button><button class="primary" id="forget">确认忘记</button></div>',
    )
    $('#cancel').onclick = restore
    $('#forget').onclick = () => change('delete')
  }
}
dialog.oncancel = (e) => {
  e.preventDefault()
  if (!pending) closePanel()
}
window.backPage = () => {
  if (pending || sock) return true
  if (dialog.open) closePanel()
  else if ($('#endSearch')) $('#endSearch').click()
  else if (['chat', 'memory', 'past', 'detail', 'favorites'].includes(page)) $('#back').click()
  else if (page === 'inbox' && browse.searching) $('#lookup').click()
  else if (page === 'home' && (browse.topicsSearch || browse.tag !== '全部')) {
    browse.query = ''
    browse.tag = '全部'
    browse.topicsSearch = false
    home()
  } else if (['profile', 'home'].includes(page)) openTab('inbox')
  else if (page === 'login' && $('#confirm')) $('#switch').click()
  else return false
  return true
}
auth()
