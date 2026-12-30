# Self-authored fixture and AgentEnv coverage

Example case `help-start`. A self-authored mock help page starts with its help panel closed. Press the fixture's help toggle and expect the status text to read “Help open.” Reopen a clean fixture state for each recorded comparison. Use comparable prerecorded step IDs and viewport settings.

Paths and uppercase ID placeholders below are illustrative. Substitute the exact supplied absolute REA-host path and the actual IDs returned by REA.

`inspect_web_network_capture` arguments

```json
{
  "capture_path": "/fixtures/help-start-synthetic.har",
  "format": "har",
  "detail": "summary"
}
```

`export_environment_bundle` arguments

```json
{
  "source": {
    "kind": "retained-evidence",
    "evidence_id": "HAR_PARENT_EVIDENCE_ID"
  },
  "output_directory": "/review/help-start-preview",
  "name": "help-start",
  "dry_run": true
}
```

Point `source` to the complete retained HAR or compatible browser-scenario Evidence from the self-authored fixture. Verify that the capture contains only synthetic data before export because the bundle copies the complete capture, including response bodies. Choose a new destination whose parent exists. Preview the export and inspect its coverage before writing the bundle.

## Export an original web fixture

For a wholly synthetic recording of your own Notes UI, build a local environment from the admitted HAR. The command reads the saved file offline. Use a new output directory. Review the exported file inventory and the supported reads and writes. Record the folder digest or per-file digests before QA runs a case. [REA AgentEnv quickstart](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments-quickstart.md).

```sh
rea environment-build ./notes-fixture.har ./notes-fixture-env --name notes-fixture --json
```

For example, a recording that contains only the initial list can witness its synthetic note. Saving a second note needs its own observed write and read-back. Record the Save case as unknown if the export withholds it. A package build and a successful AgentEnv smoke task establish different results. [Export format and coverage](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments.md).

For visual QA, use the existing self-verifying PNG artifacts from comparable fixture recordings with `compare_web_screenshots`. Supply complete `before` and `after` image artifacts, with bytes, media type, SHA-256 and encoded data intact. Keep pixel differences separate from assertion outcomes and unknown behavior.

## Synthetic Notes preflight

Save this example as `notes-fixture.har` in a scratch directory on the REA host. The request and response are hand-authored sample data for one fictional Notes list. The reserved `.invalid` hostname is part of the recording.

```json
{
  "log": {
    "version": "1.2",
    "creator": { "name": "Synthetic Notes fixture", "version": "1" },
    "entries": [
      {
        "startedDateTime": "2000-01-01T00:00:00.000Z",
        "time": 1,
        "request": {
          "method": "GET",
          "url": "https://notes.example.invalid/api/notes",
          "httpVersion": "HTTP/1.1",
          "cookies": [],
          "headers": [],
          "queryString": [],
          "headersSize": -1,
          "bodySize": 0
        },
        "response": {
          "status": 200,
          "statusText": "OK",
          "httpVersion": "HTTP/1.1",
          "cookies": [],
          "headers": [{ "name": "Content-Type", "value": "application/json" }],
          "content": {
            "size": 31,
            "mimeType": "application/json",
            "text": "[{\"id\":\"n1\",\"title\":\"Example\"}]"
          },
          "redirectURL": "",
          "headersSize": -1,
          "bodySize": 31
        },
        "cache": {},
        "timings": { "send": 0, "wait": 1, "receive": 0 }
      }
    ]
  }
}
```

