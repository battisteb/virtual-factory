// Pictures use the installed Chrome instead of a browser downloaded by Playwright.
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
const req = createRequire(process.cwd() + '/package.json')
let pw; try { pw = req('playwright') } catch { pw = req('@playwright/test') }
const launch = pw.chromium.launch.bind(pw.chromium)
pw.chromium.launch = (o = {}) => launch({ ...o, channel: 'chrome' })
