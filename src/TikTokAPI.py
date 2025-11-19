from playwright.sync_api import sync_playwright

class TikTokAPI:
   def __init__(self):
      with sync_playwright() as pw:
         browser = pw.chromium.launch(headless=False)
         page = browser.new_page()
         page.goto("http://tiktok.com/messages?lang=en")
         page.wait_for_timeout(5000)

# test the implementation
if __name__ == "__main__":
   api = TikTokAPI()