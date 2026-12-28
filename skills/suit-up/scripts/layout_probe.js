/**
 * Reads the open page for check_layout.py: where its cards are, and the text, controls and width that
 * trip people up on a phone. Browser code: it changes nothing. Open collapsed sections first (walk.cjs
 * does): text inside a closed one is not laid out, so it cannot be measured.
 *
 * Run the file's text followed by a call, in any tool that evaluates JavaScript in a page:
 *   page.evaluate(`${source}; probeLayout({ label: "/fees" })`)
 *
 * options: label (what to call this view), root (the content area for cards, default "main"), card (a
 * selector for the project's cards; without it, anything with a border on four sides and rounded
 * corners). Text, controls and width are read from the whole page, within loose bounds; check_layout.py
 * decides what is too small.
 */
function probeLayout({ label = location.pathname, root = 'main', card = '' } = {}) {
  const main = document.querySelector(root) || document.body
  const round = (r) => ({ l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top + scrollY), b: Math.round(r.bottom + scrollY) })
  const style = (el) => getComputedStyle(el)
  const seen = (el) => {
    const r = el.getBoundingClientRect()
    return r.width > 40 && r.height > 20 && style(el).visibility !== 'hidden'
  }
  const boxed = (el) => {
    if (card) return el.matches(card)
    const s = style(el)
    return ['Top', 'Right', 'Bottom', 'Left'].every((side) => parseFloat(s[`border${side}Width`]) >= 1) && parseFloat(s.borderTopLeftRadius) >= 6 && el.getBoundingClientRect().height > 56
  }
  const cards = [...main.querySelectorAll('*')].filter((el) => boxed(el) && seen(el))
  const top = cards.filter((el) => !cards.some((other) => other !== el && other.contains(el)))

  const boxes = top.map((el) => {
    const box = round(el.getBoundingClientRect())
    // Only the part that shows, when the card sits in something that scrolls.
    for (let up = el.parentElement; up && up !== main; up = up.parentElement) {
      if (style(up).overflowY === 'visible') continue
      const r = round(up.getBoundingClientRect())
      box.t = Math.max(box.t, r.t)
      box.b = Math.min(box.b, r.b)
    }
    const drawn = []
    let scrolls = false
    let spill = 0
    for (const child of el.querySelectorAll('*')) {
      const r = round(child.getBoundingClientRect())
      if (r.r - r.l < 2 || r.b - r.t < 4) continue
      const s = style(child)
      if (/auto|scroll/.test(s.overflowY) && r.b > box.b - 8 && r.b - r.t > 160) scrolls = true
      const words = [...child.childNodes].some((node) => node.nodeType === 3 && node.data.trim())
      if (words || /^(img|svg|canvas|video|input|textarea|select|button)$/i.test(child.tagName) || s.backgroundColor !== 'rgba(0, 0, 0, 0)') {
        drawn.push(r)
      }
      if (/^(svg|canvas|table|img)$/i.test(child.tagName) && style(el).overflowX === 'visible') {
        let held = false
        for (let up = child.parentElement; up && up !== el; up = up.parentElement) held ||= style(up).overflowX !== 'visible'
        if (!held) spill = Math.max(spill, r.r - box.r, box.l - r.l)
      }
    }
    // How far down the content goes, and whether it is centred: as much space above it as below.
    let last = box.t
    let above = 0
    for (const r of drawn.sort((a, b) => a.t - b.t)) {
      above = Math.max(above, r.t - last)
      last = Math.max(last, r.b)
    }
    const below = box.b - last
    const centred = below > 0 && Math.abs(above - below) <= Math.max(24, below * 0.3)
    const heading = el.querySelector('h1,h2,h3,h4,h5,h6,legend,p,span')
    const name = (heading?.textContent || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40)
    return { ...box, name, last, centred, scrolls, spill }
  })

  // Headings, controls and tables that stand outside a card: a gap that holds one is not empty.
  const marks = [...main.querySelectorAll('h1,h2,h3,h4,p,button,input,select,table,[role=tablist]')]
    .filter((el) => seen(el) && !top.some((box) => box.contains(el)))
    .map((el) => round(el.getBoundingClientRect()))

  // Seen by a person: rendered, not transparent, and not clipped to a pixel like a screen-reader label.
  // A box squeezed to 0 px wide still shows its text, which spills out of it.
  const visible = (el) => {
    if (el.checkVisibility && !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false
    const r = el.getBoundingClientRect()
    const s = style(el)
    if (s.visibility === 'hidden' || (r.width < 2 && r.height < 2)) return false
    return s.overflow === 'visible' || (r.width >= 2 && r.height >= 2)
  }
  const clean = (text) => (text || '').replace(/\s+/g, ' ').trim()
  const own = (el) => clean([...el.childNodes].filter((node) => node.nodeType === 3).map((node) => node.data).join(' '))
  const what = (el) => {
    const type = el.getAttribute('type')
    const role = el.getAttribute('role')
    return el.tagName.toLowerCase() + (type ? `[${type}]` : '') + (role ? `[role=${role}]` : '') + (el.classList[0] ? `.${el.classList[0]}` : '')
  }

  // Text: under 14 px, or 20+ characters in a box under 160 px wide, with how many lines it takes.
  const texts = []
  for (const el of document.body.querySelectorAll('*')) {
    if (el.closest('svg,canvas,script,style,noscript,template,textarea,sup,sub')) continue
    const words = own(el)
    if (!words || !visible(el)) continue
    const r = el.getBoundingClientRect()
    const px = parseFloat(style(el).fontSize)
    if (px >= 14 && (words.length < 20 || r.width >= 160)) continue
    const tops = new Set()
    for (const node of el.childNodes) {
      if (node.nodeType !== 3 || !node.data.trim()) continue
      const range = document.createRange()
      range.selectNodeContents(node)
      for (const line of range.getClientRects()) if (line.width > 0) tops.add(Math.round(line.top))
    }
    texts.push({ name: words.slice(0, 40), chars: words.length, w: Math.round(r.width), h: Math.round(r.height), lines: tops.size, px: Math.round(px * 10) / 10 })
  }

  // The name a screen reader announces, read the way browsers build it from labels, alt text and content.
  const spoken = (node) => {
    if (node.nodeType === 3) return node.data
    if (node.nodeType !== 1 || node.getAttribute('aria-hidden') === 'true') return ''
    const s = style(node)
    if (s.display === 'none' || s.visibility === 'hidden') return ''
    if (clean(node.getAttribute('aria-label'))) return ` ${node.getAttribute('aria-label')} `
    if (node.matches('img')) return ` ${node.getAttribute('alt') || ''} `
    if (node.matches('svg')) return ` ${node.querySelector('title')?.textContent || ''} `
    if (node.matches('input,select,textarea')) return ''
    return [...node.childNodes].map(spoken).join(' ')
  }
  const nameOf = (el) => {
    const by = (el.getAttribute('aria-labelledby') || '').split(/\s+/).map((id) => id && document.getElementById(id)).filter(Boolean)
    const given = clean(by.map((one) => one.textContent).join(' ')) || clean(el.getAttribute('aria-label'))
    if (given) return given
    if (el.matches('input,select,textarea')) {
      const type = (el.getAttribute('type') || '').toLowerCase()
      if (['submit', 'reset', 'button'].includes(type)) return clean(el.value) || (type === 'button' ? '' : type)
      if (type === 'image') return clean(el.getAttribute('alt'))
      return clean([...(el.labels || [])].map(spoken).join(' ')) || clean(el.title) || clean(el.placeholder)
    }
    return clean(spoken(el)) || clean(el.title)
  }

  // Controls: those with no name, and those under 48 px on a side. A checkbox or radio is as big as it and
  // its labels together; a link inside a sentence is not a target of its own.
  const CONTROLS = 'a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[role=link],[role=checkbox],[role=radio],[role=switch],[role=tab],[role=menuitem],[role=option],[role=combobox],[role=slider]'
  const controls = []
  for (const el of document.body.querySelectorAll(CONTROLS)) {
    if (el.closest('[aria-hidden="true"],[inert]') || el.parentElement.closest(CONTROLS)) continue
    const labels = el.matches('input[type=checkbox],input[type=radio]') ? [...(el.labels || [])].filter(visible) : []
    if (!labels.length && !visible(el)) continue
    if (el.matches('a') && style(el).display === 'inline' && clean(el.parentElement.textContent).length > clean(el.textContent).length) continue
    const parts = [el, ...labels].filter(visible).map((one) => one.getBoundingClientRect())
    const w = Math.round(Math.max(...parts.map((r) => r.right)) - Math.min(...parts.map((r) => r.left)))
    const h = Math.round(Math.max(...parts.map((r) => r.bottom)) - Math.min(...parts.map((r) => r.top)))
    const name = nameOf(el)
    if (name && Math.min(w, h) >= 48) continue
    let near = ''
    for (let up = el.parentElement; up && !name && !near && up !== document.body; up = up.parentElement) near = clean(spoken(up)).slice(0, 40)
    controls.push({ name: name.slice(0, 40), what: what(el), w, h, near })
  }

  // Width: when the page scrolls sideways, what sticks out past the edge from a parent that fits. A page
  // whose root or body clips sideways (overflow-x: hidden or clip) does not scroll, so a closed drawer
  // parked off screen is not counted.
  const client = document.documentElement.clientWidth
  const rootX = style(document.documentElement).overflowX
  const clips = /hidden|clip/.test(rootX === 'visible' ? style(document.body).overflowX : rootX)
  const scroll = clips ? client : document.documentElement.scrollWidth
  const past = []
  if (scroll > client + 1) {
    const clipped = (el) => {
      for (let up = el.parentElement; up && up !== document.body; up = up.parentElement) if (style(up).overflowX !== 'visible') return true
      return false
    }
    for (const el of document.body.querySelectorAll('*')) {
      const r = el.getBoundingClientRect()
      if (r.right <= client + 1 || el.parentElement.getBoundingClientRect().right > client + 1) continue
      if (style(el).position === 'fixed' || !visible(el) || clipped(el)) continue
      const words = clean(el.textContent).slice(0, 30)
      past.push({ name: what(el) + (words ? ` "${words}"` : ''), r: Math.round(r.right) })
    }
    past.sort((a, b) => b.r - a.r).splice(3)
  }

  // Sideways-scrolling boxes whose own right edge clips buttons, links or fields. Skips code blocks,
  // tab strips and carousels, which scroll by design.
  const isScroller = (el) => /auto|scroll/.test(style(el).overflowX) && el.scrollWidth > el.clientWidth + 1
  const hiddenActions = []
  for (const el of document.body.querySelectorAll(CONTROLS)) {
    if (el.closest('[aria-hidden="true"],[inert],pre,[role=tablist],[aria-roledescription="carousel"]')) continue
    if (el.parentElement.closest(CONTROLS) || !visible(el)) continue
    let scroller = null
    for (let up = el.parentElement; up && up !== document.body && up !== document.documentElement; up = up.parentElement) {
      if (isScroller(up)) {
        scroller = up
        break
      }
    }
    if (!scroller) continue
    const box = scroller.getBoundingClientRect()
    const edge = box.left + scroller.clientLeft + scroller.clientWidth
    const r = el.getBoundingClientRect()
    if (r.right <= edge + 1) continue
    const name = nameOf(el)
    hiddenActions.push({
      scroller: what(scroller),
      name: (name || what(el)).slice(0, 40),
      what: what(el),
      r: Math.round(r.right),
      edge: Math.round(edge),
    })
  }

  return {
    label,
    width: innerWidth,
    content: Math.round(main.getBoundingClientRect().width),
    boxes: boxes.filter((box) => box.b - box.t > 20),
    marks,
    client,
    scroll,
    screen: screen.width,
    touch: matchMedia('(pointer: coarse)').matches,
    past,
    controls,
    texts,
    hiddenActions,
  }
}
