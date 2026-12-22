#!/usr/bin/env node
/**
 * Opens each page of a running front end in headless Chromium, at a desktop and a phone width, and prints
 * what layout_probe.js reads from every view, for check_layout.py: the page as it loads, again with its
 * collapsed sections open, and each tab in the content area.
 *
 *   node walk.cjs <base-url> [path ...] [--widths 1360,390] [--state state.json] [--root main] [--card SEL] > views.json
 *   python3 check_layout.py views.json
 *
 * Run it from the front end's folder: it loads that project's playwright (or playwright-core, or
 * @playwright/test). Widths under 600 px are phones, emulated with touch. --state is a signed-in session
 * saved with Playwright's storageState, one run for each role. CHROMIUM names a browser binary to use
 * instead of Playwright's own.
 */
'use strict'
const fs = require('node:fs')
const path = require('node:path')

const PHONE = 600

function fail(message) {
  console.error(`walk.cjs: ${message}`)
  process.exit(2)
}

function playwright() {
  for (const name of ['playwright', 'playwright-core', '@playwright/test']) {
    try {
      return require(require.resolve(name, { paths: [process.cwd()] }))
    } catch {}
  }
  fail(`no playwright in ${process.cwd()} or above it: run this from the front end's folder`)
}

function options(argv) {
  const out = { widths: [1360, 390], state: '', root: 'main', card: '', paths: [] }
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i]
    if (['--widths', '--state', '--root', '--card'].includes(arg)) {
      if (i + 1 >= argv.length) fail(`${arg} needs a value`)
      out[arg.slice(2)] = argv[++i]
    } else if (arg.startsWith('--')) fail(`unknown option ${arg}`)
    else if (!out.web) out.web = arg.replace(/\/+$/, '')
    else out.paths.push(arg)
  }
  if (!out.web) fail('usage: node walk.cjs <base-url> [path ...] [--widths 1360,390] [--state state.json]')
  if (typeof out.widths === 'string') out.widths = out.widths.split(',').map(Number)
  if (out.widths.some((width) => !(width > 0))) fail('--widths takes numbers, such as 1360,390')
  if (!out.paths.length) out.paths.push('/')
  return out
}

// Runs in the page. Opens what is collapsed in the content area: every <details>, and each button that
// expands a section (aria-expanded with aria-controls) rather than a menu, list or dialog.
function expand(root) {
  const area = document.querySelector(root) || document.body
  let opened = 0
  for (const one of area.querySelectorAll('details:not([open])')) {
    one.open = true
    opened++
  }
  for (const one of area.querySelectorAll('[aria-expanded="false"][aria-controls]')) {
    const target = document.getElementById(one.getAttribute('aria-controls'))
    if (!target || one.hasAttribute('aria-haspopup') || one.closest('[aria-hidden="true"],[inert]')) continue
    if (/^(menu|listbox|dialog|tree|grid|tooltip)$/.test(target.getAttribute('role') || '')) continue
    one.click()
    opened++
  }
  return opened
}

async function main() {
  const o = options(process.argv.slice(2))
  const source = fs.readFileSync(path.join(__dirname, 'layout_probe.js'), 'utf8')
  const { chromium } = playwright()
  const browser = await chromium.launch(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {})
  const views = []
  try {
    for (const width of o.widths) {
      const phone = width < PHONE
      const context = await browser.newContext({
        viewport: { width, height: phone ? 844 : 900 },
        ...(phone ? { isMobile: true, hasTouch: true, deviceScaleFactor: 2 } : {}),
        ...(o.state ? { storageState: o.state } : {}),
      })
      const page = await context.newPage()
      // The window it was given: a phone browser zooms out to show what overflows, which widens innerWidth.
      const probe = async (label) => {
        const view = await page.evaluate(`${source}; probeLayout(${JSON.stringify({ label, root: o.root, card: o.card })})`)
        views.push({ ...view, width })
      }
      const settle = async () => {
        await page.waitForLoadState('networkidle', { timeout: 3000 }).catch(() => {})
        await page.waitForTimeout(300)
      }
      const read = async (label) => {
        await settle()
        await probe(label)
        if (await page.evaluate(expand, o.root)) {
          await settle()
          await probe(`${label} expanded`)
        }
      }
      for (const where of o.paths) {
        const url = /^https?:/.test(where) ? where : `${o.web}${where.startsWith('/') ? '' : '/'}${where}`
        let answer
        try {
          answer = await page.goto(url)
        } catch (error) {
          console.error(`walk.cjs: ${where}: ${error.message.split('\n')[0]}`)
          continue
        }
        if (answer && answer.status() >= 400) console.error(`walk.cjs: ${where} answered ${answer.status()}; its views measure the error page`)
        await read(`${where} @${width}`)
        const tabs = page.locator(`${o.root} [role=tab]`)
        for (let i = 0; i < (await tabs.count()); i++) {
          const tab = tabs.nth(i)
          if ((await tab.getAttribute('aria-selected')) === 'true' || !(await tab.isVisible())) continue
          await tab.click()
          await read(`${where} > ${(await tab.textContent()).replace(/\s+/g, ' ').trim()} @${width}`)
        }
      }
      await context.close()
    }
  } finally {
    await browser.close()
  }
  console.log(JSON.stringify(views))
}

main().catch((error) => fail(error.message))
