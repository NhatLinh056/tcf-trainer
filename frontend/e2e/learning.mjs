// Run after npm run build and uv sync. Always start a disposable database.
import assert from 'node:assert/strict'
import { execFileSync, spawn } from 'node:child_process'
import { once } from 'node:events'
import { setTimeout as delay } from 'node:timers/promises'
import { chromium } from 'playwright'

function docker(...args) {
  return execFileSync('docker', args, { encoding: 'utf8' }).trim()
}

const id = docker('run', '--rm', '-d', '-e', 'POSTGRES_PASSWORD=test', '-e', 'POSTGRES_DB=tcf_e2e',
  '-p', '127.0.0.1::5432', 'postgres:16')
let server, browser
try {
  const host = docker('port', id, '5432/tcp')
  assert.match(host, /^127\.0\.0\.1:\d+$/)
  const env = { ...process.env, PYTHONUTF8: '1',
    TCF_DATABASE_URL: 'postgresql+psycopg://postgres:test@' + host + '/tcf_e2e',
    TCF_LOCAL_CONTENT_DIR: '../frontend/dist/no-local-content' }
  const cwd = '../backend'
  for (let i = 0; i < 60; i++) {
    try {
      docker('exec', id, 'pg_isready', '-h', '127.0.0.1', '-U', 'postgres')
      break
    } catch {
      await delay(500)
    }
  }
  for (const args of [['alembic', 'upgrade', 'head'], ['tcf', 'import']]) {
    execFileSync('uv', ['run', '--frozen', ...args], { cwd, env, stdio: 'inherit' })
  }
  const python = process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python'
  server = spawn(python, ['-u', '-c', `
import socket, uvicorn
from fastapi.staticfiles import StaticFiles
from tcf.main import app
app.mount("/", StaticFiles(directory="../frontend/dist", html=True))
sock = socket.socket()
sock.bind(("127.0.0.1", 0))
sock.listen(128)
print(sock.getsockname()[1])
uvicorn.Server(uvicorn.Config(app, log_level="error")).run(sockets=[sock])
`], { cwd, env, stdio: ['ignore', 'pipe', 'inherit'] })
  const [port] = await Promise.race([
    once(server.stdout, 'data'),
    once(server, 'exit').then(() => { throw Error('Test server exited') }),
  ])
  browser = await chromium.launch()
  const page = await browser.newPage({ baseURL: 'http://127.0.0.1:' + String(port).trim() })
  page.setDefaultTimeout(8000)
  const failures = []
  page.on('pageerror', e => failures.push(e.message))
  page.on('response', r => { if (r.status() >= 400) failures.push(r.status() + ' ' + r.url()) })
  const el = selector => page.locator(selector)
  const click = name => page.getByRole('button', { name, exact: true }).click()
  const home = () => el('nav a[href="/"]').click()
  await page.clock.install({ time: new Date('2027-01-10T10:00:00Z') })
  const day = await page.evaluate(() => new Date().toLocaleDateString('sv-SE'))
  await page.request.post('/api/placement/complete', { data: { day } })
  const tasks = async () => (await (await page.request.get('/api/today?day=' + day)).json()).tasks
  const grammar = (await tasks()).find(t => t.kind === 'structures')
  // A quick check can answer an item in the middle of the practice list.
  assert.ok((await page.request.post('/api/attempts', {
    data: { question_id: grammar.item_ids[4], chosen: 0, day },
  })).ok())
  await page.goto('/')
  await el('.tasks a[href="/practice/structures"]').click()
  for (let i = 1; i < grammar.planned; i++) {
    await page.clock.fastForward(500)
    await el('.option').first().click()
    await click('Câu tiếp')
  }
  await el('.done-box').waitFor()
  assert.equal((await tasks()).find(t => t.kind === 'structures').done, grammar.planned)
  await home()
  await el('.tasks a[href="/vocab?tab=new"]').click()
  assert.equal(await el('[aria-selected=true]').innerText(), 'Từ mới')
  await page.getByRole('tab', { name: 'Sổ từ' }).click()
  await click('Trang sau')
  await page.getByText(/^Trang 2 \//).waitFor()
  await el('nav a[href="/path"]').click()
  await el('.unit-now a[href$="/checkpoint"]').click()
  for (let i = 0; i < 10; i++) {
    await page.clock.fastForward(500)
    await el('.option').first().click()
    await page.getByText(i < 9 ? 'Câu ' + (i + 2) + ' / 10' : /\/10 câu đúng/).first().waitFor()
  }
  await el('nav a[href="/exam"]').click()
  await click('Làm đề A')
  await click('Bắt đầu')
  // The timer must wait for a click already in flight, even on the final question.
  let release
  const held = new Promise(resolve => { release = resolve })
  await page.route('**/api/attempts', async route => { await held; await route.continue() }, { times: 1 })
  await page.clock.fastForward(500)
  const sending = page.waitForRequest('**/api/attempts')
  await Promise.all([sending, el('.option').first().click()])
  await page.clock.fastForward(26 * 60_000)
  await page.waitForFunction(() => document.querySelector('.countdown')?.textContent === '0:00' || !document.querySelector('.countdown'))
  assert.equal(await el('.countdown').count(), 1, 'advanced while answer was pending')
  release()
  await click('Bắt đầu')
  await el('.option').first().waitFor()
  assert.equal(await el('.counter').innerText(), 'Câu 1 / 18')
  await page.clock.fastForward(16 * 60_000)
  await click('Bắt đầu')
  await page.clock.fastForward(46 * 60_000)
  await page.getByText('Điểm ước tính', { exact: true }).waitFor()
  await el('nav a[href="/progress"]').click()
  await el('.progress details').waitFor()
  assert.equal(await el('.progress details .progress-row').count(), 3)
  assert.deepEqual(failures, [])
  console.log('Chromium passed: daily practice, vocabulary, checkpoint, timed exam, progress')
} finally {
  await browser?.close()
  server?.kill()
  docker('stop', id)
}
