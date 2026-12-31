'use strict'
const $ = (selector) => document.querySelector(selector)
const pages = {
  dashboard: '工作概览',
  knowledge: '知识库',
  conversations: '对话记录',
  users: '用户管理',
  config: '系统配置',
}
const icons = {
  dashboard: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  knowledge: 'M4 4h6v16H4z M14 4l5-1 3 16-5 1z M4 8h6',
  conversations: 'M21 11a9 8 0 0 1-9 8H8l-5 2 1-6a9 8 0 1 1 17-4z M8 10h8 M8 14h4',
  users:
    'M3 20v-2a5 5 0 0 1 5-5h3a5 5 0 0 1 5 5v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M17 4a4 4 0 0 1 0 7 M18 14q4 1 3 6',
  config: 'M4 7h7m4 0h5M4 17h3m4 0h9M15 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M11 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  panel: 'M3 4h18v16H3zM9 4v16',
  menu: 'M3 6h18M3 12h18M3 18h18',
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  next: 'M9 6l6 6-6 6',
  close: 'M6 6l12 12M6 18 18 6',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
  eye: 'M2 12Q12-3 22 12 12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
  blind: 'M3 3l18 18M6 6Q4 8 2 12q6 9 14 6M9 5q7-2 13 7l-3 4M10 10a3 3 0 0 0 4 4',
  mark: 'M14 47Q31 36 43 46Q59 26 82 26Q62 32 46 58Q34 43 14 47ZM18 64Q28 56 37 62Q43 56 55 54Q44 59 38 70Q29 62 18 64Z',
  chunks: 'M3 7l9-4 9 4-9 4z M3 12l9 4 9-4 M3 17l9 4 9-4',
  logout: 'M10 4H4v16h6 M10 12h11m-4-4 4 4-4 4',
  upload: 'M12 16V3m-5 5 5-5 5 5 M4 14v6h16v-6',
  refresh: 'M20 10a8 8 0 1 0-1 6 M20 4v6h-6',
}
function icon(name) {
  const ns = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(ns, 'svg')
  const path = document.createElementNS(ns, 'path')
  path.setAttribute('d', icons[name])
  for (const [key, val] of Object.entries({
    viewBox: '0 0 24 24',
    width: 18,
    height: 18,
    fill: 'none',
    stroke: 'currentColor',
    'stroke-width': 1.7,
    'stroke-linecap': 'round',
    'stroke-linejoin': 'round',
    'aria-hidden': true,
  }))
    svg.setAttribute(key, val)
  svg.append(path)
  return svg
}
function node(tag, cls, ...children) {
  const el = document.createElement(tag)
  el.className = cls
  el.append(...children)
  return el
}
function button(label, action, cls = '') {
  const el = node('button', cls, label)
  el.type = 'button'
  el.onclick = async () => {
    const active = document.activeElement === el
    const revision = generation
    el.disabled = true
    try {
      await action(el)
    } catch (error) {
      if (revision === generation) notify(error.message)
    } finally {
      el.disabled = false
      if (active && el.isConnected && document.activeElement === document.body)
        el.focus({ preventScroll: true })
    }
  }
  return el
}

let token = sessionStorage.getItem('xn_admin') || ''
localStorage.removeItem('admin_token')
let generation = 0,
  page = 'dashboard',
  number = 1,
  query = '',
  maxMB
