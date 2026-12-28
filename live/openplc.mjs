// Runs the PLC program on a real external controller, OpenPLC Runtime v4, instead of inside the simulator.
// OpenPLC polls the simulated sensors and writes the motors over Modbus TCP, as it would on a real line.
// Usage: node live/openplc.mjs        (OpenPLC Runtime for Windows must be installed)
import { randomBytes } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const tool = (name) => import(pathToFileURL(resolve(root, '.oip/scripts/lib', name)).href)
process.chdir(resolve(root, '.oip'))

// A throwaway login for the local controller, kept out of the repository.
const login = resolve(root, 'data/openplc-login.txt')
mkdirSync(dirname(login), { recursive: true })
if (!existsSync(login)) writeFileSync(login, randomBytes(18).toString('base64url'))
process.env.OPENPLC_USER = 'factory'
process.env.OPENPLC_PASSWORD = readFileSync(login, 'utf8')

const { ensureDeps, ensureEditorSources, loadEditor, UPLOAD_ENTRIES, WORK } = await tool('openplc-editor.mjs')
const { buildProgramZip, deployStopped, openRuntime, remoteDevice } = await tool('openplc-deploy.mjs')
const { flattenTags, loadOurs } = await tool('conveyor-loop.mjs')
const { listenModbus } = await tool('modbus-tcp-listen.mjs')
const { readTestFolder } = await tool('projectTestRun.mjs')

const HZ = 60, SCAN_MS = 10, POLL_MS = 20, SECONDS = 30
const read = (name) => readFileSync(resolve(root, 'factory/plc', name), 'utf8')

/** Main's inputs and outputs become addresses on the Modbus link, in the order they are declared. */
function wire(source, modbusPointFor) {
  const next = { IX: 0, IW: 0, QX: 0, QW: 0 }
  const points = [], locations = []
  const text = source.replace(/VAR_(INPUT|OUTPUT)([\s\S]*?)END_VAR/g, (_, way, body) => 'VAR' + body.replace(/(\w+)\s*:\s*(BOOL|INT)\s*;/g, (__, tag, type) => {
    const kind = (way === 'INPUT' ? 'I' : 'Q') + (type === 'BOOL' ? 'X' : 'W')
    const n = next[kind]++
    const at = type === 'BOOL' ? `%${kind}${100 + (n >> 3)}.${n & 7}` : `%${kind}${100 + n}`
    const { area, address, error } = modbusPointFor(at)
    if (error) throw new Error(`${tag}: ${error}`)
    points.push({ tag, area, address, ...(type === 'INT' ? { type } : {}) })
    locations.push(at)
    return `${tag} AT ${at} : ${type};`
  }) + 'END_VAR')
  return { text, points, locations }
}

await ensureEditorSources(UPLOAD_ENTRIES)
await ensureDeps()
const editor = await loadEditor(UPLOAD_ENTRIES)
const ours = await loadOurs({ kit: '/src/editor/project/projectTestKit.ts' })
const loaded = readTestFolder(ours.more.kit, resolve(root, 'factory'))
if (!loaded.ok) throw new Error(loaded.errors.join('\n'))
for (const pkg of loaded.project.packages ?? []) ours.registerPackage(pkg, true)

const main = wire(read('Main.st'), ours.modbusPointFor)
const checked = ours.validateExternalIo({ protocol: 'modbus-tcp-server', host: '127.0.0.1', port: 5020, points: main.points })
if (!checked.ok) throw new Error(checked.errors.join('\n'))
const runnable = `${read('LineControl.st')}\n${read('VisionSim.st')}\n${main.text}
CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK Scan(INTERVAL := T#${SCAN_MS}ms, PRIORITY := 1);
    PROGRAM Line0 WITH Scan : Main;
  END_RESOURCE
END_CONFIGURATION
`
const exported = ours.exportProgram(runnable, 'iec-text', { scanMs: SCAN_MS, projectName: 'virtual-factory' })
if (exported.warnings.length) throw new Error(exported.warnings.join('\n'))
const built = buildProgramZip(ours, editor, {
  text: ours.renderIecText(runnable, { scanMs: SCAN_MS, banner: false }),
  device: remoteDevice(ours, checked.io, '127.0.0.1', POLL_MS), locations: main.locations, outDir: resolve(WORK, 'factory'),
})
console.log(`program built for OpenPLC, ${main.points.length} signals on the link`)

const pressed = (t, from) => t >= from && t < from + 0.3
/** What the operator and the vision program do. A controller that starts blind trips its emergency stop: Reset comes first. */
const hands = (t) => ({
  ResetPb: pressed(t, 2), Start: pressed(t, 3), StopPb: false, IoFault: false, ExternalVision: false,
  ExtBeat: 0, ExtVerdictId: 0, ExtVerdict: 0, Health: 1, SimDead: t >= 25, SimMute: false, SimWrongId: false,
})

const runtime = await openRuntime({ outDir: resolve(WORK, 'factory') })
const io = new ours.ModbusServerIo(checked.io)
const world = new ours.SimWorld(ours.contacts, loaded.project.scene, { hz: HZ })
let server, code = 1
try {
  const deployed = await deployStopped(runtime, built.zip)
  console.log(`OpenPLC ${deployed.version} compiled the program in ${deployed.seconds.toFixed(0)} s`)
  server = await listenModbus(io, checked.io)
  world.setBehaviorDrivenTags(ours.externalDrivenTags(checked.io))
  world.step()
  let tags = flattenTags(world.frame().tags)
  io.writeSimTags({ ...tags, ...hands(0) })
  await runtime.client.start()
  await runtime.client.waitStatus('RUNNING')

  const at = {}, changes = []
  let plc = {}, last = '', lag = 0
  const began = performance.now()
  for (let step = 0; step < SECONDS * HZ;) {
    const due = Math.min(SECONDS * HZ, Math.floor((performance.now() - began) * HZ / 1000))
    lag = Math.max(lag, (due - step) / HZ)
    for (; step < due; step++) {
      const t = step / HZ
      io.writeSimTags({ ...tags, ...hands(t) })
      plc = io.plcTags()
      world.setBehaviorInputTags(plc)
      world.step()
      tags = { ...tags, ...flattenTags(world.frame().tags) }
      const now = `state ${plc.State} fault ${plc.FaultCode} good ${plc.GoodCount} rejected ${plc.RejectCount} bin ${tags.BinCount ?? 0}`
      if (now !== last) changes.push(`  ${t.toFixed(2)} s  ${last = now}`)
      if (Number.isInteger(t)) at[t] = { ...tags, ...plc }
    }
    await new Promise((done) => setTimeout(done, 2)) // the Modbus socket is served in between
  }
  console.log(changes.join('\n'))
  const end = { ...tags, ...plc }
  const checks = [
    ['no fault while everything works', at[24].FaultCode === 0 && at[24].State !== 5],
    ['good parts released', at[24].GoodCount >= 2],
    ['the defect is in the bin, and the program knows it', at[24].BinCount === 1 && at[24].RejectCount === 1],
    ['vision dies: the program reports it', end.FaultCode === 1 && end.State === 5],
    ['vision dies: the belt is stopped', end.BeltRun === false && end.BeltMoving === false],
  ]
  for (const [name, ok] of checks) console.log(ok ? 'ok  ' : 'FAIL', name)
  console.log(`worst delay of the simulation: ${(lag * 1000).toFixed(0)} ms`)
  code = checks.every(([, ok]) => ok) ? 0 : 1
} finally {
  await runtime.client.stop().catch(() => {})
  await server?.close()
  world.dispose()
  runtime.stop()
}
process.exit(code)