Run the installed REA CLI from that directory. The preview reads the file offline and emits the build report without creating the bundle directory. [REA offline build and coverage report](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments-quickstart.md#2-or-build-from-a-saved-recording).

```sh
rea environment-build ./notes-fixture.har ./notes-fixture-env --name notes-fixture --dry-run --json
```

Expect `coverage.reads.state` to be `1` and both `coverage.writes.served` and `coverage.writes.withheld` to be empty. The capture contains one Notes list response with a note titled `Example` and contains no write attempts. Mark visible count, Save and reset as unverified until the original UI fixture supplies those observations. If the preview succeeds, run the export command above and check the emitted files against the report before handing the result to QA. Record the REA version, input digest, coverage and bundle-file check.

## Check the Notes web interface

The team ZIP installs `notes.html`, `notes-archive.html`, `notes-reflow.html` and `check_notes_ui.py` together in Linden's `imported/` directory. When installing the skill alone, take all four files from `agents/rea-environment-builder/files/` at the same team tag. Give Themis their SHA-256 digests and the expected states below before sharing your results.

| Action | Visible result | Accessibility check |
| --- | --- | --- |
| Open | One item named Example and a count of 1 note | Save and Reset are available by button role and name |
| Save | Example, Note 2, a count of 2 notes and the text Saved | The main region matches the ARIA snapshot `- status: Saved` |
| Reset | Only Example remains, the count is 1 note and Saved clears | Save can be exercised again from the restored state |

Use Python 3.11 or later with Playwright 1.59.0, its matching Chromium headless shell, and `axe-playwright-python` 0.1.10 (which bundles `axe-core` v4.14.1 for offline `page.evaluate()` injection). Prepare them in a dedicated environment before the offline run. Linux also requires the Chromium system libraries. [Playwright Python release](https://github.com/microsoft/playwright-python/releases/tag/v1.59.0) · [Browser installation](https://playwright.dev/python/docs/browsers#chromium-headless-shell) · [axe-playwright-python](https://github.com/pamelafox/axe-playwright-python).

```sh
python -m pip install playwright==1.59.0 axe-playwright-python==0.1.10
python -m playwright install --only-shell chromium
```

In the directory containing the four reviewed files, run the bundled check. The test loads the authored HTML in memory in an offline browser context. It requires zero page requests.

```sh
python -B check_notes_ui.py
```

Expect 23 passing tests. The two click tests exercise Save and Reset twice. The second fixture variant sets `aria-hidden="true"` on the status in memory. Its Saved text must remain visible and the same ARIA assertion must reject it. A passing control means the test detected that specific regression. If Chromium or Playwright is unavailable, record the case as unverified. Report the browser and Playwright versions with the four file digests. The snapshot covers this browser's exposed role and text. Screen-reader announcements, HAR replay and Linux desktop export each require their own evidence. [ARIA snapshot assertions](https://playwright.dev/python/docs/aria-snapshots).

### Open a long-titled note at 320 CSS pixels

In `notes-reflow.html`, a long survey title shares a row with **Open note**. Open a fresh fixture for each case. Set a 720 CSS pixel viewport height, choose the width below and check the initial `Ready` status. In the control, change only the row's `flex-wrap` to `nowrap` in memory.

| Viewport width | Original row | No-wrap control |
| --- | --- | --- |
| 1280 CSS pixels | Click opens the note | Click opens the note |
| 320 CSS pixels | Button wraps below the title and click opens the note | Button lies beyond the right edge, click times out and status stays `Ready` |

Record the button bounds, the target under its center, and the status after a normal pointer click. The root scroll width equals the viewport width and the configured axe audit reports zero violations in all four cases. The clipped button still passes Playwright's visibility check. Accept this action only when the user can reach it and the status changes to `Note opened`. The exercise measures Chromium at the stated viewport sizes. Browser zoom, other actions and overall WCAG conformance require separate evidence. [WCAG 2.2 Reflow criterion](https://github.com/w3c/wcag/blob/1dfe1647bdecf32fb4f76b9ce1cc33139505630c/guidelines/sc/21/reflow.html)

### Keyboard checks

Start each case with a fresh page showing only `Example`. Send keys through the page keyboard so that Chromium chooses the focused element. Check the focused button after each navigation step. A locator's `press()` focuses its target and can mask a missing tab stop. [Playwright keyboard](https://playwright.dev/python/docs/api/class-keyboard#keyboard-press) · [Locator.press](https://playwright.dev/python/docs/api/class-locator#locator-press).

| Fixture in memory | Keys | Expected observations |
| --- | --- | --- |
| Original | Tab, Tab, Shift+Tab, Enter | Focus visits Save, Reset, Save. Enter adds exactly `Note 2`, shows `2 notes` and exposes `Saved` under the status role. Tab to Reset and press Enter to restore the initial state. |
| Save has `tabindex="-1"` | Tab, Shift+Tab | The first Tab lands on Reset. Moving back misses Save. The list still contains only Example. |
| Save cancels Enter's default action | Same keys as the original through Enter | Focus visits Save, Reset, Save. Enter leaves one note and no Saved message. |

After recording the keyboard observations in each altered fixture, click Save as a control. Both clicks must add the note and expose the status. Give QA the focus sequence, list contents and page request count for each case.

### Dialog focus after Escape

From a fresh page, press Tab three times to reach Note details, then press Enter. The dialog opens with focus on Close. Press Escape. Confirm that the dialog is hidden, the visible status reads `Details closed`, and Note details has keyboard focus again.

In the control, an in-memory close handler focuses Reset. Both variants close the dialog and show the same status. The focus assertion must fail on the control, and Reset must actually have focus. Report the focused button along with the visible outcome. In this fixture, the original opener remains available throughout. [W3C modal dialog keyboard interaction](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/#keyboard-interaction) · [Web Platform Tests for focus after closing a dialog](https://github.com/web-platform-tests/wpt/blob/fd8f390197e119689114a49aa8e29fa2d94bbbcd/html/semantics/interactive-elements/the-dialog-element/focus-after-close.html).

### Keyboard focus after archiving a note

Start each run with a fresh copy of `notes-archive.html`. Tab to Archive Tide pool and press Enter. Cancel has focus. Press Escape and verify that Archive Tide pool regains focus and the status still reads `Ready`. Open the dialog again, Tab to Confirm archive and press Enter. The dialog closes, the Tide pool row disappears and the status reads `Tide pool archived`.

| Fixture | Focus after confirmation | Status after the next Enter |
| --- | --- | --- |
| Original | Open Dune survey, the next row's button | Dune survey opened |
| In-memory control with the next button's programmatic focus disabled | Page body in the tested Chromium shell | Tide pool archived |

Send the final Enter through the page keyboard. Record the focused element and the resulting status separately. The next row is the chosen destination for this two-note workflow. [W3C guidance when the invoking element disappears](https://github.com/w3c/aria-practices/blob/457f47a33e274b84c9965cd79615975d4282438a/content/patterns/dialog-modal/dialog-modal-pattern.html#L96-L103).

### Accessible description on opening Note details

Open the dialog with the keyboard. Its accessible name is `Note details` and focus is on Close. Read the visible paragraph, then check the dialog with Playwright's `to_have_accessible_description()`. This fixture uses one short sentence as the description. [W3C guidance for modal dialogs](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/#roles_states_properties) · [Playwright description assertion](https://playwright.dev/python/docs/api/class-locatorassertions#locator-assertions-to-have-accessible-description).

| Fixture | Visible paragraph | Expected accessible description |
| --- | --- | --- |
| Bundled Notes | Example is the first note in this list. | Example is the first note in this list. |
| In-memory copy with `aria-describedby` pointing to a missing ID | Example is the first note in this list. | Empty string |

Record the visible text and the computed description separately. A claim about spoken output requires a test with the specific screen reader.

### Background Save while details are open

Open Note details on a fresh page. Locate the center of the Save button and check that it lies outside the dialog. Send a mouse click at those coordinates so Chromium chooses the target. Read the underlying list, count and feedback by element ID while the modal keeps the background out of the accessibility tree. [Web Platform Tests for mouse events behind a modal](https://github.com/web-platform-tests/wpt/blob/42ed0e2b4f3b27a38d8037e5c913a772ee714e25/html/semantics/interactive-elements/the-dialog-element/modal-dialog-blocks-mouse-events.html).

| Fixture and action | Dialog | Expected Notes state |
| --- | --- | --- |
| Original, click Save's position | Open | Only `Example`, count `1 note`, empty feedback |
| Original, press Escape and click the same point | Closed | `Example` and `Note 2`, count `2 notes`, feedback `Saved` |
| Fresh in-memory control using `show()`, click Save's position | Open | `Example` and `Note 2`, count `2 notes`, feedback `Saved` |

The second click confirms that the first click targeted a working Save location. The control demonstrates the unintended write when the dialog allows interaction with the background.

### Full-DOM accessibility audit with axe-core

Run `Axe().run(page, options=...)` in the same offline Chromium context (`offline=True`, `service_workers="block"`, `requests == []`) with a fresh page per case and tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`, and `best-practice`. `axe-playwright-python` 0.1.10 (MIT) embeds `axe-core` v4.14.1 (MPL-2.0) locally and injects it into the page without network calls. Sweep every interactive state of `notes.html` (initial, after `Save`, after `Reset`, `Note details` open, after `Escape`) and `notes-archive.html` (initial, `Archive Tide pool?` open, after `Confirm archive`) and expect `0` violations. `notes-archive.html` keeps `min-height: 24px` and vertical list spacing (`li + li { margin-top: 8px; }`) so adjacent buttons meet WCAG 2.2 Target Size (Minimum). [axe-core v4.14.1](https://github.com/dequelabs/axe-core/releases/tag/v4.14.1) · [W3C Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).

| Fixture control | Behavioral or snapshot result | Expected `axe-core` finding |
| --- | --- | --- |
| `notes-archive.html` styled at `21 px` height with `0 px` list gap | Full Escape, confirmation and next-note Enter flow passes | `target-size` (`serious`, `2` nodes: `#archive`, `#next-note`) |
| `notes.html` `#save` with `aria-hidden="true"` | Tab reaches `#save` and Enter still saves `Note 2` | `aria-hidden-focus` (`serious`, `1` node: `#save`) |
| `notes.html` `#feedback` with `aria-live="true"` after `Save` | `to_match_aria_snapshot("- status: Saved")` still passes | `aria-valid-attr-value` (`critical`, `1` node: `#feedback`) |
| `notes.html` open dialog `Close` button with empty text | Dialog opens with focus on that button | `button-name` (`critical`, `1` node) |

Automated DOM rule checks supplement behavioral keyboard and pointer assertions; screen-reader speech still requires screen-reader testing.

Sources. [export_environment_bundle schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/environmentToolContracts.ts#L11), [compare_web_screenshots schema](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/src/contracts/browserToolContracts.ts#L350), and [REA AgentEnv documentation](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments.md).

[OpenBot agent import documentation](https://github.com/nightly-labs/openbot/blob/main/docs/architecture/agents.md#agent-import).
