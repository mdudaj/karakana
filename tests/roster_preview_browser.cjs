// Optional browser acceptance. Run from the repository root with Playwright and Chrome.
const { chromium } = require("playwright")
const { spawn } = require("node:child_process")
const readline = require("node:readline")
const { once } = require("node:events")
const assert = require("node:assert/strict")
const { mkdirSync } = require("node:fs")
const { join } = require("node:path")

async function main() {
  const teams = process.argv.includes("--team-summary")
  const output = process.argv.slice(2).find(arg => arg !== "--team-summary")
  if (output) mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: "chrome", headless: true })
  const app = spawn("python", ["-m", "karakana", "delivery", "preview", "--serve", ...(teams ? ["--team-summary"] : [])],
                    { stdio: ["ignore", "pipe", "inherit"] })
  const timer = setTimeout(() => app.kill(), 45000)
  try {
    let url
    for await (const line of readline.createInterface({ input: app.stdout })) {
      if (line.startsWith("Coordinator")) {
        url = line.split("  ")[1]
        break
      }
    }
    assert(url)
    const page = await browser.newPage({ viewport: { width: 1280, height: 860 } })
    page.setDefaultTimeout(5000)
    const errors = []
    page.on("pageerror", error => errors.push(error.message))
    async function capture(name) {
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      if (output) await page.screenshot({ path: join(output, name + ".png"), fullPage: true })
    }
    await page.goto(url)
    await page.getByText("No people saved yet.", { exact: false }).waitFor()
    await capture("coordinator")
    const input = page.getByLabel("Roster CSV")
    for (let i = 0; i < 4; i++) await page.keyboard.press("Tab")
    assert(await input.evaluate(node => node === document.activeElement))
    for (const [name, expected] of [["missing team", "Row 12"], ["Corrected CSV", "Saved 11"]]) {
      const link = page.getByRole("link", { name: new RegExp(name) })
      await link.focus()
      const [download] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")])
      // Wait for the download to finish before returning keyboard focus to the file input.
      const path = await download.path()
      await page.bringToFront()
      const [chooser] = await Promise.all([page.waitForEvent("filechooser"), input.press("Enter")])
      await chooser.setFiles(path)
      await page.keyboard.press("Tab")
      assert(await page.getByRole("button", { name: "Import roster" }).evaluate(n => n === document.activeElement))
      await page.keyboard.press("Enter")
      const status = page.getByRole("status").filter({hasText: expected})
      await status.waitFor()
      assert(await status.evaluate(n => n === document.activeElement))
      if (name === "missing team") {
        assert.equal(await page.locator("#count").textContent(), "0")
        await page.setViewportSize({ width: 360, height: 800 })
        await capture("correction-mobile")
      }
    }
    async function checkSummary(visible) {
      const summary = page.locator("#team-counts")
      assert.equal(await summary.count(), visible ? 1 : 0)
      if (visible) {
        assert.equal(await summary.locator("h2").innerText(), "People by team")
        assert.deepEqual(await summary.locator("dt").allTextContents(), ["Design", "Operations", "Research"])
        assert.deepEqual(await summary.locator("dd").allTextContents(), ["3", "4", "4"])
      }
    }
    await checkSummary(teams)
    await capture("saved-mobile")
    for (const role of ["Reviewer", "Viewer"]) {
      await page.getByRole("link", {name: role, exact: true}).focus()
      await page.keyboard.press("Enter")
      await page.locator("#count").filter({hasText: "11"}).waitFor()
      await checkSummary(teams && role === "Reviewer")
      assert.equal(await page.locator("input").count(), 0)
      assert.equal(await page.locator("tbody tr").count(), role === "Reviewer" ? 11 : 0)
      const denied = await page.evaluate(async () => (await fetch("/imports", {method: "POST"})).status)
      assert.equal(denied, 403)
      await page.setViewportSize({ width: role === "Reviewer" ? 860 : 320, height: 840 })
      await capture(role.toLowerCase())
    }
    assert.deepEqual(errors, [])
    console.log("Browser journey passed at 1280, 860, 360 and 320 pixels.")
  } finally {
    clearTimeout(timer)
    if (app.exitCode === null && app.signalCode === null) {
      const stopped = once(app, "exit")
      app.kill("SIGINT")
      const [code] = await stopped
      assert.equal(code, 0)
    }
    await browser.close()
  }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
