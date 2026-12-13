# Responsive test report

Two surfaces were measured separately: the landing page (a browser page, tested at all twelve
viewports) and the extension side panel (a Chrome side panel, captured at its real width).

Tooling: Playwright 1.49 driving Chromium 131, `xvfb` display, viewport set explicitly per run.
The check reports `document.scrollWidth - document.clientWidth` and lists any element whose right
edge passes the viewport edge.

## Landing page, live at https://teamos-landing.vercel.app

Run at 19:14 IST on 13 December 2026 against deployment `e5eeae8`, re-run after the font fix. The earlier run at 18:23 IST was against `7d74ae7`.

| Viewport | Horizontal overflow | Offenders | Compact buttons under 40px |
| --- | --- | --- | --- |
| 320x568 | 0px | none outside a scroll container | 4 before the fix, 0 after |
| 360x800 | 0px | none | 4 before, 0 after |
| 375x812 | 0px | none | 4 before, 0 after |
| 390x844 | 0px | none | 4 before, 0 after |
| 430x932 | 0px | none | 4 before, 0 after |
| 600x960 | 0px | none | 4 before, 0 after |
| 768x1024 | 0px | none | 0 after the 40px minimum |
| 1024x768 | 0px | none | 0 after |
| 1280x800 | 0px | none | 0 after |
| 1366x768 | 0px | none | 0 after |
| 1440x900 | 0px | none | 0 after |
| 1920x1080 | 0px | none | 0 after |

The only elements reported past the viewport edge at 320 to 430 were `<code>` nodes inside a
`<pre>` that scrolls horizontally on purpose. The document itself never overflowed.

Screenshots from this run: `vp-320x568.png`, `vp-430x932.png`, `vp-768x1024.png`,
`vp-1440x900.png`, plus `live-390-hero.png`, `live-768-hero.png`, `live-1366-hero.png` and
`live-1920-hero.png`.

### Faults found and fixed in this pass

1. **Nav overflow at 360 and 390.** The header carried the brand, two buttons and the menu toggle,
   which overflowed by 126 to 156px. The action buttons now collapse into the disclosure menu below
   700px, and the brand sub-line is hidden there.
2. **Inline code breaking the layout at 320.** A long path in a paragraph pushed the document 19px
   wide. Inline `code` now wraps.
3. **Image aspect ratio.** Images carried `width` and `height` attributes while CSS set
   `width: 100%`, which distorted them. `height: auto` restores the ratio; Lighthouse
   `image-aspect-ratio` now passes.
4. **Touch targets.** Compact buttons were 38px tall. They are 40px everywhere and 44px below 700px, so no control is under 40px at any tested width.
5. **Heading order.** Footer headings were `h4` after `h2`, which failed `heading-order`. They are
   `h3` now, and accessibility scores 100.

## Extension side panel

The side panel is a Chrome side panel, not a page, so it was captured at 430x880, which is a wide
side panel. Findings:

- All eight tabs render and switch at 430px. Verified by clicking each one and reading the rendered
  text (`TEST_REPORT.md`).
- The tab strip is `overflowX: auto` with `minWidth: 56px` per tab, so at 430px the eighth tab sits
  outside the visible strip until it is scrolled. This is a real layout fault, it is visible in the
  screenshots on the landing page, and it is listed under known limits rather than hidden.
- The popup was captured at 340x250. Its content is a fixed 300px column, so it does not reflow.
