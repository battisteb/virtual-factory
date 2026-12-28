// Runs the simulated line at real speed and lets an external vision program judge the parts over a local socket.
// Usage: node live/factory.mjs <seconds> <port> <checks.json>
// To the vision program, every 20 ms: {"request","partId","colour"}. From it: {"beat","partId","verdict"}.
import { readFileSync, writeSync } from 'node:fs'
import { createServer } from 'node:net'
import { dirname, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { isMainThread, Worker, workerData } from 'node:worker_threads'

const REQUEST = 0, PART = 1, COLOUR = 2, BEAT = 3, ANSWER_ID = 4, VERDICT = 5, CONNECTED = 6

if (!isMainThread) {
  // The simulation loop never yields, so the socket lives in its own thread and shares these numbers with it.
  const shared = new Int32Array(workerData.memory)
  createServer((socket) => {
    Atomics.store(shared, CONNECTED, 1)
    Atomics.notify(shared, CONNECTED)
    const timer = setInterval(() => socket.write(JSON.stringify({
      request: Atomics.load(shared, REQUEST) === 1, partId: Atomics.load(shared, PART), colour: Atomics.load(shared, COLOUR),
    }) + '\n'), 20)
    let text = ''
    socket.on('data', (data) => {
      const lines = (text + data).split('\n')
      text = lines.pop()
      for (const line of lines) {
        const answer = JSON.parse(line)
        Atomics.store(shared, VERDICT, answer.verdict)
        Atomics.store(shared, ANSWER_ID, answer.partId) // last: the number is what makes the verdict valid
        Atomics.store(shared, BEAT, answer.beat)
      }
    })
    socket.on('error', () => {})
    socket.on('close', () => clearInterval(timer))
  }).listen(workerData.port, '127.0.0.1')
} else {
  const [seconds, port, checksFile] = process.argv.slice(2)
  const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
  const checks = JSON.parse(readFileSync(resolve(checksFile), 'utf8'))
  const shared = new Int32Array(new SharedArrayBuffer(4 * 8))
  const worker = new Worker(new URL(import.meta.url), { workerData: { memory: shared.buffer, port: Number(port) } })
  const tool = (name) => import(pathToFileURL(resolve(root, '.oip/scripts/lib', name)).href)
  process.chdir(resolve(root, '.oip'))
  const { kit, close } = await (await tool('projectTestVite.mjs')).viteKit()
  const loaded = (await tool('projectTestRun.mjs')).readTestFolder(kit, resolve(root, 'factory'))
  if (!loaded.ok) throw new Error(loaded.errors.join('\n'))

  const duration = Number(seconds)
  const checked = kit.validateTestSpec({
    name: 'live', duration, checks,
    inputs: [{ at: 0, tag: 'ExternalVision', value: true }, { at: 0.5, tag: 'Start', value: true }, { at: 0.7, tag: 'Start', value: false }],
  })
  if (!checked.ok) throw new Error(checked.errors.join('\n'))
  // These inputs are read when they fall due, so each one carries what the vision program said by then.
  const live = (tag, slot, at) => ({ at, tag, get value() { return Atomics.load(shared, slot) } })
  for (let i = 0; i < duration * 50; i++) {
    checked.spec.inputs.push(live('ExtVerdict', VERDICT, i / 50), live('ExtVerdictId', ANSWER_ID, i / 50), live('ExtBeat', BEAT, i / 50))
  }
  let started
  const trace = {
    tags: new Set(['PhotoRequest', 'PartId', 'PartColour']),
    sample(_, tags) {
      Atomics.store(shared, COLOUR, Number(tags.PartColour ?? 0))
      Atomics.store(shared, PART, Number(tags.PartId ?? 0))
      Atomics.store(shared, REQUEST, tags.PhotoRequest ? 1 : 0)
    },
  }
  let step = 0
  const onStep = () => { // hold simulated time to the clock on the wall
    if (started === undefined) {
      started = performance.now()
      writeSync(1, 'running\n') // written at once: the loop below never yields
    }
    const early = started + (step++ * 1000) / 60 - performance.now()
    if (early > 1) Atomics.wait(shared, 7, 0, early)
  }
  console.log('waiting for the vision program')
  if (Atomics.wait(shared, CONNECTED, 0, 40000) === 'timed-out') { console.log('no vision program'); process.exit(2) }
  const result = await kit.scriptTestRunner()(loaded.project, checked.spec, { trace, onStep })
  const slip = (performance.now() - started) / 1000 - duration
  for (const c of result.checks) console.log(c.ok ? 'ok  ' : 'FAIL', c.detail)
  console.log(`real time slipped by ${slip.toFixed(2)} s`)
  await close()
  await worker.terminate()
  process.exit(result.checks.every((c) => c.ok) ? 0 : 1)
}
