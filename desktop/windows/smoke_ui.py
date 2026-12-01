import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(sys.argv[1],wait_until='networkidle',timeout=60000)
    page.get_by_text('Ph\u1ea7n m\u1ec1m x\u1ebfp TKB t\u1ef1 \u0111\u1ed9ng',exact=False).first.wait_for(state='visible',timeout=30000)
    page.wait_for_timeout(1500)
    assert not errors, errors
    assert not page.get_by_text('Giao di\u1ec7n g\u1eb7p l\u1ed7i',exact=True).count(), 'Error boundary visible'
    browser.close()
