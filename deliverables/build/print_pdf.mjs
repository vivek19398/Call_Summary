import { chromium } from "/Users/atlasdrifter/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/.pnpm/playwright@1.60.0/node_modules/playwright/index.mjs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [htmlPath, pdfPath] = process.argv.slice(2);
if (!htmlPath || !pdfPath) {
  throw new Error("Usage: node print_pdf.mjs input.html output.pdf");
}

const browser = await chromium.launch({
  headless: true,
  executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
});
const page = await browser.newPage();
await page.goto(pathToFileURL(path.resolve(htmlPath)).href, {
  waitUntil: "networkidle",
});
await page.pdf({
  path: path.resolve(pdfPath),
  format: "Letter",
  printBackground: true,
  preferCSSPageSize: true,
  displayHeaderFooter: true,
  headerTemplate: `
    <div style="width:100%;padding:0 0.78in;color:#66726c;font:8px Arial;text-align:right;">
      BRIGHTBEAM AI | SYSTEM DESIGN
    </div>`,
  footerTemplate: `
    <div style="width:100%;padding:0 0.78in;color:#66726c;font:8px Arial;display:flex;justify-content:space-between;">
      <span>Privacy-First Insurance Call Analytics</span>
      <span><span class="pageNumber"></span> / <span class="totalPages"></span></span>
    </div>`,
  margin: {
    top: "0.72in",
    right: "0.78in",
    bottom: "0.72in",
    left: "0.78in",
  },
});
await browser.close();
