"""Exercise the bundled Notes fixture for https://github.com/nightly-labs/openbot."""

import unittest
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect, sync_playwright
try:
    from axe_playwright_python.sync_playwright import Axe
except ImportError as error:
    raise ImportError(
        "axe-playwright-python==0.1.10 is required alongside playwright for offline DOM accessibility audits."
    ) from error


SAVED_STATUS = "- status: Saved"
DETAILS_DESCRIPTION = "Example is the first note in this list."
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]
AXE_OPTIONS = {
    "runOnly": {"type": "tag", "values": AXE_TAGS},
    "resultTypes": ["violations"],
}


class OfflineFixtureTest(unittest.TestCase):
    def setUp(self):
        playwright = sync_playwright().start()
        self.addCleanup(playwright.stop)
        browser = playwright.chromium.launch()
        self.addCleanup(browser.close)
        context = browser.new_context(offline=True, service_workers="block")
        requests = []
        context.on("request", lambda request: requests.append(request.resource_type))
        self.addCleanup(self.assertEqual, requests, [], "The fixture attempted a page request")
        self.addCleanup(context.close)

        self.axe = Axe()
        self.page = context.new_page()
        fixture = Path(__file__).with_name(self.fixture_name)
        self.page.set_content(fixture.read_text(encoding="utf-8"))

    def run_axe(self):
        return self.axe.run(self.page, options=AXE_OPTIONS)

    def assert_no_axe_violations(self, state: str):
        results = self.run_axe()
        self.assertEqual(
            results.violations_count,
            0,
            f"Unexpected accessibility violations in {state}:\n{results.generate_report()}",
        )

    def assert_axe_violation(self, rule_id: str, *, impact: str, expected_nodes: int):
        results = self.run_axe()
        matches = [violation for violation in results.response["violations"] if violation["id"] == rule_id]
        self.assertEqual(
            len(matches),
            1,
            f"Expected rule {rule_id!r}, got:\n{results.generate_report()}",
        )
        violation = matches[0]
        self.assertEqual(violation["impact"], impact)
        self.assertEqual(len(violation["nodes"]), expected_nodes)
        return violation


