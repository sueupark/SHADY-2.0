import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
const out = "../reports/rush-transition/screenshots";
await mkdir(out, { recursive: true });
const browser = await chromium.launch({
  executablePath:
    process.env.CHROME_PATH ||
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  headless: true,
});
const failed = [];
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1000 },
  });
  page.setDefaultTimeout(55000);
  page.on("pageerror", (e) => failed.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400) failed.push(r.url());
  });
  const button = (name) => page.getByRole("button", { name, exact: true });
  const snap = async (name) => {
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      "Page overflow " + name,
    );
    await page.screenshot({ path: out + "/" + name + ".png", fullPage: true });
  };
  const tabs = [
    "Overview",
    "Perception",
    "Intelligence & analytics",
    "System controls",
  ];
  await page.goto("http://127.0.0.1:8769/");
  const scene = page.locator("svg.scene");
  await scene.waitFor();
  assert.equal(await page.locator(".pedestrian").count(), 0);
  const initialTop = (await scene.boundingBox()).y;
  await page.getByText("Minimum hold active", { exact: true }).waitFor();
  assert.equal((await scene.boundingBox()).y, initialTop, "Clearance shifted the scene");
  assert.equal(await page.locator(".alert").count(), 0);
  const samples = await page.evaluate(async () => {
    const seen = new Set();
    const stop = performance.now() + 1000;
    while (performance.now() < stop) {
      await new Promise(requestAnimationFrame);
      seen.add([...document.querySelectorAll(".pedestrian")].map(el => el.style.transform).join("|"));
    }
    return seen.size;
  });
  console.log("Distinct pedestrian positions in one second:", samples);
  assert(samples > 8, "Expected interpolated pedestrian motion");
  assert.equal((await scene.boundingBox()).y, initialTop);
  await page.getByText("Minimum hold active", { exact: true }).waitFor();
  assert.equal((await scene.boundingBox()).y, initialTop, "Scene shifted after clearance");
  await snap("overview");
  await button(tabs[3]).click();
  const vary = page.getByLabel("Vary arrivals each cycle");
  assert(await vary.isChecked());
  await vary.uncheck();
  await button(tabs[0]).click();
  const extension = () => page.locator(".metric strong").first().textContent();
  assert(parseFloat(await extension()) > 0, "Expected an occupied deployment");
  await page
    .getByLabel("Scenario", { exact: true })
    .selectOption({ label: "Rain" });
  await page.getByText("Waiting area covered · rain hold", { exact: true }).waitFor();
  assert.equal((await scene.boundingBox()).y, initialTop);
  const covered = await extension();
  await page.waitForTimeout(600);
  assert.equal(await extension(), covered);
  await snap("rain-extension");
  await page
    .getByLabel("Scenario", { exact: true })
    .selectOption({ label: "Sunny" });
  await button("Reset").click();
  await page.getByText("Minimum hold active", { exact: true }).waitFor();
  await button(tabs[1]).click();
  await page.getByLabel("Trajectories").check();
  await page.getByLabel("Boundaries").check();
  await page.getByLabel("Heatmap").check();
  await page.getByLabel("Track IDs").check();
  await snap("perception");
  await button("Show survey plan").click();
  await page.locator("img.plan").evaluate((i) => i.decode());
  await button("Hide survey plan").click();
  await button(tabs[2]).click();
  await page.getByText("Reactive", { exact: true }).waitFor();
  await snap("analytics");
  await page.getByLabel("Comparison scenario").selectOption({ label: "Rain" });
  await button(tabs[3]).click();
  await snap("controls");
  await button("MANUAL").click();
  await page.getByText("Manual request", { exact: true }).first().waitFor();
  await button("Save correction").click();
  await page.getByText(/Correction saved at/).waitFor();
  await page.getByLabel("Sensor fault").check();
  await page.getByText(/Sensor fault · Extension inhibited/).waitFor();
  await page.getByText(/^HOLD · /).first().waitFor();
  await snap("safety");
  await page.getByLabel("Sensor fault").uncheck();
  await button("AUTO").click();
  await page.getByLabel("Simulation speed").selectOption("4");
  await button(tabs[0]).click();
  await button("Reset").click();
  await page.getByText("Minimum hold active", { exact: true }).waitFor();
  const start = await page.locator(".clock").textContent();
  await page
    .getByLabel("Scenario", { exact: true })
    .selectOption({ label: "Empty" });
  await page.waitForFunction(
    () => document.querySelector(".metric strong").textContent === "0.0%",
    null,
    { timeout: 60000 },
  );
  const seconds = (s) => {
    const [m, t] = s.split(":").map(Number);
    return m * 60 + t;
  };
  const duration =
    seconds(await page.locator(".clock").textContent()) - seconds(start);
  assert(
    duration > 0 && duration <= 40,
    "Unexpected inactivity transition at " + duration,
  );
  console.log(
    "Empty-scene transition at 4x (1 s batches):",
    duration,
  );
  await page.getByLabel("Scenario", {exact:true}).selectOption({label:"Rush hour"});
  // Exercise the actual transition from Empty, without resetting the clock.
  await page.waitForFunction(() => document.querySelectorAll(".pedestrian").length >= 27);
  await snap("rush-hour");
  await page.getByLabel("Simulation speed").selectOption("4");
  await page
    .getByLabel("Scenario", { exact: true })
    .selectOption({ label: "Sunny" });
  await button("Reset").click();
  await page.getByText("Minimum hold active", { exact: true }).waitFor();
  await page.locator("details summary").click();
  for (const k of ["Trajectories", "Boundaries", "Heatmap", "Track IDs"])
    await page.getByLabel(k).uncheck();
  await page.locator("details summary").click();
  await button("Pause").click();
  await button("Resume").waitFor();
  for (const width of [390, 768, 1024]) {
    await page.setViewportSize({ width, height: 844 });
    for (let i = 0; i < tabs.length; i++) {
      await button(tabs[i]).click();
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        tabs[i] + " at " + width,
      );
      if (width === 390 || i === 0)
        await snap(
          width + "-" + ["overview", "perception", "analytics", "controls"][i],
        );
    }
  }
  assert.deepEqual(failed, []);
  console.log(
    "Verified all four views at 390, 768, 1024 and 1440 px, overlays, survey, manual, fault, accelerated inactivity and pause.",
  );
} finally {
  await browser.close();
}
