"""Browser check of the drawing editor (Chrome + Playwright).

Needs a running site and a Draft Product Design. Environment: BOQ_URL (default http://localhost:8000), BOQ_USER
(default Administrator), BOQ_PWD, BOQ_DESIGN. It splits the panel in three, drags a mullion and prints the divider
positions before and after. Nothing is saved.
"""
import os

from playwright.sync_api import sync_playwright

URL = os.environ.get("BOQ_URL", "http://localhost:8000")

with sync_playwright() as p:
	browser = p.chromium.launch(args=["--no-sandbox"])
	page = browser.new_page(viewport={"width": 1400, "height": 1000})
	page.request.post(URL + "/api/method/login", data={"usr": os.environ.get("BOQ_USER", "Administrator"), "pwd": os.environ["BOQ_PWD"]})
	page.goto(URL + "/desk/product-design/" + os.environ["BOQ_DESIGN"])
	page.wait_for_selector(".boq-drawing svg", timeout=30000)

	def positions():
		return page.evaluate("[...document.querySelectorAll('.boq-drawing .divider')].map(e => e.getAttribute('x') || e.getAttribute('y'))")

	page.click(".boq-drawing .panel")
	page.wait_for_selector(".modal.show")
	page.click("text=Split…")
	page.wait_for_timeout(1000)
	page.fill(".modal.show [data-fieldname=parts] input", "3")
	page.get_by_role("button", name="Split", exact=True).last.click()
	page.wait_for_timeout(3000)

	before = positions()
	box = page.query_selector(".boq-drawing .divider:not([data-fixed])").bounding_box()
	x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
	page.mouse.move(x, y)
	page.mouse.down()
	page.mouse.move(x + 40, y, steps=8)
	page.mouse.up()
	page.wait_for_timeout(3000)
	after = positions()
	print("before", before, "after", after)
	assert before != after, "divider did not move"
	browser.close()