const content = $('#content')
const notify = (msg) => {
  $('#notice').textContent = msg
  clearTimeout(notify.timer)
  if (msg) notify.timer = setTimeout(() => notify(''), 7500)
}
function signOut(msg = '') {
  generation++
  token = ''
  notify('')
  drawer(false)
  maskPassword(false)
  maxMB = undefined
  management.open = false
  sessionStorage.removeItem('xn_admin')
  document.title = '小暖 · 管理后台'
  $('#workspace').hidden = true
  $('#entry').hidden = false
  $('#login-message').textContent = msg
  $('#login').reset()
  $('dialog').close()
  $('#detail').replaceChildren()
  content.replaceChildren()
}
async function api(path, method = 'GET', body) {
  const headers = {}
  const current = token
  if (current) headers.Authorization = 'Bearer ' + current
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(body)
  }
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), body instanceof FormData ? 180000 : 20000)
  let response, data
  try {
    response = await fetch('/api/v1/admin/' + path, {
      headers,
      method,
      body,
      cache: 'no-store',
      signal: controller.signal,
    })
    data = await response.json().catch(() => null)
  } catch (e) {
    throw new Error(e.name === 'AbortError' ? '请求超时，请重试' : '连接失败，请检查网络')
  } finally {
    clearTimeout(timer)
  }
  if (current !== token) throw new Error('会话已更换')
  if (response.status === 401 && path !== 'login' && current === token) signOut('会话已过期，请重新登录')
  if (!response.ok || !data)
    throw new Error(typeof data?.detail === 'string' ? data.detail : '请求失败，请稍后重试')
  return data
}
function maskPassword(visible) {
  $('#password').type = visible ? 'text' : 'password'
  $('#reveal').replaceChildren(icon(visible ? 'blind' : 'eye'))
  $('#reveal').setAttribute('aria-label', visible ? '隐藏密码' : '显示密码')
  $('#reveal').setAttribute('aria-pressed', String(visible))
}
maskPassword(false)
$('#login').oninput = () => {
  $('#login-message').textContent = ''
}
$('#reveal').onclick = () => maskPassword($('#password').type === 'password')
$('#login').onsubmit = async (e) => {
  e.preventDefault()
  const form = e.currentTarget
  const submit = form.querySelector('.primary')
  submit.disabled = true
  try {
    const data = await api('login', 'POST', Object.fromEntries(new FormData(form)))
    token = data.token
    sessionStorage.setItem('xn_admin', token)
    maskPassword(false)
    form.reset()
    await openPage('dashboard')
    if (data.must_change_password) notify('当前使用开发默认密码，请配置 ADMIN_PASSWORD 并重启服务。')
  } catch (error) {
    $('#login-message').textContent = error.message
    $('#password').focus()
  } finally {
    submit.disabled = false
  }
}
const narrow = matchMedia('(max-width: 780px)')
const workspace = $('#workspace'),
  rail = $('#rail')
