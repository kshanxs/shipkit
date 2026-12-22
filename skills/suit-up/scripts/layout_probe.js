/**
 * Reads where the cards of the open page are, for check_layout.py. Browser code: it changes nothing.
 *
 * Run the file's text followed by a call, in any tool that evaluates JavaScript in a page:
 *   page.evaluate(`${source}; probeLayout({ label: "/fees" })`)
 *
 * options: label (what to call this view), root (the content area, default "main"), card (a selector
 * for the project's cards; without it, anything with a border on four sides and rounded corners).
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
  return { label, width: innerWidth, content: Math.round(main.getBoundingClientRect().width), boxes: boxes.filter((box) => box.b - box.t > 20), marks }
}