class NotesUITest(OfflineFixtureTest):
    fixture_name = "notes.html"

    def setUp(self):
        super().setUp()
        self.main = self.page.get_by_role("main")
        self.notes = self.main.get_by_role("listitem")
        self.save = self.main.get_by_role("button", name="Save", exact=True)
        self.reset = self.main.get_by_role("button", name="Reset", exact=True)
        self.saved_text = self.main.get_by_text("Saved", exact=True)
        self.assert_initial_state()

    def assert_initial_state(self):
        expect(self.notes).to_have_text(["Example"])
        expect(self.main.get_by_text("1 note", exact=True)).to_be_visible()
        expect(self.saved_text).to_have_count(0)

    def assert_saved_state(self):
        expect(self.notes).to_have_text(["Example", "Note 2"])
        expect(self.main.get_by_text("2 notes", exact=True)).to_be_visible()
        expect(self.saved_text).to_be_visible()

    def exercise_clicks(self, *, hidden_status: bool):
        if hidden_status:
            self.main.get_by_role("status").evaluate("el => el.setAttribute('aria-hidden', 'true')")
        for cycle in (1, 2):
            with self.subTest(cycle=cycle):
                self.save.click()
                self.assert_saved_state()
                if hidden_status:
                    expect(self.main.get_by_role("status")).to_have_count(0)
                    with self.assertRaises(AssertionError):
                        expect(self.main).to_match_aria_snapshot(SAVED_STATUS, timeout=1000)
                else:
                    expect(self.main).to_match_aria_snapshot(SAVED_STATUS)
                self.reset.click()
                self.assert_initial_state()

    def tab_to_save_from_both_directions(self):
        keyboard = self.page.keyboard
        keyboard.press("Tab")
        expect(self.save).to_be_focused()
        keyboard.press("Tab")
        expect(self.reset).to_be_focused()
        keyboard.press("Shift+Tab")
        expect(self.save).to_be_focused()

    def test_saved_status_is_visible_and_in_accessibility_tree(self):
        self.exercise_clicks(hidden_status=False)

    def test_hidden_status_is_visible_but_fails_the_same_snapshot(self):
        self.exercise_clicks(hidden_status=True)

    def test_keyboard_reaches_save_activates_it_and_resets(self):
        self.tab_to_save_from_both_directions()
        self.page.keyboard.press("Enter")
        self.assert_saved_state()
        expect(self.main).to_match_aria_snapshot(SAVED_STATUS)
        self.page.keyboard.press("Tab")
        expect(self.reset).to_be_focused()
        self.page.keyboard.press("Enter")
        self.assert_initial_state()

    def test_save_removed_from_tab_order_still_accepts_clicks(self):
        self.save.evaluate("el => el.tabIndex = -1")
        self.page.keyboard.press("Tab")
        expect(self.reset).to_be_focused()
        self.page.keyboard.press("Shift+Tab")
        expect(self.save).not_to_be_focused()
        self.assert_initial_state()
        self.save.click()
        self.assert_saved_state()
        expect(self.main).to_match_aria_snapshot(SAVED_STATUS)

    def test_cancelled_enter_leaves_note_unsaved_despite_focus(self):
        self.save.evaluate("""el => el.addEventListener("keydown", event => {
            if (event.key === "Enter") event.preventDefault();
        })""")
        self.tab_to_save_from_both_directions()
        self.page.keyboard.press("Enter")
        expect(self.save).to_be_focused()
        self.assert_initial_state()
        self.save.click()
        self.assert_saved_state()
        expect(self.main).to_match_aria_snapshot(SAVED_STATUS)

    def open_details_with_keyboard(self):
        opener = self.main.get_by_role("button", name="Note details", exact=True)
        for button in (self.save, self.reset, opener):
            self.page.keyboard.press("Tab")
            expect(button).to_be_focused()
        self.page.keyboard.press("Enter")
        # A modal makes the rest of the page inert. Locate it from the page.
        dialog = self.page.get_by_role("dialog", name="Note details", exact=True)
        expect(dialog).to_be_visible()
        expect(dialog.get_by_role("button", name="Close", exact=True)).to_be_focused()
        return opener

    def dismiss_details_with_escape(self):
        self.page.keyboard.press("Escape")
        expect(self.page.locator("dialog")).to_be_hidden()
        status = self.main.get_by_role("status")
        expect(status).to_have_text("Details closed")
        expect(status).to_be_visible()

    def click_save_behind_details(self):
        self.open_details_with_keyboard()
        dialog = self.page.locator("dialog")
        # A modal hides background controls from role-based locators.
        save_box = self.page.locator("#save").bounding_box()
        dialog_box = dialog.bounding_box()
        self.assertIsNotNone(save_box, "Save must have a measurable position")
        self.assertIsNotNone(dialog_box, "Note details must have a measurable position")
        x = save_box["x"] + save_box["width"] / 2
        y = save_box["y"] + save_box["height"] / 2
        self.assertFalse(
            dialog_box["x"] <= x <= dialog_box["x"] + dialog_box["width"]
            and dialog_box["y"] <= y <= dialog_box["y"] + dialog_box["height"],
            "The Save point must be outside the open dialog",
        )
        self.page.mouse.click(x, y)
        expect(dialog).to_be_visible()
        return x, y

    def test_modal_details_blocks_a_background_save(self):
        point = self.click_save_behind_details()
        expect(self.page.locator("#notes li")).to_have_text(["Example"])
        expect(self.page.locator("#count")).to_have_text("1 note")
        expect(self.page.locator("#feedback")).to_have_text("")

        self.dismiss_details_with_escape()
        self.page.mouse.click(*point)
        self.assert_saved_state()

    def test_modeless_details_allows_a_background_save(self):
        # Change only this fixture's dialog so the same opener calls show().
        self.page.locator("dialog").evaluate("dialog => { dialog.showModal = dialog.show; }")
        self.click_save_behind_details()
        self.assert_saved_state()

    def assert_dialog_description_on_open(self, expected):
        self.open_details_with_keyboard()
        dialog = self.page.get_by_role("dialog", name="Note details", exact=True)
        expect(dialog.get_by_text(DETAILS_DESCRIPTION, exact=True)).to_be_visible()
        expect(dialog).to_have_accessible_description(expected)

    def test_dialog_exposes_the_visible_note_description(self):
        self.assert_dialog_description_on_open(DETAILS_DESCRIPTION)

    def test_broken_description_reference_leaves_the_paragraph_visible(self):
        self.page.locator("dialog").evaluate(
            "el => el.setAttribute('aria-describedby', 'missing-description')"
        )
        self.assert_dialog_description_on_open("")

    def test_escape_returns_focus_to_details_button(self):
        opener = self.open_details_with_keyboard()
        self.dismiss_details_with_escape()
        expect(opener).to_be_focused()

    def test_closed_dialog_can_still_send_focus_to_wrong_button(self):
        opener = self.open_details_with_keyboard()
        self.page.locator("dialog").evaluate("""dialog => dialog.addEventListener("close", () => {
            document.querySelector("#reset").focus();
        }, {once: true})""")
        self.dismiss_details_with_escape()
        expect(self.reset).to_be_focused()
        with self.assertRaises(AssertionError):
            expect(opener).to_be_focused(timeout=500)

    def test_dom_passes_offline_axe_audit_across_states(self):
        self.assert_no_axe_violations("notes initial")
        self.open_details_with_keyboard()
        self.assert_no_axe_violations("notes with Note details open")
        self.dismiss_details_with_escape()
        self.assert_no_axe_violations("notes after Escape")
        self.save.click()
        self.assert_saved_state()
        self.assert_no_axe_violations("notes after Save")
        self.reset.click()
        self.assert_initial_state()
        self.assert_no_axe_violations("notes after Reset")

    def test_hidden_focusable_save_still_works_but_fails_axe_audit(self):
        save_button = self.page.locator("#save")
        save_button.evaluate("el => el.setAttribute('aria-hidden', 'true')")
        expect(self.save).to_have_count(0)
        violation = self.assert_axe_violation("aria-hidden-focus", impact="serious", expected_nodes=1)
        self.assertEqual(violation["nodes"][0]["target"], ["#save"])

        self.page.keyboard.press("Tab")
        expect(save_button).to_be_focused()
        self.page.keyboard.press("Enter")
        expect(self.page.locator("#notes li")).to_have_text(["Example", "Note 2"])
        expect(self.page.locator("#count")).to_have_text("2 notes")
        expect(self.page.locator("#feedback")).to_have_text("Saved")

    def test_invalid_aria_live_passes_snapshot_but_fails_axe_audit(self):
        self.page.locator("#feedback").evaluate("el => el.setAttribute('aria-live', 'true')")
        self.save.click()
        self.assert_saved_state()
        expect(self.main).to_match_aria_snapshot(SAVED_STATUS)
        violation = self.assert_axe_violation("aria-valid-attr-value", impact="critical", expected_nodes=1)
        self.assertEqual(violation["nodes"][0]["target"], ["#feedback"])

    def test_unlabelled_dialog_button_receives_focus_but_fails_axe_audit(self):
        close_button = self.page.locator("dialog button")
        close_button.evaluate("el => { el.textContent = ''; }")
        self.page.get_by_role("button", name="Note details", exact=True).click()
        expect(self.page.locator("dialog")).to_be_visible()
        expect(close_button).to_be_focused()
        self.assert_axe_violation("button-name", impact="critical", expected_nodes=1)


