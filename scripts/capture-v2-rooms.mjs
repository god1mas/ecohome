// Local CDP capture using Node's built-in WebSocket; no browser test dependency.
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const endpoint = 'http://127.0.0.1:9333'
const output = resolve(dirname(fileURLToPath(import.meta.url)), '../docs/verification/screenshots')
const target = await (await fetch(`${endpoint}/json/new?http://localhost:5173/`, { method: 'PUT' })).json()
const socket = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((resolveOpen, reject) => {
  socket.addEventListener('open', resolveOpen, { once: true })
  socket.addEventListener('error', reject, { once: true })
})
let nextId = 0
const pending = new Map()
const errors = []
socket.addEventListener('message', (event) => {
  const message = JSON.parse(event.data)
  if (message.method === 'Runtime.exceptionThrown') errors.push(message.params.exceptionDetails.text)
  if (message.method === 'Runtime.consoleAPICalled' && message.params.type === 'error') errors.push('console.error')
  if (!message.id) return
  const resolveRequest = pending.get(message.id)
  if (resolveRequest) { pending.delete(message.id); resolveRequest(message) }
})
const call = async (method, params = {}) => {
  const id = ++nextId
  const reply = new Promise((resolveReply) => pending.set(id, resolveReply))
  socket.send(JSON.stringify({ id, method, params }))
  const response = await reply
  if (response.error) throw new Error(`${method}: ${response.error.message}`)
  return response.result
}
const evaluate = async (expression) => {
  const response = await call('Runtime.evaluate', { expression, returnByValue: true })
  if (response.exceptionDetails) throw new Error(`Browser expression failed: ${response.exceptionDetails.text}`)
  return response.result.value
}
const pause = (ms) => new Promise((resolveWait) => setTimeout(resolveWait, ms))
await mkdir(output, { recursive: true })
await call('Page.enable')
await call('Runtime.enable')
const captures = [
  ['living-room', 'Ruang Tamu', 1440],
  ['bedroom', 'Kamar Tidur', 1440],
  ['kitchen', 'Dapur', 1440],
  ['living-room-mobile', 'Ruang Tamu', 360],
  ['bedroom-tablet', 'Kamar Tidur', 768],
  ['kitchen-mobile', 'Dapur', 390],
]
const results = []
for (const [name, label, width] of captures) {
  await call('Emulation.setDeviceMetricsOverride', { width, height: 1300, deviceScaleFactor: 1, mobile: width < 768 })
  await call('Page.navigate', { url: 'http://localhost:5173/' })
  await call('Page.bringToFront')
  await pause(1200)
  const opened = await evaluate(`(() => { const b = [...document.querySelectorAll('button')].find(x => x.textContent?.trim() === 'Simulasi Rumah'); b?.click(); return Boolean(b) })()`)
  if (!opened) throw new Error('Simulasi Rumah navigation unavailable')
  await pause(500)
  const chosen = await evaluate(`(() => { const b = [...document.querySelectorAll('main button')].find(x => x.textContent?.trim() === ${JSON.stringify(label)}); b?.click(); return Boolean(b) })()`)
  if (!chosen) throw new Error(`Room ${label} unavailable`)
  await pause(350)
  const overflow = await evaluate('document.documentElement.scrollWidth - window.innerWidth')
  const screenshot = await call('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false })
  await writeFile(resolve(output, `${name}.png`), Buffer.from(screenshot.data, 'base64'))
  const focused = await evaluate(`(() => { const b = document.querySelector('button[aria-label^="Buka sakelar lampu"]'); b?.focus(); return document.activeElement === b })()`)
  await call('Input.dispatchKeyEvent', { type: 'keyDown', key: ' ', code: 'Space', text: ' ', windowsVirtualKeyCode: 32, nativeVirtualKeyCode: 32 })
  await call('Input.dispatchKeyEvent', { type: 'keyUp', key: ' ', code: 'Space', windowsVirtualKeyCode: 32, nativeVirtualKeyCode: 32 })
  await pause(100)
  const keyboardOpensControl = await evaluate(`Boolean(document.querySelector('section[aria-label="Kontrol objek"]'))`)
  const clickOpensControl = await evaluate(`(() => { const b = document.querySelector('button[aria-label^="Buka sakelar lampu"]'); b?.click(); return Boolean(document.querySelector('section[aria-label="Kontrol objek"]')) })()`)
  await pause(100)
  const clickRendered = await evaluate(`Boolean(document.querySelector('section[aria-label="Kontrol objek"]'))`)
  await call('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] })
  const reducedMotion = await evaluate(`(() => { const e = document.createElement('div'); e.className = 'fan-blades'; document.body.append(e); const disabled = getComputedStyle(e).animationName === 'none'; e.remove(); return disabled })()`)
  await call('Emulation.setEmulatedMedia', { features: [] })
  results.push({ name, width, horizontalOverflow: overflow, focused, keyboardOpensControl, clickOpensControl, clickRendered, reducedMotion })
}
const pageChecks = []
for (const width of [360, 390, 768, 1440]) {
  await call('Emulation.setDeviceMetricsOverride', { width, height: 1000, deviceScaleFactor: 1, mobile: width < 768 })
  await call('Page.navigate', { url: 'http://localhost:5173/' })
  await pause(900)
  for (const label of ['Dashboard', 'Simulasi Rumah', 'Perangkat', 'Energi', 'AI Advisor', 'Pengaturan']) {
    const found = await evaluate(`(() => { const b = [...document.querySelectorAll('nav button')].find(x => x.getAttribute('aria-label') === ${JSON.stringify(label)} || x.textContent?.trim() === ${JSON.stringify(label)}); b?.click(); return Boolean(b) })()`)
    if (!found) throw new Error(`Page ${label} navigation unavailable`)
    await pause(300)
    const overflow = await evaluate('document.documentElement.scrollWidth - window.innerWidth')
    pageChecks.push({ width, label, horizontalOverflow: overflow })
  }
}
socket.close()
await fetch(`${endpoint}/json/close/${target.id}`)
console.log(JSON.stringify({ captures: results, pageChecks, consoleErrors: errors }, null, 2))
if (errors.length || results.some((entry) => entry.horizontalOverflow > 0 || !entry.focused || !entry.keyboardOpensControl || !entry.reducedMotion) || pageChecks.some((entry) => entry.horizontalOverflow > 0)) process.exitCode = 1
