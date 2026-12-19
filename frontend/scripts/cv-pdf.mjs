#!/usr/bin/env node
/*
 * Prints the CV window's sheet as a one-page A4 PDF, once in English and once
 * in Hebrew, into dist/cv/. The CV window's "Download" button links to these
 * files, picking the one that matches the language switch.
 *
 * The PDFs are printed from the built site itself, the same sheet a visitor
 * sees, so editing src/copy/cv.ts is all it takes to update them: there is no
 * second copy of the CV to keep in step.
 *
 * Run after `vite build` (npm run build does). It serves dist with
 * `vite preview`, opens the CV window, switches its language and prints the
 * sheet alone. A sheet that will not fit on one page even when scaled down
 * fails the build rather than shipping a two-page CV.
 *
 * It needs Chromium for Playwright: `npx playwright install chromium` once.
 */

import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { preview } from 'vite';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const outDir = join(root, 'dist', 'cv');

// Links inside the sheet that point into the site (such as "/en") must point
// at the public site once they are in a file on someone's computer.
const origin = readFileSync(join(root, 'site.config.ts'), 'utf8').match(/url:\s*'([^']+)'/)?.[1];
if (!origin) {
    console.error('cv-pdf: could not read the site url from site.config.ts.');
    process.exit(1);
}

/** Keep these names in step with CV_FILES in src/components/site/CvDialog.tsx. */
const FILES = { en: 'Yanir-Rot-CV.pdf', he: 'Yanir-Rot-CV-Hebrew.pdf' };

// The sheet alone on a white A4 page: the window around it, the page behind
// it and the sheet's own frame are dropped.
const PRINT_CSS = `
@page { size: A4; margin: 0; }
html, body { margin: 0 !important; padding: 0 !important; background: #fff !important; }
body > :not(.cv-print) { display: none !important; }
.cv-print .cvs { border: 0; border-radius: 0; padding: 13mm 14mm; }
`;

/** Chromium writes one "/Type /Page" object per page. */
const pageCount = (pdf) => (pdf.toString('latin1').match(/\/Type\s*\/Page(?!s)/g) || []).length;

const server = await preview({
    root,
    logLevel: 'silent',
    preview: { port: 0, host: '127.0.0.1', open: false },
});
const base = server.resolvedUrls?.local?.[0];
const browser = await chromium.launch();
let failed = false;

try {
    // The sheet's desktop layout (two columns) needs a desktop-wide viewport.
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    // The page's chat and other calls to the backend are not needed here.
    await page.route(/api\.|\/api\//, (route) => route.abort());
    // Wait for the page itself, then give outside requests (such as the photo
    // host) a short while to settle. A third-party request that hangs must not
    // stall the build, so a quiet network is hoped for, not required.
    await page.goto(new URL('/en#cv', base).href, { waitUntil: 'load' });
    await page.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {});
    await page.waitForSelector('.cvm .cvs');
    mkdirSync(outDir, { recursive: true });

    for (const [lang, file] of Object.entries(FILES)) {
        // Put the window back from the previous language's print.
        await page.evaluate(() => {
            document.querySelector('.cv-print')?.remove();
            document.getElementById('cv-print-css')?.remove();
        });
        await page.click(`.cvm .cv-lang button[lang="${lang}"]`);
        await page.waitForSelector(`.cvm .cvs[lang="${lang}"]`);
        await page.evaluate(() => document.fonts.ready);

        // Move a copy of the sheet out of the window, to print on its own.
        await page.evaluate(
            ({ css, site }) => {
                const holder = document.createElement('div');
                holder.className = 'cv-print';
                const sheet = document.querySelector('.cvm .cvs').cloneNode(true);
                for (const a of sheet.querySelectorAll('a[href^="/"]'))
                    a.href = site + a.getAttribute('href');
                holder.append(sheet);
                document.body.append(holder);
                const style = document.createElement('style');
                style.id = 'cv-print-css';
                style.textContent = css;
                document.head.append(style);
            },
            { css: PRINT_CSS, site: origin }
        );

        // Shrink in small steps until the sheet fits one page.
        let pdf;
        let scale = 1;
        for (; scale >= 0.7; scale = Math.round((scale - 0.03) * 100) / 100) {
            pdf = await page.pdf({
                format: 'A4',
                printBackground: true,
                preferCSSPageSize: true,
                scale,
            });
            if (pageCount(pdf) === 1) break;
        }
        if (pageCount(pdf) !== 1) {
            console.error(`cv-pdf: the ${lang} CV does not fit one page even at 70%.`);
            failed = true;
            continue;
        }
        writeFileSync(join(outDir, file), pdf);
        console.log(`cv-pdf: dist/cv/${file} (${Math.round(scale * 100)}%)`);
    }
} finally {
    await browser.close();
    await new Promise((done) => server.httpServer.close(done));
}

process.exit(failed ? 1 : 0);
