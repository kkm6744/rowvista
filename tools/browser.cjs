// Optional browser checks for the synthetic site and imported local reports.
const assert = require("node:assert/strict");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");

const url = process.argv[2] || pathToFileURL(resolve("docs/index.html")).href;

async function exercise(page) {
  const errors = [],
    external = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (e) => {
    if (e.type() === "error") errors.push(e.text());
  });
  page.on("request", (req) => {
    if (!req.isNavigationRequest() && /^https?:/.test(req.url())) external.push(req.resourceType());
  });
  page.setDefaultTimeout(6000);
  await page.goto(url, { waitUntil: "load" });
  const el = (selector) => page.locator(selector);
  const read = (selector) => el(selector).innerText();
  const click = (selector) => el(selector).first().click();
  assert.equal(await read("#title"), "Change review");
  assert.equal(await read(".big"), "1,298");
  assert.equal(await el(".point").count(), 12);
  assert.equal(await el("tbody tr").count(), 8);
  await click("#earlier");
  assert.equal(await read(".big"), "1,280");
  await click(".point[data-i='3']");
  assert.equal(await read(".big"), "1,190");
  await el("#period").selectOption("10");
  await click("[data-metric='schema']");
  assert.match(await read("tbody"), /grade/);
  await click(".key");
  assert.match(await read("#content"), /grade/);
  await page.keyboard.press("Escape");
  await click("#reset");
  await click(".field");
  assert.match(await read("#pager"), /51/);
  assert.equal(await el(".changed.metric").getAttribute("aria-pressed"), "true");
  await el("#search").fill("P-1004");
  assert.match(await read(".key"), /P-1004/);
  await click(".key");
  assert.match(await read("#content"), /157/);
  await click("#close");
  await click("#reset");
  await click("#forward");
  assert.match(await read("#pager"), /9–16/);
  await click("#back");
  await click("#lang");
  assert.equal(await read("#title"), "变更核对");
  await click("#start");
  assert.match(await read("#content"), /rowvista.pyz/);
  await click("#close");

  for (const width of [320, 375, 640, 768, 1024, 1360]) {
    await page.setViewportSize({ width, height: 840 });
    assert.ok(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      "overflow at " + width,
    );
    const gap = await page.evaluate(() => {
      const svg = document.querySelector(".curve svg").getBoundingClientRect();
      const line = document.querySelector("polyline").points;
      return Math.max(
        ...Array.from(document.querySelectorAll(".dot"), (dot, i) => {
          const r = dot.getBoundingClientRect();
          return Math.abs(r.top + r.height / 2 - svg.top - (svg.height * line.getItem(i).y) / 100);
        }),
      );
    });
    assert.ok(gap < 1, "chart misalignment at " + width);
  }
  const load = async (data) =>
    el("#file").setInputFiles({
      name: "report.json",
      mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify(data)),
    });
  await load({ format: "unknown" });
  await el("#error").waitFor();
  assert.equal(await read(".big"), "1,298");
  const data = JSON.parse(await el("#payload").textContent());
  const sample = data.reports.at(-1);
  const marker = '</script><b id="untrusted">Text & data</b>';
  sample.events[0].fields[0].before = marker;
  sample.events[0].key.site = marker;
  sample.events[0].fields[0].name = marker;
  await load(sample);
  await el("#error").waitFor({ state: "hidden" });
  assert.equal(await el(".point").count(), 0);
  await click(".key");
  assert.ok((await read("#content")).includes(marker));
  assert.equal(await el("#untrusted").count(), 0);
  await click("#close");
  await load({ ...sample, events: [], sample_limit: 0, truncated: true });
  await el(".sample").waitFor();
  assert.equal(await el(".key").count(), 0);
  assert.deepEqual(errors, []);
  assert.deepEqual(external, []);
  console.log("Browser checks passed. Six widths, two languages, zero external subrequests.");
}

async function main() {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_BIN || "/usr/bin/google-chrome",
    headless: true,
  });
  try {
    await exercise(
      await browser.newPage({ viewport: { width: 1380, height: 940 }, locale: "en-US" }),
    );
  } finally {
    await browser.close();
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
