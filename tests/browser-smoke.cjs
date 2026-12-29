// Browser-level UI regression tests with a synthetic Pyodide boundary.
// Run: python -m http.server 8765 -d web; then node tests/browser-smoke.cjs
const { chromium } = require("playwright");
const assert = require("node:assert/strict");

(async () => {
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on("pageerror", err => errors.push(err.message));
    await page.route("https://fonts.googleapis.com/**", route => route.fulfill({ body: "", contentType: "text/css" }));
    await page.route("https://cdn.jsdelivr.net/**", route => route.fulfill({ contentType: "application/javascript", body: `
      window.loadPyodide = async () => {
        let release;
        window.releaseSolver = () => release();
        const ready = new Promise(resolve => { release = resolve; });
        const students = { columns: ["Name","Matric","Field"], rows:[["Student A","001","AI"],["Student B","002","AI"]], detected:{name:"Name",matric:"Matric",field:"Field"} };
        const lecturers = { columns: ["Name","Specialization","Capacity"], rows:[["Lecturer A","AI","1"],["Lecturer B","AI","1"]], detected:{name:"Name",field:"Specialization",capacity:"Capacity"} };
        const wrap = value => ({toJs: () => value,destroy: () => {}});
        const svc = {
          sample: () => wrap({students,lecturers}),
          read_upload: filename => wrap(filename === "invalid.csv" ? {...students, rows:[["","001","AI"]]} : students),
          run_assign_json: payload => { const input = JSON.parse(payload); if (!Array.isArray(input.students) || !Array.isArray(input.lecturers) || !("global_max" in input)) throw new Error("Invalid assignment payload"); return wrap({assignments:["Lecturer A","Lecturer B"],caps:{"Lecturer A":1,"Lecturer B":1},has_fields:true,scores:[[1,1],[1,1]]}); },
          export_json: (fmt, payload) => wrap(new Uint8Array([1,2,3])),
          destroy: () => {}
        };
        return {loadPackage: p => p === "scipy" ? ready : Promise.resolve(),pyimport: n => n === "micropip" ? {install:{callKwargs:()=>Promise.resolve()}} : svc,toPy: a => a,unpackArchive:()=>{}};
      }
    ` }));
    await page.route("**/wheels/index.json", route => route.fulfill({json:[]}));
    await page.route("**/py/utils.zip", route => route.fulfill({body:"mock"}));
    await page.goto(process.env.TEST_URL || "http://127.0.0.1:8765");
    await page.locator("#engine.is-ready").waitFor();
    await page.locator("#sample").click();
    await page.locator(".publish:enabled").waitFor();
    await page.locator(".publish").click();
    // Change rules while the async solver is still loading.
    await page.locator('[name="global_max"]').fill("2");
    await page.evaluate(() => window.releaseSolver());
    await page.locator(".publish:enabled").waitFor();
    assert.equal(await page.locator("#paper").isVisible(), false, "stale in-flight response must not appear");
    await page.locator(".publish").click();
    await page.locator("#paper").waitFor();
    await page.getByRole("button",{name:/Student A, 001/}).click();
    assert.equal(await page.locator(".move select option[value='1']").isDisabled(), true, "full lecturer cannot accept another student");
    await page.locator(".move select").selectOption("-1");
    assert.match(await page.locator("#summary").innerText(), /1 not placed/);
    await page.getByRole("button",{name:/Student B, 002/}).click();
    await page.locator(".move select").selectOption("0");
    assert.match(await page.locator(".lect").first().innerText(), /Student B/);
    await page.locator('[name="global_max"]').fill("3");
    assert.equal(await page.locator("#paper").isVisible(), false);
    assert.equal(await page.locator("#press").isVisible(), false);
    await page.locator(".publish").click();
    await page.locator("#paper").waitFor();
    await page.locator('.slot[data-kind="students"] input[type=file]').setInputFiles({name:"invalid.csv",mimeType:"text/csv",buffer:Buffer.from("Name,Matric\\n,001")});
    await page.getByText("1 row without a name.",{exact:true}).waitFor();
    assert.equal(await page.locator(".publish").isDisabled(), true);
    assert.equal(await page.locator("#paper").isVisible(), false);
    assert.deepEqual(errors, []);
    console.log("PASS: stale async response, capacity guard, manual moves, rule invalidation and missing names.");
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