for (const brand of document.querySelectorAll('.brand')) {
  const mark = icon('mark')
  mark.setAttribute('viewBox', '10 21 76 56')
  mark.setAttribute('fill', 'currentColor')
  mark.setAttribute('stroke', 'none')
  brand.prepend(mark)
}
function drawer(open) {
  const modal = narrow.matches && open
  rail.hidden = !open
  $('#menu').hidden = open
  $('#menu').setAttribute('aria-expanded', String(open))
  $('#shade').hidden = !modal
  $('main').inert = modal
  document.body.classList.toggle('locked', modal)
  if (modal) {
    rail.setAttribute('role', 'dialog')
    rail.setAttribute('aria-modal', 'true')
  } else {
    rail.removeAttribute('role')
    rail.removeAttribute('aria-modal')
  }
}
function closeDrawer() {
  drawer(false)
  $('#menu').focus()
}
function resetDrawer() {
  drawer(!narrow.matches)
  $('#menu').replaceChildren(icon(narrow.matches ? 'menu' : 'panel'))
  $('#collapse').replaceChildren(icon(narrow.matches ? 'close' : 'panel'))
}
$('#close').append(icon('close'))
$('#menu').onclick = () => {
  drawer(true)
  $('#collapse').focus()
}
$('#collapse').onclick = $('#shade').onclick = closeDrawer
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && $('dialog').open) {
    e.preventDefault()
    $('dialog').close()
    return
  }
  if ($('#shade').hidden) return
  if (e.key === 'Escape') closeDrawer()
  if (e.key === 'Tab') {
    const first = $('#collapse'),
      last = $('#logout')
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first.focus()
    }
  }
})
narrow.addEventListener('change', resetDrawer)
resetDrawer()
const management = node('details', 'management', node('summary', '', '账号与配置'))
for (const [key, title] of Object.entries(pages)) {
  const tab = button(title, () => openPage(key))
  tab.prepend(icon(key))
  tab.dataset.page = key
  if (['users', 'config'].includes(key)) management.append(tab)
  else $('nav').append(tab)
}
$('nav').append(management)
$('#logout').prepend(icon('logout'))
$('#logout').onclick = async () => {
  $('#logout').disabled = true
  try {
    await api('logout', 'POST')
    signOut()
  } catch {
    signOut('本地已退出，未能确认服务器会话是否注销。')
  } finally {
    $('#logout').disabled = false
  }
}
$('#refresh').prepend(icon('refresh'))
$('#refresh').onclick = () => openPage(page, number, query)
$('#close').onclick = () => $('dialog').close()
$('dialog').onclose = () => {
  if ($('dialog').open) return
  $('#detail').replaceChildren()
  if (detailTrigger?.isConnected) detailTrigger.focus({ preventScroll: true })
  detailTrigger = null
}
let detailTrigger = null
const tag = (text) => node('span', 'tag', text)
function table(labels, rows, empty) {
  const body = node('tbody', '')
  for (const row of rows)
    body.append(
      node(
        'tr',
        '',
        ...row.map((value, i) => {
          const td = node('td', '', value ?? '—')
          td.dataset.label = labels[i]
          return td
        }),
      ),
    )
  if (!rows.length) {
    const cell = node('td', 'empty', empty)
    cell.colSpan = labels.length
    body.append(node('tr', '', cell))
  }
  return node(
    'div',
    'table-wrap',
    node('table', '', node('thead', '', node('tr', '', ...labels.map((l) => node('th', '', l)))), body),
  )
}
async function details(title, url, partner = '', expected, trigger) {
  const initial = generation
  const data = await api(url)
  if (initial !== generation) return
  detailTrigger = trigger
  $('dialog h2').textContent = title
  const view = $('#detail')
  view.replaceChildren()
  for (const entry of data.chunks || data.messages || []) {
    const label = entry.meta
      ? '文档块 ' + (Number(entry.meta.chunk_index) + 1)
      : [
          entry.role === 'user' ? '用户' : partner || '角色',
          entry.emotion,
          entry.created_at?.slice(11, 16),
          entry.voice_url ? '语音' : '',
        ]
          .filter(Boolean)
          .join(' · ')
    view.append(node('article', '', node('small', '', label), entry.content))
  }
  if (!view.children.length) view.textContent = '暂无内容'
  else {
    const entries = [...view.children]
    const input = node('input', '')
    input.type = 'search'
    input.placeholder = data.chunks ? '查找文档片段' : '查找对话内容'
    input.setAttribute('aria-label', input.placeholder)
    const counter = node('small', '')
    counter.setAttribute('aria-live', 'polite')
    counter.className = 'matches'
    input.oninput = () => {
      const text = input.value.trim().toLowerCase()
      let matches = 0
      for (const row of entries) {
        row.hidden = !row.textContent.toLowerCase().includes(text)
        if (!row.hidden) matches++
      }
      counter.textContent = text
        ? matches + ' / ' + entries.length
        : entries.length < expected
          ? '已加载 ' + entries.length + ' / ' + expected
          : ''
    }
    input.oninput()
    view.prepend(node('label', 'find-in-detail', icon('search'), input, counter))
  }
  $('dialog').showModal()
  view.scrollTop = 0
  $('#close').focus()
}
const portraits = { sweet: 'tianmei', pure: 'qingchun', mature: 'yujie', spicy: 'lamei' }
function face(name, file) {
  const src = file?.replace(/\.png$/, '')
  if (!Object.values(portraits).includes(src)) return node('span', 'portrait', name?.slice(0, 1) || '—')
  const img = node('img', 'portrait')
  img.src = './' + src + '.webp'
  img.alt = ''
  return img
}
function convo(c, trigger) {
  return details(
    c.title || '未命名对话',
    'conversations/' + encodeURIComponent(c.id) + '/messages',
    c.character_name,
    c.message_count,
    trigger,
  )
}
function conversations(items) {
  const list = node('div', 'records')
  const heads = node(
    'div',
    'columns',
    ...['对话标题', '角色', '消息数', '最近更新'].map((l) => node('span', '', l)),
  )
  list.append(heads)
  for (const c of items) {
    const row = button(
      node('strong', '', c.title || '未命名对话'),
      (trigger) => convo(c, trigger),
      'columns',
    )
    row.title = c.title || '未命名对话'
    const stamp = (c.updated_at || c.created_at || '').slice(0, 16).replace('T', ' ')
    row.append(
      node('span', 'character', c.character_name),
      node('span', 'quantity', c.message_count + ' 条'),
      node('time', '', stamp),
      icon('next'),
    )
    list.append(row)
  }
  if (!items.length) list.append(node('p', 'empty', query ? '未找到相关对话' : '暂无对话'))
  return list
}
function dashboard(stats, recent) {
  const metrics = node('div', 'stats')
  for (const [id, label, count] of [
    ['users', '用户', stats.user_count],
    ['conversations', '对话', stats.conversation_count],
    ['knowledge', '文档', stats.document_count],
    ['chunks', '文档块', stats.chunk_count],
  ]) {
    const item = button(node('span', '', label), () => openPage(id === 'chunks' ? 'knowledge' : id))
    item.append(node('b', '', count.toLocaleString()))
    item.dataset.metric = id
    item.title = id === 'chunks' ? '查看文档' : pages[id]
    metrics.append(item)
  }
  const all = button('全部', () => openPage('conversations'), 'link')
  all.append(icon('arrow'))
  all.setAttribute('aria-label', '全部对话')
  const list = node('section', 'recent', node('div', 'row', node('h2', '', '最近对话'), all))
  const roles = stats.roles || []
  const files = new Map(roles.map((r) => [r.name, portraits[r.id]]))
  for (const c of recent.items) {
    const time = (c.updated_at || c.created_at || '').slice(5, 16).replace('T', ' ')
    const row = button(
      face(c.character_name, c.character_avatar || files.get(c.character_name)),
      (trigger) => convo(c, trigger),
      'thread',
    )
    row.append(
      node(
        'span',
        'preview',
        node('strong', '', c.title || '未命名对话'),
        node('small', '', c.character_name + ' · ' + c.message_count + ' 条消息'),
      ),
      node('time', '', time),
      icon('next'),
    )
    list.append(row)
  }
  if (!recent.items.length) list.append(node('p', 'empty', '暂无对话'))
  const mix = node('section', 'mix', node('div', 'row', node('h2', '', '角色分布')))
  for (const r of roles) {
    const progress = node('progress', '')
    progress.max = Math.max(1, stats.conversation_count)
    progress.value = r.count
    progress.setAttribute('aria-label', r.name + '的对话占比')
    const pct = stats.conversation_count
      ? ((r.count * 100) / stats.conversation_count).toFixed(1) + '%'
      : '—'
    mix.append(
      node(
        'div',
        'role-count',
        node(
          'div',
          'row',
          node('strong', '', r.name),
          node('span', '', r.count.toLocaleString()),
          node('small', '', pct),
        ),
        progress,
      ),
    )
  }
  if (!roles.length) mix.append(node('p', 'empty', '暂无角色'))
  content.replaceChildren(metrics, node('div', 'insights', list, mix))
}
function pager(total) {
  const last = Math.max(1, Math.ceil(total / 10))
  if (last <= 1) return document.createDocumentFragment()
  const prev = button('上一页', () => openPage(page, number - 1, query))
  const next = button('下一页', () => openPage(page, number + 1, query))
  prev.disabled = number <= 1
  next.disabled = number >= last
  return node(
    'div',
    'pager',
    node('span', '', total + ' 条 · ' + number + ' / ' + last + ' 页'),
    prev,
    next,
  )
}
function search(placeholder) {
  const input = node('input', '')
  input.type = 'text'
  input.inputMode = 'search'
  input.placeholder = placeholder
  input.maxLength = 100
  input.value = query
  input.setAttribute('aria-label', placeholder)
  const form = node(
    'form',
    'search',
    node('label', 'search-field', icon('search'), input),
    node('button', '', '搜索'),
  )
  const clear = button(
    icon('close'),
    () => {
      if (query) return openPage(page)
      input.value = ''
      input.oninput()
      input.focus()
    },
    'clear',
  )
  clear.setAttribute('aria-label', '清除搜索')
  clear.title = '清除搜索'
  input.oninput = () => {
    clear.hidden = !query && !input.value
  }
  input.oninput()
  input.after(clear)
  form.setAttribute('role', 'search')
  form.setAttribute('aria-label', placeholder)
  form.onsubmit = (e) => {
    e.preventDefault()
    openPage(page, 1, input.value.trim())
  }
  return form
}
function uploader() {
  const input = node('input', '')
  input.type = 'file'
  input.multiple = true
  input.hidden = true
  input.accept = '.pdf,.doc,.docx,.txt,.md,.markdown'
  const action = button('上传文档', () => input.click(), 'primary')
  action.prepend(icon('upload'))
  const description = 'PDF、Word、TXT、Markdown' + (maxMB ? ' · 每份 ≤ ' + maxMB + ' MB' : '')
  const zone = node('section', 'upload', input, action)
  action.title = description
  zone.setAttribute('aria-label', description)
  async function upload(files) {
    if (action.disabled || !files.length) return
    action.disabled = true
    const current = generation
    const errors = []
    let success = 0
    for (const file of files) {
      if (generation !== current) return
      notify('正在上传 ' + file.name)
      const form = new FormData()
      form.append('file', file)
      try {
        if (!input.accept.split(',').some((ext) => file.name.toLowerCase().endsWith(ext)))
          throw new Error('不支持此格式')
        if (maxMB && file.size > maxMB * 1024 * 1024) throw new Error('文件超过限制')
        await api('documents/upload', 'POST', form)
        success++
      } catch (error) {
        errors.push(file.name + ' · ' + error.message)
      }
    }
    if (generation !== current) return
    await openPage('knowledge')
    if (generation === current + 1)
      notify(
        ['已上传 ' + success + ' 个文档', ...errors, $('#notice').textContent]
          .filter(Boolean)
          .join('　'),
      )
  }
  input.onchange = () => upload(Array.from(input.files))
  const drop = content
  drop.ondragover = (e) => {
    e.preventDefault()
    zone.classList.add('drag')
  }
  drop.ondragleave = () => zone.classList.remove('drag')
  drop.ondrop = (e) => {
    e.preventDefault()
    zone.classList.remove('drag')
    upload(Array.from(e.dataTransfer.files))
  }
  return zone
}
function listing(items) {
  if (page === 'conversations') return conversations(items)
  if (page === 'users')
    return table(
      ['昵称', '状态', '注册时间', '操作'],
      items.map((u) => [
        u.nickname,
        tag(u.is_active ? '正常' : '已停用'),
        u.created_at?.slice(0, 10),
        button(u.is_active ? '停用' : '启用', async () => {
          if (!confirm((u.is_active ? '停用' : '启用') + '账号「' + u.nickname + '」？')) return
          const revision = generation
          await api('users/' + encodeURIComponent(u.id), 'PUT', { is_active: !u.is_active })
          if (revision === generation) await openPage(page, number, query)
        }),
      ]),
      query ? '未找到相关用户' : '暂无用户',
    )
  return table(
    ['文档名称', '格式', '文档块', '操作'],
    items.map((d) => [
      d.file_name,
      tag(d.file_type.toUpperCase()),
      d.chunk_count + ' 块',
      node(
        'div',
        'actions',
        button('查看分块', (trigger) =>
          details(
            d.file_name,
            'documents/' + encodeURIComponent(d.document_id) + '/chunks',
            '',
            d.chunk_count,
            trigger,
          ),
        ),
        button(
          '移除',
          async () => {
            if (!confirm('确认从向量库移除「' + d.file_name + '」的索引？')) return
            const revision = generation
            await api('documents/' + encodeURIComponent(d.document_id), 'DELETE')
            if (revision === generation) await openPage(page, number, query)
          },
          'danger',
        ),
      ),
    ]),
    query ? '未找到相关文档' : '暂无文档',
  )
}
function config(data) {
  const labels = {
    llm_model: '对话模型',
    embedding_model: '向量模型',
    tts_model: '语音模型',
    tts_voice: '音色',
    max_upload_size_mb: '上传上限 (MB)',
    chunk_size: '分块长度',
    chunk_overlap: '重叠长度',
    retrieve_top_k: '召回数量',
    temperature: '采样温度',
  }
  const view = node('div', 'settings')
  for (const c of data.configs) {
    const label = labels[c.key] || c.key
    const field = node('input', '')
    field.value = c.value
    field.setAttribute('aria-label', label)
    const submit = node('button', '', '保存')
    const form = node('form', 'setting', node('label', '', label, field), submit)
    const update = () => {
      submit.disabled = c.value === field.value
    }
    field.oninput = update
    update()
    form.onsubmit = async (e) => {
      e.preventDefault()
      if (submit.disabled) return
      submit.disabled = field.disabled = true
      const rev = generation
      try {
        await api('config/' + encodeURIComponent(c.key), 'PUT', { value: field.value })
        c.value = field.value
        if (rev === generation) notify('已保存到配置表。运行中的服务可能仍使用环境变量。')
      } catch (error) {
        if (rev === generation) notify(error.message)
      } finally {
        field.disabled = false
        update()
        if (rev === generation) field.focus()
      }
    }
    view.append(form)
  }
  if (!data.configs.length) view.append(node('p', 'empty', '暂无配置'))
  return view
}
async function openPage(key, n = 1, q = '') {
  const current = ++generation
  if (workspace.hidden) resetDrawer()
  if (narrow.matches) drawer(false)
  page = key
  number = n
  query = q
  $('#entry').hidden = true
  $('#workspace').hidden = false
  $('#title').textContent = pages[key]
  document.title = pages[key] + ' · 小暖'
  if (['users', 'config'].includes(key)) management.open = true
  $('dialog').close()
  content.ondragover = content.ondragleave = content.ondrop = null
  window.scrollTo(0, 0)
  $('#title').focus({ preventScroll: true })
  for (const tab of document.querySelectorAll('nav [data-page]')) {
    const active = key === tab.dataset.page
    tab.classList.toggle('selected', active)
    if (active) tab.setAttribute('aria-current', 'page')
    else tab.removeAttribute('aria-current')
  }
  content.replaceChildren()
  content.setAttribute('aria-busy', 'true')
  notify('')
  const indicator = setTimeout(() => {
    if (current === generation) notify('正在加载…')
  }, 420)
  try {
    if (key === 'dashboard') {
      const [stats, recent] = await Promise.all([api('dashboard'), api('conversations?page_size=5')])
      if (current !== generation) return
      maxMB = stats.max_upload_size_mb
      dashboard(stats, recent)
    } else if (key === 'config') {
      const data = await api('config')
      if (current !== generation) return
      content.append(config(data))
    } else {
      const url = key === 'knowledge' ? 'documents' : key
      const data = await api(url + '?' + new URLSearchParams({ page: n, page_size: 10, q }))
      if (current !== generation) return
      if (n > 1 && !data.items.length)
        return openPage(key, Math.max(1, Math.min(n - 1, Math.ceil(data.total / 10))), q)
      const hint = { knowledge: '搜索文件名', users: '搜索昵称', conversations: '搜索对话标题' }
      const toolbar = node('div', 'toolbar', search(hint[key]))
      if (key === 'knowledge') {
        const upload = uploader()
        toolbar.append(upload)
        content.append(toolbar, node('small', 'formats', upload.getAttribute('aria-label')))
      } else content.append(toolbar)
      content.append(listing(data.items), pager(data.total))
    }
    notify('')
  } catch (error) {
    if (current === generation) {
      notify('')
      content.append(
        node(
          'div',
          'retry',
          node('p', '', error.message),
          button('重新加载', () => openPage(key, n, q)),
        ),
      )
    }
  } finally {
    clearTimeout(indicator)
    if (current === generation) content.removeAttribute('aria-busy')
  }
}
if (token) openPage('dashboard')
