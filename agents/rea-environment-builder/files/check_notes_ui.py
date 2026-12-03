"""Exercise the bundled Notes fixture for https://github.com/nightly-labs/openbot."""

import unittest
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


FIXTURE = Path(__file__).with_name("notes.html")
SAVED_STATUS = "- status: Saved"


class NotesUITest(unittest.TestCase):
    def exercise(self, *, hidden_status: bool) -> None:
        html = FIXTURE.read_text(encoding="utf-8")
        if hidden_status:
            marker = '<p role="status"'
            self.assertEqual(html.count(marker), 1, "Expected one status to hide")
            html = html.replace(marker, '<p aria-hidden="true" role="status"')

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(offline=True, service_workers="block")
            requests = []
            context.on("request", lambda request: requests.append(request.resource_type))
            page = context.new_page()
            page.set_content(html)
            main = page.get_by_role("main")
            notes = main.get_by_role("listitem")
            saved_text = main.get_by_text("Saved", exact=True)
            expect(notes).to_have_text(["Example"])
            expect(main.get_by_text("1 note", exact=True)).to_be_visible()
            expect(saved_text).to_have_count(0)
            for cycle in (1, 2):
                with self.subTest(cycle=cycle):
                    main.get_by_role("button", name="Save", exact=True).click()
                    expect(notes).to_have_text(["Example", "Note 2"])
                    expect(main.get_by_text("2 notes", exact=True)).to_be_visible()
                    expect(saved_text).to_be_visible()
                    if hidden_status:
                        expect(main.get_by_role("status")).to_have_count(0)
                        with self.assertRaises(AssertionError):
                            expect(main).to_match_aria_snapshot(SAVED_STATUS, timeout=1000)
                    else:
                        expect(main).to_match_aria_snapshot(SAVED_STATUS)
                    main.get_by_role("button", name="Reset", exact=True).click()
                    expect(notes).to_have_text(["Example"])
                    expect(main.get_by_text("1 note", exact=True)).to_be_visible()
                    expect(saved_text).to_have_count(0)
            context.close()
            browser.close()
            self.assertEqual(requests, [], "The fixture attempted a page request")

    def test_saved_status_is_visible_and_in_accessibility_tree(self):
        self.exercise(hidden_status=False)

    def test_hidden_status_is_visible_but_fails_the_same_snapshot(self):
        self.exercise(hidden_status=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
