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

6. **Sticky header over body text.** The header was translucent, so text scrolled through it as a
   ghost. It now paints an opaque base colour with a copy of the page gradients and a border, and
   sections carry `scroll-margin-top`. Verified by `landing/scripts/check-overlap.mjs`: the header
   band is pixel-identical at twelve scroll offsets in five viewports, and the same script fails on
   a build with the old translucent rule, which is the control for the check.

## Extension side panel

The side panel is a Chrome side panel, not a page, so it was captured at 430x880, which is a wide
side panel. Findings:

- All eight tabs render and switch at 430px. Verified by clicking each one and reading the rendered
  text (`TEST_REPORT.md`).
- The tab strip overflowed at 430px (`overflowX: auto`, `minWidth: 56px` per tab), so the eighth tab
  sat outside the visible strip until it was scrolled. That was a real layout fault.
- **Fixed.** Tabs are now `flex: 1 1 0` with `minWidth: 0`, 14px icons and 9px labels, and the strip
  no longer scrolls. Measured with a Playwright script at three widths: at 430, 380 and 340px all
  eight tabs render, `strip.scrollWidth - strip.clientWidth` is 0, and the last tab's right edge
  (405 / 355 / 315px) sits inside the panel (415 / 365 / 325px). The build used is the local Plasmo
  build, not a deployment; the extension is not published.
- The popup was captured at 340x250. Its content is a fixed 300px column, so it does not reflow.

## Touch targets: correcting an earlier claim

An independent harness reported TeamOS as zero of twelve viewports clean on touch targets while this
report claimed no control under 40px. The harness was right and this report was wrong.

**Why.** The earlier check measured only `button` and `a.btn`. The page has 31 interactive elements at
mobile and 38 at desktop. The missing ones were plain anchors and inputs: six checklist checkboxes at
14x14, seven footer links at 16px tall, six desktop nav links at 23px, three feed title links at 16px,
and the brand link at 30px.

**Measured on the live build `e5eeae8`** with selector `a[href], button, input:not([type=hidden]),
select, textarea, [role=button], [tabindex]:not([tabindex="-1"])`:

| Viewport | Interactive | Under 24px | Under 40px | Under 44px |
| --- | --- | --- | --- | --- |
| 320x568 | 31 | 13 | 18 | 20 |
| 390x844 | 31 | 13 | 18 | 20 |
| 768x1024 | 33 | 16 | 17 | 26 |
| 1024x768 | 38 | 22 | 23 | 31 |
| 1440x900 | 38 | 22 | 23 | 31 |
| 1920x1080 | 38 | 22 | 23 | 31 |

**Fixed in `abd6291`**: nav, footer, brand and feed links are 44px tall, mobile menu rows and the
toggle are 44px, and each checklist row is a 44px label around a 24x24 checkbox. Re-measured at all
twelve viewports on the fixed build: 0 elements under 24px everywhere; the only sub-40px elements are
the six 24x24 checkboxes, each inside a 44px label that is the real click target.

**Not yet live.** The fix is committed but not deployed: the Vercel deployment allowance is exhausted
again, so production still serves `e5eeae8`. Until a build lands the harness will keep reporting the
first table, correctly.

## Side panel, task due dates, 14 December 2026

The Tasks view was captured from the real unpacked extension at 430x880 and 360x800, with an
overdue task, one due today and one due later. Both widths were inspected as images, not inferred
from the DOM.

The first attempt overflowed: the create row put the title input, the date input and the Create
button on one line, which pushed the button past the right edge at 430 and produced a horizontal
scrollbar. The row was split into two and re-captured; at 360 the date input and button still fit
side by side with the task rows and the red "Was due" pill intact.

## Side panel, task comments, 14 December 2026

The expanded task view with a posted comment was captured from the real extension at 430x880 and
360x800 and inspected as an image. At both widths the author line, the comment body, the input and
the Post button fit without overflow, and the checklist above them stays legible.

## Side panel, notifications, 14 December 2026

The Home tab with three notifications, including a duplicate explanation, was captured from the
real extension at 430x880 and inspected as an image: cards stack, the Mark read action sits on the
right, the caveat wraps to two lines, and nothing overflows. Not captured at 360 for this view.

## Side panel, shared-item visibility, 14 December 2026

The Feed tab with one private item and two workspace items was captured from the real extension at
430x880 and inspected: the private row carries an amber pill and a "Share with workspace" control,
the others carry "Make private", the notice sits under the share box, and nothing overflows.

## Side panel, first-run onboarding, 14 December 2026

The onboarding card was captured from the real extension on a fresh profile at 430x880 and inspected:
the three numbered steps wrap cleanly, the Got it button sits left-aligned under them, and the
dashboard below is not pushed out of place. Dismissal and the reload after it were checked in the
same run.

## Side panel, workspace settings, 14 December 2026

The Team tab with the settings block was captured from the real extension at 430x880 after a rename
through the UI: the name input holds the new value, Save sits below it, and "Saved" appears beside
it. The member cards above show the signed-in account with its You badge, which is the identity fix
rather than a coincidence.

## Side panel, saved collections, 14 December 2026

The Feed tab with a named collection and a starred item was captured from the real extension at
430x880 and inspected: the Saved block sits above the share box with its count, the collection name
and the item with a Remove action, and the row below shows ★ Saved next to the visibility control.
