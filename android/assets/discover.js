'use strict'

// Stable identifiers keep existing bookmarks valid across the visual redesign.
const cards = [
  {
    id: 'sea',
    tag: '日常',
    title: '坐船去另一座城',
    role: 'sweet',
    msg: '如果只带一个背包，在海边住两天，你会怎么安排？',
    reply: '第一天坐最早的船上岛，住在码头附近。第二天租辆自行车，沿海岸骑到灯塔再回来。',
  },
  {
    id: 'film',
    tag: '灵感',
    title: '最后一张胶片',
    role: 'pure',
    msg: '相机里还剩最后一张胶片，你会拍什么？',
    reply: '拍散场后的电影院。灯刚亮，银幕是白的，最后几个人还没走。',
  },
  {
    id: 'rain',
    tag: '心情',
    title: '下雨天，取消约会',
    role: 'sweet',
    msg: '今天有点累，临时取消了晚上的约会。又觉得有点对不起朋友。',
    reply: '对方已经出门了吗？如果还没出发，直接约个具体的时间补上，可能比解释半天更有用。',
  },
  {
    id: 'ride',
    tag: '计划',
    title: '周末骑行路线',
    role: 'spicy',
    msg: '周末有半天时间，想骑车出城，怎么选路线？',
    reply: '我会挑一条沿河的路，返程能接上地铁。你打算骑多远？',
  },
  {
    id: 'library',
    tag: '灵感',
    title: '如果开一家书店',
    role: 'pure',
    msg: '开一家独立书店，进门第一排你会放什么书？',
    reply: '我会摆一本本地老地图集，旁边放几本写这座城的小说。让人出门就能去找书里的街道。',
  },
  {
    id: 'moon',
    tag: '心情',
    title: '深夜还在想工作',
    role: 'mature',
    msg: '明天的事一直在脑子里转，怎么能暂时不想它？',
    reply: '先把最怕忘的一件事写下来，给它定个明天再看的时间。现在反复想到的是什么？',
  },
  {
    id: 'hike',
    tag: '计划',
    title: '第一次过夜徒步',
    role: 'mature',
    msg: '第一次安排两天一夜的徒步，第一步该做什么？',
    reply: '先确认同行者的经验和体能，再按最慢的人的节奏挑路线。你们以前最长走过多久？',
  },
  {
    id: 'petals',
    tag: '日常',
    title: '春天的第一张照片',
    role: 'pure',
    msg: '每年都拍花，今年想换个拍法，有什么点子？',
    reply: '只拍花影。找一面有纹理的墙，等风把几枝影子吹到一起。',
  },
  {
    id: 'bread',
    tag: '日常',
    title: '早餐和咖啡',
    role: 'spicy',
    msg: '早上只有十分钟，除了咖啡还能准备点什么？',
    reply: '把可颂切开，平底锅烤一下，夹一片芝士和煎蛋。咖啡冲好差不多就能吃。',
  },
]
const tabs = [
  ['inbox', '对话', 'chat'],
  ['home', '话题', 'compass'],
  ['profile', '我的', 'user'],
]
const blankBrowse = () => ({
  tab: 'inbox',
  tag: '全部',
  query: '',
  saved: new Set(),
  scroll: 0,
  detail: null,
  from: 'home',
  layout: null,
  filter: '',
  searching: false,
  topicsSearch: false,
  summaries: [],
  inboxError: false,
})
let browse = blankBrowse()
const storageKey = () => 'topics.v1:' + base + ':' + who
const byId = (id) => roster.find((r) => r.id === id)
function startBrowse() {
  browse = blankBrowse()
  if (preview) return inbox()
  try {
    const ids = JSON.parse(localStorage.getItem(storageKey()) || '[]')
    if (Array.isArray(ids)) browse.saved = new Set(ids.filter((id) => cards.some((c) => c.id === id)))
  } catch {
    toast('收藏读取失败')
  }
  loadInbox()
}
async function loadInbox() {
  const ctx = browse
  show('loading', '<div class="empty" role="status">读取对话…</div>')
  try {
    const data = await api('inbox')
    if (ctx !== browse) return
    ctx.summaries = data.filter((t) => byId(t.role))
    ctx.inboxError = false
  } catch (e) {
    if (ctx !== browse) return
    // Earlier deployments have per-character history and no inbox endpoint.
    ctx.inboxError = e.status !== 404
  }
  inbox()
}
function shell(tab, title, actions, body) {
  browse.tab = tab
  show(
    tab,
    `<header class="headline"><h1>${title}</h1><div class="row">${actions}</div></header>
    ${body}<nav class="dock" aria-label="主导航">${tabs.map(([id, name, glyph]) => `<button data-tab="${id}" ${tab === id ? 'aria-current="page"' : ''}>${icon(glyph)}<span>${name}</span></button>`).join('')}</nav>`,
  )
  for (const btn of main.querySelectorAll('[data-tab]')) btn.onclick = () => openTab(btn.dataset.tab)
}
function openTab(tab) {
  browse.detail = null
  browse.scroll = 0
  if (tab === 'favorites') return favorites()
  if (tab === 'profile') return profile()
  if (tab === 'home') return home()
  inbox()
}
function returnToFeed() {
  const y = browse.scroll
  openTab(browse.tab)
  window.scrollTo(0, y)
}
const niceTime = (value) => {
  if (!value) return ''
  const date = new Date(typeof value === 'string' ? value.replace(' ', 'T') : value)
  if (Number.isNaN(date.getTime())) return ''
  return date.toDateString() === new Date().toDateString()
    ? date.toTimeString().slice(0, 5)
    : `${date.getMonth() + 1}/${date.getDate()}`
}
function localStamp(row) {
  if (!row.time) return (row.created_at || '').slice(0, 16).replace('T', ' ')
  const t = new Date(row.time)
  if (Number.isNaN(t.getTime())) return ''
  const two = (n) => String(n).padStart(2, '0')
  return `${t.getFullYear()}-${two(t.getMonth() + 1)}-${two(t.getDate())} ${two(t.getHours())}:${two(t.getMinutes())}`
}
const summary = (id) => browse.summaries.find((t) => t.role === id)
function latest(r) {
  const s = sessions.get(r.id)
  if (s?.draft) return { text: '草稿 · ' + s.draft, time: s.edited || s.visited, draft: true }
  const last = s?.turns[s.turns.length - 1]
  if (last) return { text: last.content, time: s.edited || last.time }
  const t = summary(r.id)
  if (t) return { text: t.preview, time: t.time }
  return { text: r.style }
}
function searchField(id, placeholder, value = '') {
  return `<label class="search">${icon('search')}<input type="search" id="${id}" aria-label="${placeholder}" placeholder="${placeholder}" value="${esc(value)}"></label>`
}
function inbox() {
  const hasChat = (r) => summary(r.id) || sessions.get(r.id)?.draft || sessions.get(r.id)?.turns.length
  const populated = roster.some(hasChat)
  const gallery = !browse.searching && (browse.layout || (!populated ? 'gallery' : 'list')) === 'gallery'
  shell(
    'inbox',
    '对话',
    buttonIcon(
      'lookup',
      browse.searching ? '关闭搜索' : '搜索对话',
      browse.searching ? 'close' : 'search',
    ) +
      (browse.searching
        ? ''
        : buttonIcon('layout', gallery ? '列表视图' : '照片视图', gallery ? 'rows' : 'grid')),
    `${browse.searching ? searchField('inboxQuery', '搜索角色或消息摘要', browse.filter) : ''}
    ${browse.inboxError ? '<div class="failure row">最近对话未加载<button id="retryInbox">重试</button></div>' : ''}
    <section class="${gallery ? 'gallery' : 'contacts'}" aria-label="角色"></section>`,
  )
  $('#lookup').onclick = () => {
    browse.searching = !browse.searching
    browse.filter = ''
    inbox()
    $('#inboxQuery')?.focus()
  }
  if ($('#retryInbox')) $('#retryInbox').onclick = loadInbox
  if ($('#layout'))
    $('#layout').onclick = () => {
      browse.layout = gallery ? 'list' : 'gallery'
      inbox()
    }
  const list = [...roster]
  if (!gallery)
    list.sort((a, b) => {
      function rank(r) {
        const s = sessions.get(r.id)
        if (s?.edited) return s.edited
        const index = browse.summaries.findIndex((t) => t.role === r.id)
        return index < 0 ? 0 : roster.length - index
      }
      return rank(b) - rank(a)
    })
  function render() {
    const q = browse.filter.trim().toLowerCase()
    const split = populated && !gallery && !browse.searching
    const group = split ? list.filter(hasChat) : list
    $('section').innerHTML =
      group
        .filter((r) => [r.name, r.style, latest(r).text].some((t) => t?.toLowerCase().includes(q)))
        .map((r) => {
          const note = latest(r)
          return `<button data-cid="${r.id}" data-person="${r.id}">${photo(r)}
      <span class="caption"><b>${r.name}</b><small class="${note.draft ? 'draft' : ''}">${esc(gallery ? r.style : note.text)}</small></span>
      ${gallery ? icon('turn') : note.time ? `<time>${niceTime(note.time)}</time>` : icon('next')}</button>`
        })
        .join('') || '<div class="empty" role="status">没有匹配的对话</div>'
    const rest = split ? roster.filter((r) => !hasChat(r)) : []
    if (rest.length) {
      const more = document.createElement('div')
      more.className = 'starters'
      more.innerHTML = `<h2>新对话</h2><div>${rest.map((r) => `<button data-cid="${r.id}" data-person="${r.id}">${photo(r)}${r.name}</button>`).join('')}</div>`
      $('section').after(more)
    }
    for (const b of main.querySelectorAll('[data-cid]')) b.onclick = () => openPartner(b.dataset.cid)
  }
  if ($('#inboxQuery'))
    $('#inboxQuery').oninput = (e) => {
      browse.filter = e.target.value
      render()
    }
  render()
}
function openPartner(id, card = null, manage = false) {
  const y = window.scrollY
  run(async () => {
    const recent = summary(id)
    const restore = !manage && recent && !sessions.get(id)?.opened
    const [status, turns] = await Promise.all([
      api(id + '/memory-status'),
      restore ? api(id + '/history/' + encodeURIComponent(recent.cid)) : null,
    ])
    setStatus(id, status)
    role = id
    if (!sessions.has(id)) sessions.set(id, fresh())
    if (!card) browse.scroll = y
    if (manage) return memory()
    const s = current()
    if (restore) {
      s.cid = recent.cid
      s.turns = turns
    }
    s.opened = true
    s.visited = Date.now()
    if (card) {
      if (preview) return playExample({ ...card, facts: {} })
      if (!s.draft.endsWith(card.msg)) {
        const next = s.draft ? s.draft + '\n' + card.msg : card.msg
        if (next.length > 2000) return toast('草稿已满')
        s.draft = next
        s.edited = Date.now()
      }
    }
    chat()
  })
}
function saveButton(c) {
  const saved = browse.saved.has(c.id)
  return `<button class="pin" data-save="${c.id}" aria-pressed="${saved}" aria-label="${saved ? '取消收藏' : '收藏'}${c.title}">${icon('bookmark')}</button>`
}
function wireSaves() {
  for (const b of main.querySelectorAll('[data-save]'))
    b.onclick = () => {
      const id = b.dataset.save
      const next = new Set(browse.saved)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      if (!preview)
        try {
          localStorage.setItem(storageKey(), JSON.stringify([...next]))
        } catch {
          return toast('本机空间不足，收藏未更新')
        }
      browse.saved = next
      if (page === 'favorites') return renderPins()
      b.setAttribute('aria-pressed', String(next.has(id)))
      b.setAttribute(
        'aria-label',
        (next.has(id) ? '取消收藏' : '收藏') + cards.find((c) => c.id === id).title,
      )
    }
}
function home() {
  shell(
    'home',
    '话题',
    buttonIcon(
      'filter',
      browse.topicsSearch ? '关闭搜索' : '搜索话题',
      browse.topicsSearch ? 'close' : 'search',
    ) + buttonIcon('saves', '收藏', 'bookmark'),
    `${browse.topicsSearch ? searchField('topicQuery', '搜索话题或角色', browse.query) : ''}
     <div class="filters">${['全部', '日常', '灵感', '心情', '计划'].map((t) => `<button data-tag="${t}" aria-pressed="${browse.tag === t}">${t}</button>`).join('')}</div><section id="pins"></section>`,
  )
  $('#filter').onclick = () => {
    browse.query = ''
    browse.topicsSearch = !browse.topicsSearch
    home()
    $('#topicQuery')?.focus()
  }
  $('#saves').onclick = () => {
    browse.from = 'home'
    browse.originY = window.scrollY
    openTab('favorites')
  }
  for (const b of main.querySelectorAll('[data-tag]'))
    b.onclick = () => {
      browse.tag = b.dataset.tag
      for (const item of main.querySelectorAll('[data-tag]'))
        item.setAttribute('aria-pressed', String(item === b))
      renderPins()
    }
  if ($('#topicQuery'))
    $('#topicQuery').oninput = (e) => {
      browse.query = e.target.value
      renderPins()
    }
  renderPins()
}
function favorites() {
  browse.tab = 'favorites'
  show(
    'favorites',
    `<header>${back}<h2>收藏</h2><span class="space"></span></header><section id="pins"></section>`,
  )
  $('#back').onclick = () => {
    openTab(browse.from)
    window.scrollTo(0, browse.originY || 0)
  }
  renderPins()
}
function bindOpen() {
  for (const b of main.querySelectorAll('[data-open]'))
    b.onclick = () => {
      browse.scroll = window.scrollY
      detail(cards.find((c) => c.id === b.dataset.open))
    }
}
function renderPins() {
  const fav = page === 'favorites',
    q = browse.query.trim().toLowerCase()
  const items = fav
    ? [...browse.saved].reverse().map((id) => cards.find((c) => c.id === id))
    : cards.filter(
        (c) =>
          (browse.tag === '全部' || c.tag === browse.tag) &&
          [c.title, c.msg, c.tag, byId(c.role).name].some((t) => t.toLowerCase().includes(q)),
      )
  $('#pins').innerHTML =
    items
      .map(
        (c, i) => `<article class="post ${!i && !fav ? 'lead' : ''}">
    <button class="tile" data-open="${c.id}"><img src="${c.id}.webp" alt=""><span><b>${c.title}</b><small>${c.tag} · ${byId(c.role).name}</small></span></button>${saveButton(c)}</article>`,
      )
      .join('') ||
    `<div class="empty">${icon(fav ? 'bookmark' : 'search')}<b>${fav ? '暂无收藏' : '没有匹配的话题'}</b><button id="clear">${fav ? '浏览话题' : '清除筛选'}</button></div>`
  if ($('#clear'))
    $('#clear').onclick = () => {
      browse.query = ''
      browse.tag = '全部'
      browse.topicsSearch = false
      openTab('home')
    }
  bindOpen()
  wireSaves()
}
function detail(card) {
  let selected = browse.detail === card && role ? role : card.role
  browse.detail = card
  show(
    'detail',
    `<header>${back}<h2>${card.tag}</h2>${saveButton(card)}</header>
   <img class="scene" src="${card.id}.webp" alt=""><div class="detail-body">
   <h1>${card.title}</h1><p>${card.msg}</p>
   <div class="portraits">${roster.map((r) => `<button data-pick="${r.id}" aria-pressed="${selected === r.id}">${photo(r)}<span>${r.name}</span></button>`).join('')}</div>
   <button id="begin" class="primary"></button></div>`,
  )
  $('#back').onclick = returnToFeed
  wireSaves()
  const update = () => {
    $('#begin').innerHTML = (preview ? '预览对话' : '加入草稿') + icon('arrow')
  }
  for (const b of main.querySelectorAll('[data-pick]'))
    b.onclick = () => {
      selected = b.dataset.pick
      for (const other of main.querySelectorAll('[data-pick]'))
        other.setAttribute('aria-pressed', String(other === b))
      update()
    }
  $('#begin').onclick = () => openPartner(selected, card)
  update()
}
function profile() {
  shell(
    'profile',
    '我的',
    '',
    `<section class="account"><span class="avatar">${icon('user')}</span><div><h2>${esc(who)}</h2><small>${preview ? '离线体验' : esc(new URL(base).host)}</small></div></section>
    <section class="preferences"><h2>角色记忆</h2>
    ${roster.map((r) => `<button data-person="${r.id}">${photo(r)}${r.name}<small>${paused.has(r.id) ? '已暂停' : ''}</small>${icon('next')}</button>`).join('')}</section>
    <section class="preferences">
    <button id="myPins">${icon('bookmark')}收藏<small>${browse.saved.size}</small>${icon('next')}</button>
    <button id="theme">${icon('theme')}外观<small>${themeName()}</small>${icon('next')}</button></section>
    <button id="exit">${icon('exit')}${preview ? '退出体验' : '退出登录'}</button>`,
  )
  for (const b of main.querySelectorAll('[data-person]'))
    b.onclick = () => openPartner(b.dataset.person, null, true)
  $('#myPins').onclick = () => {
    browse.from = 'profile'
    browse.originY = window.scrollY
    openTab('favorites')
  }
  $('#theme').onclick = chooseTheme
  $('#exit').onclick = () => {
    const important = preview || Array.from(sessions.values()).some((s) => s.draft)
    if (!important) return logout()
    panel(
      preview ? '退出体验？' : '退出登录？',
      `<p>${preview ? '本次体验的聊天、记忆和收藏将清空。' : '未发送的草稿将清空。'}</p><button class="primary" id="confirmExit">确认退出</button>`,
    )
    $('#confirmExit').onclick = () => {
      closePanel()
      logout()
    }
  }
}
function backFromChat() {
  const s = current()
  // Preserve a new or edited draft in the thread where the user typed it.
  if (s?.previous && (!s.draft || s.draft === s.previous.draft)) {
    sessions.set(role, { ...s.previous, draft: s.draft })
  }
  if (browse.detail) detail(browse.detail)
  else returnToFeed()
}