class ArchiveKeyboardTest(OfflineFixtureTest):
    fixture_name = "notes-archive.html"

    def archive_with_keyboard(self):
        opener = self.page.get_by_role("button", name="Archive Tide pool", exact=True)
        dialog = self.page.get_by_role("dialog", name="Archive Tide pool?", exact=True)
        cancel = dialog.get_by_role("button", name="Cancel", exact=True)
        status = self.page.get_by_role("status")
        key = self.page.keyboard.press

        key("Tab")
        expect(opener).to_be_focused()
        key("Enter")
        expect(cancel).to_be_focused()
        key("Escape")
        expect(dialog).to_be_hidden()
        expect(opener).to_be_focused()
        expect(status).to_have_text("Ready")

        key("Enter")
        expect(cancel).to_be_focused()
        key("Tab")
        expect(dialog.get_by_role("button", name="Confirm archive")).to_be_focused()
        key("Enter")
        expect(dialog).to_be_hidden()
        expect(self.page.locator("#archive")).to_have_count(0)
        expect(self.page.get_by_role("listitem")).to_have_text(["Open Dune survey"])
        expect(status).to_have_text("Tide pool archived")

    def test_enter_opens_the_next_note_after_archive(self):
        self.archive_with_keyboard()
        expect(self.page.get_by_role("button", name="Open Dune survey")).to_be_focused()
        self.page.keyboard.press("Enter")
        expect(self.page.get_by_role("status")).to_have_text("Dune survey opened")

    def test_missing_focus_transfer_leaves_enter_without_a_target(self):
        next_note = self.page.get_by_role("button", name="Open Dune survey")
        # Disable just the programmatic focus transfer on this copy of the fixture.
        next_note.evaluate("button => { button.focus = () => {}; }")
        self.archive_with_keyboard()
        expect(next_note).not_to_be_focused()
        expect(self.page.locator("body")).to_be_focused()
        self.page.keyboard.press("Enter")
        expect(self.page.get_by_role("status")).to_have_text("Tide pool archived")

    def test_archive_fixture_passes_offline_axe_audit_across_states(self):
        self.assert_no_axe_violations("archive initial")
        self.page.keyboard.press("Tab")
        self.page.keyboard.press("Enter")
        dialog = self.page.get_by_role("dialog", name="Archive Tide pool?", exact=True)
        expect(dialog).to_be_visible()
        self.assert_no_axe_violations("archive dialog open")
        self.page.keyboard.press("Tab")
        self.page.keyboard.press("Enter")
        expect(dialog).to_be_hidden()
        self.assert_no_axe_violations("archive after confirm")

    def test_undersized_adjacent_buttons_pass_keyboard_flow_but_fail_target_size(self):
        self.page.add_style_tag(
            content="li + li { margin-top: 0 !important; } button { height: 21px !important; min-height: 0 !important; padding: 0 !important; }"
        )
        violation = self.assert_axe_violation("target-size", impact="serious", expected_nodes=2)
        targets = [node["target"][0] for node in violation["nodes"]]
        self.assertCountEqual(targets, ["#archive", "#next-note"])

        self.archive_with_keyboard()
        expect(self.page.get_by_role("button", name="Open Dune survey")).to_be_focused()
        self.page.keyboard.press("Enter")
        expect(self.page.get_by_role("status")).to_have_text("Dune survey opened")


