'use strict'
// 24 px grid. Keep navigation, message actions and the native icon on one scale.
const paths = {
  back: 'M20 12H4m7-7-7 7 7 7',
  next: 'm9 5 7 7-7 7',
  arrow: 'M4 12h16m-7-7 7 7-7 7',
  turn: 'M5 19 19 5M6 5h13v13',
  exit: 'M10 4H4v16h6M9 12h12m-5-5 5 5-5 5',
  book: 'M4 18V5q0-2 2-2h13v18H6a2.5 2.5 0 0 1 0-5h13M9 3v13m5-13v6l2-1 2 1',
  plus: 'M12 5v14M5 12h14',
  history: 'M3 4v5h5M3.2 9A9 9 0 1 1 4 16m8-9v5l3 2',
  send: 'M12 20V4m-7 7 7-7 7 7',
  user: 'M20 21v-2a6 6 0 0 0-6-6h-4a6 6 0 0 0-6 6v2M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
  chat: 'M21 11.5c0 5.2-4 9-9 9-1.6 0-2.6-.2-4-.9L3.5 21l1.3-4.4C.2 11 4.5 3 12 3c5.2 0 9 3.4 9 8.5ZM8 12h.2m3.7 0h.2m3.7 0h.2',
  check: 'M4 12l5 5L20 6',
  edit: 'M4 20l4.5-.9L20 7.6 16.4 4 5 15.5 4 20Zm10-13 3 3',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6',
  close: 'M6 6l12 12M6 18 18 6',
  compass: 'M21.4 12A9.4 9.4 0 1 1 2.6 12a9.4 9.4 0 1 1 18.8 0ZM16.5 7.5l-2.7 6.3-6.3 2.7 2.7-6.3Z',
  bookmark: 'M5 5q0-2 2-2h10q2 0 2 2v16l-7-4.5L5 21Z',
  dots: 'M5 12h.01M12 12h.01M19 12h.01',
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  rows: 'M4 5h16M4 12h16M4 19h16',
  eye: 'M2 12Q12-3 22 12 12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
  blind: 'M3 3l18 18M6 6Q4 8 2 12q6 9 14 6M9 5q7-2 13 7l-3 4M10 10a3 3 0 0 0 4 4',
  theme: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 3v18',
  remove: 'M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3M10 10v7M14 10v7',
  down: 'M5 9l7 7 7-7',
  pause: 'M8 5v14M16 5v14',
  resume: 'M6 4v16l13-8Z',
}
function icon(name) {
  return `<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="${name === 'dots' ? 3.4 : 1.8}" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`
}
const mark =
  '<svg viewBox="10 21 76 56" aria-hidden="true" fill="currentColor"><path d="M14 47Q31 36 43 46Q59 26 82 26Q62 32 46 58Q34 43 14 47ZM18 64Q28 56 37 62Q43 56 55 54Q44 59 38 70Q29 62 18 64Z"/></svg>'