class NoteReflowTest(OfflineFixtureTest):
    fixture_name = "notes-reflow.html"

    def check_open_action(self, width, *, disable_wrap=False, clipped=False):
        self.page.set_viewport_size({"width": width, "height": 720})
        if disable_wrap:
            self.page.add_style_tag(content=".note-row { flex-wrap: nowrap; }")
        button = self.page.get_by_role("button", name="Open note", exact=True)
        status = self.page.get_by_role("status")
        expect(status).to_have_text("Ready")
        expect(button).to_be_visible()
        self.assertEqual(self.page.evaluate("document.documentElement.scrollWidth"), width)
        self.assert_no_axe_violations(f"survey notebook at {width}px, disable_wrap={disable_wrap}")

        box = button.bounding_box()
        self.assertIsNotNone(box)
        hits_button = button.evaluate("""button => {
            const rect = button.getBoundingClientRect();
            const hit = document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2);
            return button.contains(hit);
        }""")
        if clipped:
            self.assertGreaterEqual(box["x"], width)
            self.assertFalse(hits_button)
            with self.assertRaises(PlaywrightTimeoutError):
                button.click(timeout=1000)
            expect(status).to_have_text("Ready")
        else:
            self.assertGreaterEqual(box["x"], 0)
            self.assertLessEqual(box["x"] + box["width"], width)
            self.assertTrue(hits_button)
            button.click()
            expect(status).to_have_text("Note opened")

        wrap = "nowrap" if disable_wrap else "wrap"
        print(
            f"viewport={width}x720 wrap={wrap} button_bounds={box} "
            f"center_hits_button={hits_button} status={status.inner_text()!r}"
        )

    def test_wide_open(self):
        self.check_open_action(1280)

    def test_narrow_open(self):
        self.check_open_action(320)

    def test_wide_open_without_wrapping(self):
        self.check_open_action(1280, disable_wrap=True)

    def test_narrow_control_clips_the_open_button(self):
        self.check_open_action(320, disable_wrap=True, clipped=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
