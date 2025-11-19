# playwright_tiktok_web.py
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
import logging
import os
import time
import re
import pyotp
import random
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler

# Exceptions (same as original)
class WaitAndClickException(Exception):
    pass

class WaitException(Exception):
    pass

def convert_to_int(value):
    value = value.strip()
    multiplier = 1
    if value.endswith('K'):
        multiplier = 1000
        value = value[:-1]
    elif value.endswith('M'):
        multiplier = 1000000
        value = value[:-1]
    elif value.endswith('B'):
        multiplier = 1000000000
        value = value[:-1]
    return int(float(value) * multiplier)

def initialize_log(name_of_log, debug=False):
    log_dir = f'./log/{name_of_log}'
    if not os.path.isdir(log_dir):
        os.makedirs(log_dir)

    logger = logging.getLogger(name_of_log)
    logger.setLevel(logging.DEBUG)

    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

    normal_log_file = os.path.join(log_dir, f"{name_of_log}.log")
    file_handler = logging.FileHandler(normal_log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG if debug else logging.INFO)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    debug_log_file = os.path.join(log_dir, f"{name_of_log}-debug.log")
    debug_file_handler = RotatingFileHandler(debug_log_file, maxBytes=1*1024*1024, backupCount=5, encoding='utf-8')
    debug_file_handler.setLevel(logging.DEBUG)
    debug_file_handler.setFormatter(formatter)
    logger.addHandler(debug_file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.DEBUG if debug else logging.INFO)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    return logger

# Locators (kept as XPaths like original)
LOCATORS = {
    "PROFILE_user-more_3_dots": '//div[@role="button" and @aria-label="Actions" and @data-e2e="user-more"]',
    "PROFILE_MORE_send_message": '//p[text()="Send message"]',
    "PROFILE_profile_not_found": '//p[text()="Couldn\'t find this account"]',
    "DM_input_box": '//div[@aria-label="Send a message..." and @role="textbox"]',
    "DM_send_button": '//div//*[@role="button" and @data-e2e="message-send"]',
    "DM_previous_msg": '//div[@data-e2e="chat-item"]',
    "DM_WARN": "//div[@data-e2e='dm-warning']//*[@xmlns='http://www.w3.org/2000/svg']",
    "DM_WARN_too_fast": "//div[text()='You are sending messages too fast. Take a rest.']",
    "DM_WARN_only_friends": "//div[text()='Only friends can send messages to each other']",
    "DM_WARN_privacy_settings": '//div[text()="Cannot send messages due to this user\'s privacy settings"]',
    "DM_WARN_privacy_settings_new": '//div[text()="This user is unable to receive your message due to this user\'s privacy settings"]',
    "DM_WARN_account_suspended": '//div[text()="The account you are trying to contact has been suspended and may not be able to receive your message."]',
    "DM_WARN_account_violated": '//div[text()="This account can\'t send or receive messages due to multiple Community Guidelines violations."]',
    "DM_WARN_privacy_settings_new_new": '//div[text()="The message couldn’t be sent due to receiver’s settings. We will resend the message once they update their permission."]',
    "DM_WARN_draft_violated_new": '//*[text()="This message violated our Community Guidelines. We restrict certain content and actions to protect our community. If you believe this was a mistake, tap "]',
    "DM_WARN_temporary_ban": '//*[text()="Due to multiple Community Guideline violations, you’re temporarily prevented from sending and receiving messages. View details in your app notifications."]',
    "DM_WARN_draft_violated": '//*[text()="This message violated our Community Guidelines. We restrict certain content and actions to protect our community. If you believe this was a mistake, tap"]',
    "DM_WARN_account_ban": '//*[text()="This account can’t send or receive messages due to multiple Community Guidelines violations."]',
    "DM_WARN_limit_reached": '//*[text()="Chat messages limit reached. You will not be able to send messages to this user."]',
    "SEARCH_no_more_results": '//div[text()="No more results"]',
    "SEARCH_user_container": '//div[@data-e2e="search-user-container"]',
    "SEARCH_user_container_href": './/a[@data-e2e="search-user-info-container"]',
    "SEARCH_user_followers": './/span[@data-e2e="search-follow-count"]',
    "INFO_followers": './/strong[@title="Followers" and @data-e2e="followers-count"]',
    "INFO_likes": './/strong[@title="Likes" and @data-e2e="likes-count"]',
    "CAPTCHA_exist": './/div[@role="dialog"]//div//div//a//span[text()="Report a problem"]',
    "LOGIN_email_or_username": './/input[@placeholder="Email or username"]',
    "LOGIN_password": './/input[@placeholder="Password"]',
    "LOGIN_2fa_otp":"//p[text()='Use the code from your authenticator app to verify your account.']",
    "LOGIN_2fa_mail":"//p[contains(text(),'Your code was emailed to ')]",
    "LOGIN_2fa_input": './/input[@placeholder="Enter 6-digit code"]',
    "LOGIN_2fa_submit": ".//button[@type='submit' and text()='Next']",
    "LOGIN__submit": ".//button[@type='submit' and text()='Log in']",
    "COOKIES_decline": ".//button[@text='Decline all']"
}

# ensure_logged decorator adapted for Playwright
def ensure_logged(func):
    def wrapper(self, *args, **kwargs):
        if getattr(self, "page", None) is None:
            self.logger.info("page not active, initializing browser")
            self._init_driver()
        if not self.is_logged:
            self.logger.info("login not active, performing login")
            self.login()
        return func(self, *args, **kwargs)
    return wrapper

class Session:
    def __init__(self, profile_name=None, username=None, password=None, token=None, proxy=None, browser_executable_path=None, driver_executable_path=None, debug=False):
        self.profile_name = profile_name
        self.username = username
        self.password = password
        self.token = token
        self.is_logged = False
        self.proxy = proxy
        self.is_business = False
        self.logger = initialize_log(profile_name or "tiktok_playwright", debug)
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.browser_executable_path = browser_executable_path
        self.driver_executable_path = driver_executable_path

    def _init_driver(self):
        # start playwright and create browser/context/page
        self.playwright = sync_playwright().start()

        chromium = self.playwright.chromium

        user_data_dir = None
        if not os.path.exists(f"{os.getcwd()}/profiles"):
            os.makedirs(f"{os.getcwd()}/profiles")
        if self.profile_name:
            user_data_dir = f"{os.getcwd()}/profiles/{self.profile_name}"

        launch_args = {
            "headless": False,
        }

        # if you want to use an explicit browser executable (Chromium path)
        if self.browser_executable_path:
            launch_args["executable_path"] = self.browser_executable_path

        # proxy support
        context_args = {}
        if self.proxy:
            context_args["proxy"] = {"server": self.proxy}

        # Create persistent context if profile specified (to keep cookies, localStorage)
        if user_data_dir:
            self.context = chromium.launch_persistent_context(user_data_dir=user_data_dir, **launch_args, **context_args)
        else:
            self.browser = chromium.launch(**launch_args)
            self.context = self.browser.new_context(**context_args)

        # default page
        pages = self.context.pages
        if pages:
            self.page = pages[0]
        else:
            self.page = self.context.new_page()

        # standard settings
        self.page.set_default_timeout(10000)  # 10s default
        self.page.set_default_navigation_timeout(20000)  # 20s nav default

        return self.page

    # Utility: wait for an element (xpath); returns locator
    def __wait(self, xpath, time_to_wait=5):
        self.logger.debug(f'__wait() - xpath: {xpath}, time: {time_to_wait}')
        try:
            locator = self.page.locator(f'xpath={xpath}')
            locator.wait_for(state="attached", timeout=int(time_to_wait*1000))
            return locator
        except PlaywrightTimeoutError as e:
            self.logger.debug(f"Could not wait for element: {xpath}")
            # Check captcha presence
            if self.__is_element_present(LOCATORS["CAPTCHA_exist"], 0):
                self.logger.warning("Found Captcha, please complete it and press Enter")
                input("Found Captcha - press Enter when done")
                return self.__wait(xpath, time_to_wait)
            raise WaitException(f"Stopping execution due to failure in waiting for element: {xpath}") from e

    def __wait_for_all(self, xpath, time_to_wait=5):
        self.logger.debug(f'__wait_for_all() - xpath: {xpath}, time: {time_to_wait}')
        try:
            locator = self.page.locator(f'xpath={xpath}')
            locator.first.wait_for(state="attached", timeout=int(time_to_wait*1000))
            return locator.all()
        except PlaywrightTimeoutError as e:
            self.logger.debug(f"Could not wait for all elements: {xpath}")
            raise WaitException(f"Stopping execution due to failure in waiting for elements: {xpath}") from e

    def __wait_and_click(self, xpath, time_to_wait=5, webelement=None):
        self.logger.debug(f'__wait_and_click() - xpath: {xpath}, time: {time_to_wait}')
        try:
            locator = self.page.locator(f'xpath={xpath}') if webelement is None else webelement.locator(f'xpath={xpath}')
            locator.wait_for(state="visible", timeout=int(time_to_wait*1000))
            locator.click()
            return "clicked"
        except PlaywrightTimeoutError as e:
            self.logger.debug(f"Could not click element: {xpath}")
            if self.__is_element_present(LOCATORS["CAPTCHA_exist"], 0):
                self.logger.warning("Found Captcha, please complete it and press Enter")
                input("Found Captcha - press Enter when done")
                return self.__wait_and_click(xpath, time_to_wait, webelement)
            raise WaitAndClickException(f"Stopping execution due to failure to click on element: {xpath}") from e

    def __is_element_present(self, xpath, time_to_wait=0):
        self.logger.debug(f'__is_element_present() - xpath: {xpath}, time: {time_to_wait}')
        try:
            locator = self.page.locator(f'xpath={xpath}')
            locator.wait_for(state="attached", timeout=int(time_to_wait*1000))
            return True
        except PlaywrightTimeoutError:
            return False
        except Exception as e:
            self.logger.debug(f"Error on is_element_present: {e}")
            return False

    def __paste_text(self, xpath, text, time_to_wait=0):
        self.logger.debug(f"__paste_text() - xpath: {xpath}, text len: {len(text) if text else 0}")
        locator = self.__wait(xpath, time_to_wait)
        try:
            # Try common methods: fill() (for inputs) or type() for contenteditable
            tag = self.page.eval_on_selector(f'xpath={xpath}', 'el => el.tagName.toLowerCase()')
            is_input = tag in ['input', 'textarea']
        except Exception:
            is_input = False

        try:
            if is_input:
                locator.fill(str(text))
            else:
                # contenteditable or complex element: try to focus, select all, delete, then type
                locator.click()
                # Some contenteditables support fill; otherwise set innerText
                try:
                    locator.fill(str(text))
                except Exception:
                    # fallback to evaluate setting innerText
                    self.page.eval_on_selector(f'xpath={xpath}', 'el => { el.innerText = arguments[0]; }', text)
            return True
        except Exception as e:
            self.logger.debug(f"__paste_text fallback - error: {e}")
            try:
                # final fallback: focus + keyboard
                locator.click()
                self.page.keyboard.press("Control+A")
                self.page.keyboard.press("Delete")
                self.page.keyboard.type(str(text))
                return True
            except Exception as e2:
                self.logger.exception("Failed to paste text")
                raise

    def __wait_for_first_element_or_url(self, elements, timeout=5):
        """
        elements: list mixture of xpaths and urls
        returns index of first element/url found OR False
        """
        self.logger.debug(f'__wait_for_first_element_or_url() - elements: {elements} timeout: {timeout}')
        start = time.time()
        while time.time() - start < timeout:
            for index, element in enumerate(elements):
                try:
                    if isinstance(element, str) and element.startswith('http'):
                        if element in self.page.url:
                            self.logger.debug(f"url matched index {index}")
                            return index
                        continue
                    else:
                        if self.__is_element_present(element, 0.05):
                            self.logger.debug(f"element found index {index}")
                            return index
                except Exception as e:
                    self.logger.debug(f"error checking {element}: {e}")
            time.sleep(0.05)
        self.logger.debug("No element or URL found in timeout")
        return False

    def save_screenshot(self):
        name = time.asctime().replace(' ', '_').replace(':', '-')
        path = f"errors/{name}.png"
        try:
            if not os.path.exists("errors"):
                os.makedirs("errors")
            self.page.screenshot(path=path, full_page=True)
            self.logger.debug(f"screenshot saved {path}")
        except Exception as e:
            self.logger.exception(f"Could not save screenshot: {e}")

    def __put_cookie(self):
        future_date = datetime.now() + timedelta(days=365*3)
        cookie = {
            "name": "cookie-consent",
            "value": '{"ga":false,"af":false,"fbp":false,"lip":false,"bing":false,"ttads":false,"reddit":false,"hubspot":false,"version":"v10"}',
            "domain": ".tiktok.com",
            "path": "/",
            "expires": int(future_date.timestamp()),
            "httpOnly": False,
            "secure": True,
            "sameSite": "None"
        }
        try:
            # Playwright expects a list of cookies
            self.context.add_cookies([cookie])
            self.logger.debug("Added cookie to context")
        except Exception as e:
            self.logger.exception(f"Failed to add cookie: {e}")

    def __send_in_chat(self, msg):
        while True:
            try:
                dm_locator = self.__wait(LOCATORS['DM_input_box'])
            except WaitException:
                return 'try again'

            # clear existing text
            try:
                # Select all and delete then type
                dm_locator.click()
                self.page.keyboard.press("Control+A")
                self.page.keyboard.press("Delete")
            except Exception:
                pass

            self.__paste_text(LOCATORS['DM_input_box'], msg)

            # verify msg in box
            try:
                current_text = self.page.eval_on_selector(f'xpath={LOCATORS["DM_input_box"]}', 'el => el.innerText || el.value || ""')
            except Exception:
                current_text = None

            if current_text == msg:
                try:
                    self.__wait_and_click(LOCATORS['DM_send_button'], 1)
                    self.__wait(LOCATORS['DM_previous_msg'], 5)
                    break
                except WaitException:
                    return 'try again'
            else:
                # some contenteditables need extra time
                time.sleep(0.2)
                # loop again
                continue

    @ensure_logged
    def send_msg(self, username, msg, send_if_msg_before=True):
        try:
            self.logger.debug(f"send_msg() - username: {username}, msg len: {len(msg)}")
            if username not in self.page.url:
                self.page.goto(f"https://www.tiktok.com/@{username}")
                time.sleep(1.5)
                if self.__is_element_present(LOCATORS['PROFILE_profile_not_found'], 0):
                    self.logger.debug("Profile not found")
                    return "Profile not found"

            # ensure the actions button is present
            self.__wait(LOCATORS['PROFILE_user-more_3_dots'], 10)

            page_source = self.page.content()
            user_id_match = re.search(r'(?<="userInfo":\{"user":\{"id":")\d{1,30}', page_source)
            user_id = user_id_match.group(0) if user_id_match else None
            self.logger.debug(f"user id is: {user_id}")

            if user_id is None:
                self.logger.error('Cannot find user_id in page source, trying again...')
                return "try again"

            if self.is_business:
                url = f"https://www.tiktok.com/messages?allow_label=true&lang=en&scene=business&u={user_id}"
            else:
                url = f"https://www.tiktok.com/messages?lang=en&u={user_id}"
            self.page.goto(url)

            try:
                self.__wait('//p[@data-e2e="chat-uniqueid"]', 60)
                time.sleep(0.5)
            except WaitException:
                self.logger.error("Cannot find dm input box")
                try:
                    self.save_screenshot()
                except:
                    self.logger.error("Cannot save screenshot")
                return 'try again'

            if send_if_msg_before == False:
                if self.__is_element_present(LOCATORS["DM_previous_msg"], 5):
                    self.logger.debug("Message before")
                    return "Message before"

            r = self.__send_in_chat(msg)
            if r:
                return r

            if self.__is_element_present(LOCATORS["DM_WARN"], 0):
                if self.__is_element_present(LOCATORS["DM_WARN_only_friends"]):
                    self.logger.info(f"message not sent to {username} - Only friends")
                    return "Only friends"
                elif self.__is_element_present(LOCATORS["DM_WARN_too_fast"]):
                    self.logger.info(f"message not sent to {username} - too fast")
                    return "too fast"
                elif self.__is_element_present(LOCATORS['DM_WARN_privacy_settings_new']):
                    self.logger.info(f"message not sent to {username} - privacy settings new")
                    return "privacy settings"
                elif self.__is_element_present(LOCATORS['DM_WARN_privacy_settings']):
                    self.logger.info(f"message not sent to {username} - privacy settings")
                    return "privacy settings"
                elif self.__is_element_present(LOCATORS['DM_WARN_account_suspended']):
                    self.logger.info(f"message not sent to {username} - target account suspended")
                    return "target account suspended"
                elif self.__is_element_present(LOCATORS['DM_WARN_account_violated']):
                    self.logger.info(f"message not sent to {username} - target account violated")
                    return "target account violated"
                elif self.__is_element_present(LOCATORS["DM_WARN_draft_violated"]):
                    self.logger.info(f"draft violated, adding to banned_drafts.txt")
                    return "draft banned"
                elif self.__is_element_present(LOCATORS["DM_WARN_draft_violated_new"]):
                    self.logger.info(f"draft violated, adding to banned_drafts.txt")
                    return "draft banned"
                elif self.__is_element_present(LOCATORS["DM_WARN_account_ban"]):
                    self.logger.info(f"Target account banned")
                    return "target acc banned"
                elif self.__is_element_present(LOCATORS['DM_WARN_temporary_ban']):
                    self.logger.warning("Account temporarily banned")
                    return "acc banned"
                elif self.__is_element_present(LOCATORS['DM_WARN_privacy_settings_new_new']):
                    self.logger.info(f"message not sent to {username} - privacy settings")
                    return "privacy settings"
                elif self.__is_element_present(LOCATORS['DM_WARN_limit_reached']):
                    self.logger.info(f"message not sent to {username} - chat limit reached")
                    return "chat limit reached"
                else:
                    self.logger.info(f"message not sent - Unknown DM warn - {username} id: {user_id}")
                    try:
                        with open("error.html", "w", encoding='utf-8') as f:
                            f.write(self.page.content())
                    except Exception:
                        self.logger.exception("Could not write error.html")
                    return "Unknown DM warn"

            self.logger.info(f"message sent to {username}")
            return 'sent'
        except Exception:
            self.logger.exception("Couldn't send message")
            return False

    @ensure_logged
    def start_for_check(self):
        pass

    @ensure_logged
    def search_usernames(self, searched_phrase, min_follow_count=0, skip_verified=False):
        self.logger.debug(f"search_usernames called with: {searched_phrase}")

        def collect():
            usernames = set()
            repeated_count = 0
            threshold = 2

            while True:
                try:
                    self.__wait(LOCATORS['SEARCH_user_container'], 10)
                except WaitException:
                    self.page.reload()
                    try:
                        self.__wait(LOCATORS['SEARCH_user_container'], 10)
                    except WaitException:
                        return None

                try:
                    elements = self.page.locator(f'xpath={LOCATORS["SEARCH_user_container"]}').all()
                except Exception:
                    self.logger.info(f"no usernames found with search phrase: {searched_phrase}, trying again")
                    try:
                        elements = self.page.locator(f'xpath={LOCATORS["SEARCH_user_container"]}').all()
                    except Exception:
                        self.logger.error(f"no usernames found with search phrase: {searched_phrase}")
                        return usernames

                old_len = len(usernames)
                for el in elements:
                    try:
                        href_el = el.locator(f'xpath={LOCATORS["SEARCH_user_container_href"]}')
                        href = href_el.get_attribute("href") or ""
                        username = href.replace("https://www.tiktok.com/@", "").replace("?lang=en", "")
                    except Exception:
                        continue

                    # skip verified
                    if skip_verified:
                        a = 0
                        spans = el.locator('xpath=.//span').all()
                        for span in spans:
                            try:
                                cls = span.get_attribute('class') or ""
                                if "SpanVerifyBadgeContainer" in cls:
                                    a += 1
                            except:
                                pass
                        if a != 0:
                            self.logger.debug("Skip - Account verified")
                            continue

                    try:
                        followers_text = el.locator(f'xpath={LOCATORS["SEARCH_user_followers"]}').inner_text()
                        followers = convert_to_int(followers_text)
                    except Exception:
                        self.logger.debug(f"username: {username} found but followers not")
                        continue

                    self.logger.debug(f"followers: {followers}, min_follow_count: {min_follow_count}")
                    if followers < min_follow_count:
                        self.logger.debug("Skip - followers are less than specified minimum.")
                        continue
                    usernames.add(username)

                if old_len == len(usernames):
                    repeated_count += 1
                    if repeated_count >= threshold:
                        break
                else:
                    repeated_count = 0

                try:
                    # scroll last element into view
                    if elements:
                        last = elements[-1]
                        last.scroll_into_view_if_needed()
                except Exception:
                    pass
                time.sleep(1)
            return usernames

        self.page.goto(f"https://www.tiktok.com/search/user?lang=en&q={searched_phrase}")
        usernames = collect()
        return usernames

    @ensure_logged
    def get_user_info(self, username):
        self.logger.debug(f"get_user_info() - {username}")
        try:
            self.page.goto(f"https://www.tiktok.com/@{username}")
            if self.__is_element_present(LOCATORS['PROFILE_profile_not_found'], 0):
                self.logger.debug("Profile not found")
                return "Profile not found"

            followers_count = convert_to_int(self.__wait(LOCATORS['INFO_followers'], time_to_wait=5).inner_text())
            likes_count = convert_to_int(self.__wait(LOCATORS['INFO_likes'], time_to_wait=5).inner_text())
            return {"followers": followers_count, "likes": likes_count}
        except Exception:
            self.logger.exception("could not scrape user data")
            return "could not scrape user data"

    @ensure_logged
    def dm_blocker_deleter(self):
        self.page.goto('https://www.tiktok.com/messages?lang=en')
        try:
            self.__wait('//div[@data-e2e="chat-list-item"]', 10)
        except WaitException:
            return 'chats not loading or all messages done'

        while True:
            if self.__is_element_present('//p[contains(@class, "InfoNickname") and string-length(text()) > 0]', 10):
                chat_item_locator = self.__wait_for_all('//p[contains(@class, "InfoNickname") and string-length(text()) > 0]')[0]
                try:
                    chat_item_locator.scroll_into_view_if_needed()
                    chat_item_locator.click()
                except Exception:
                    pass

                input('click more action (manual)')
                self.__wait_and_click('//*[@data-e2e="more-action-icon"]', 5, chat_item_locator)

                if self.__is_element_present('//p[text()="Block"]'):
                    input('block? (manual)')
                    self.__wait_and_click('//p[text()="Block"]')
                    chat_item_locator.scroll_into_view_if_needed()
                    input('click more actions (manual)')
                    self.__wait_and_click('//*[@data-e2e="more-action-icon"]',5,chat_item_locator)
                    input('delete (manual)')
                    self.__wait_and_click('//p[text()="Delete"]/..//*[@fill="currentColor"]')
                else:
                    print('blocked')
                    input('delete (manual)')
                    self.__wait_and_click('//p[text()="Delete"]/..//*[@fill="currentColor"]')
            elif self.__is_element_present('//div[@data-e2e="chat-list-item"]'):
                self.page.goto('https://www.tiktok.com/messages?lang=en')
                try:
                    self.__wait('//div[@data-e2e="chat-list-item"]',10)
                except WaitException:
                    self.logger.info('All finished!')
                    return 'all messages done'

    @ensure_logged
    def dm_deleter(self):
        self.page.goto('https://www.tiktok.com/messages?lang=en')
        time.sleep(10)
        while self.__is_element_present('//*[@data-e2e="chat-list-item"]', 200):
            chat_item = self.__wait('//*[@data-e2e="chat-list-item"]', 200)
            try:
                chat_item.scroll_into_view_if_needed()
            except Exception:
                pass
            print("waiting...")
            self.__wait_and_click('//*[@data-e2e="more-action-icon"]')
            self.__wait('//p[text()="Delete"]', 2)
            self.__wait_and_click('//p[text()="Delete"]/..//*[@fill="currentColor"]')
            time.sleep(0.2)
        self.logger.info('All finished!')

    @ensure_logged
    def video_deleter(self):
        self.page.goto(f'https://www.tiktok.com/@{self.profile_name}')
        time.sleep(5)
        self.__wait_and_click('//div[@role="button" and @data-e2e="user-post-item"]')
        while self.__is_element_present('//div[@data-e2e="video-setting"]'):
            self.__wait_and_click('//div[@data-e2e="video-setting"]')
            self.__wait_and_click('//*[text()="Delete"]')
            self.__wait_and_click('//button[@data-e2e="video-modal-delete"]')
            time.sleep(0.5)
            if not self.__is_element_present('//div[@data-e2e="video-setting"]', 5):
                self.video_delete()
        self.logger.info('All finished!')

    @ensure_logged
    def favorite_delete(self):
        self.page.goto(f'https://www.tiktok.com/@{self.profile_name}')
        time.sleep(5)
        self.__wait_and_click('//span[text()="Favorites"]')
        self.__wait_and_click('//div[@data-e2e="favorites-item"]')
        try:
            while self.__is_element_present('//span[@data-e2e="undefined-icon"]'):
                self.__wait_and_click('//span[@data-e2e="undefined-icon"]')
                self.__wait_and_click('//button[@data-e2e="arrow-right"]')
                time.sleep(0.5)
        except Exception:
            if not self.__is_element_present('//button[@data-e2e="arrow-right"]'):
                self.logger.info('All finished!')

    @ensure_logged
    def liked_delete(self):
        self.page.goto(f'https://www.tiktok.com/@{self.profile_name}')
        time.sleep(5)
        self.__wait_and_click('//p[@data-e2e="liked-tab"]')
        self.__wait_and_click('//div[@data-e2e="user-liked-item"]')
        try:
            while self.__is_element_present('//span[@data-e2e="browse-like-icon"]'):
                self.__wait_and_click('//span[@data-e2e="browse-like-icon"]')
                self.__wait_and_click('//button[@data-e2e="arrow-right"]')
                time.sleep(0.2)
        except Exception:
            if not self.__is_element_present('//button[@data-e2e="arrow-right"]'):
                self.logger.info('All finished!')

    @ensure_logged
    def unfollower(self):
        self.page.goto(f'https://www.tiktok.com/@{self.profile_name}')
        time.sleep(5)
        if self.__is_element_present('//div//span[@data-e2e="following"]'):
            self.__wait_and_click('//div//span[@data-e2e="following"]')
        time.sleep(1)
        while True:
            try:
                following_clicked = False
                friends_clicked = False
                if self.__is_element_present('//div//button[text()="Following"]'):
                    self.__wait_and_click('//button[text()="Following"]')
                    following_clicked = True
                if self.__is_element_present('//button[text()="Friends"]'):
                    self.__wait_and_click('//button[text()="Friends"]')
                    friends_clicked = True
                if not following_clicked and not friends_clicked:
                    self.logger.info('All finished!')
                    return 'All finished!'
            except Exception as e:
                self.logger.error(f'Error: {e}')
                if not (self.__is_element_present('//button[text()="Following"]') or self.__is_element_present('//button[text()="Friends"]')):
                    self.logger.info('All finished!')
                    return 'All finished!'

    @ensure_logged
    def unarchiver(self):
        self.page.goto(f'https://www.tiktok.com/@{self.profile_name}')
        time.sleep(5)
        self.__wait_and_click('//div[@role="button" and @data-e2e="user-post-item"]')
        while True:
            if self.__is_element_present(".//span[text()='Private']"):
                self.__wait_and_click('.//div[@data-e2e="video-setting"]')
                time.sleep(1)
                self.__wait_and_click('.//*[text()="Privacy settings"]')
                time.sleep(1)
                self.__wait_and_click('.//*[@data-e2e="video-setting-choose"]')
                time.sleep(1)
                self.__wait_and_click('.//p[text()="Everyone"]')
                time.sleep(1)
                self.__wait_and_click('.//button[@data-e2e="video-setting-down"]')
            else:
                self.__wait_and_click(".//button[@data-e2e='arrow-right']")

    def __generate_2factor_code(self, token):
        totp = pyotp.TOTP(token)
        current_time = time.time()
        time_step = 30
        remaining_time = time_step - (current_time % time_step)
        if remaining_time < 4:
            time.sleep(remaining_time)
        new_code = totp.now()
        return new_code

    def login(self):
        if getattr(self, "page", None) is None:
            self._init_driver()

        def wait_for_possible_el():
            return self.__wait_for_first_element_or_url([
                LOCATORS['CAPTCHA_exist'],
                LOCATORS['LOGIN_2fa_otp'],
                LOCATORS['LOGIN_2fa_mail'],
                "https://www.tiktok.com/foryou",
            ], 20)

        self.logger.debug("login() called")

        self.page.goto('https://tiktok.com/messages?lang=en')
        time.sleep(2)
        if 'https://www.tiktok.com/login' not in self.page.url:
            if '/business-suite/messages' in self.page.url:
                self.logger.info('business account detected')
                self.is_business = True
            self.is_logged = True
            return True

        if self.username is None or self.password is None:
            self.logger.error("Username or password not provided login by yourself and click 'Y'")
            y = input('continue? [y/n]: ')
            if y.lower() == 'y':
                return True
            return False

        # Insert cookie and go to login
        self.__put_cookie()
        time.sleep(1)
        self.page.goto('https://www.tiktok.com/login/phone-or-email/email')

        if not self.__is_element_present(LOCATORS['LOGIN_email_or_username'], 10):
            self.logger.error("Could not find the login page")
            return False

        time.sleep(1)
        self.__paste_text(LOCATORS['LOGIN_email_or_username'], self.username, 0)
        time.sleep(1)
        self.__paste_text(LOCATORS['LOGIN_password'], self.password, 0)
        time.sleep(1)
        self.__wait_and_click(LOCATORS['LOGIN__submit'], 2)

        resp = wait_for_possible_el()

        def when_captcha():
            self.logger.warning("Found Captcha, please complete it manually")
            while True:
                if self.__is_element_present(LOCATORS['CAPTCHA_exist'], 0):
                    time.sleep(1)
                    continue
                time.sleep(1)
                break

        if resp == 0:
            when_captcha()
            resp = wait_for_possible_el()

        if resp == 1:
            self.logger.debug("2fa input found")
            code = self.__generate_2factor_code(self.token)
            self.__paste_text(LOCATORS['LOGIN_2fa_input'], code, 0)
            time.sleep(1)
            self.__wait_and_click(LOCATORS['LOGIN_2fa_submit'], 0)
            resp = wait_for_possible_el()
            if resp == 0:
                when_captcha()
                resp = wait_for_possible_el()

        if resp == 2:
            self.logger.debug("2fa mail input found")
            self.logger.warning('mail 2fa found.')
            input('paste the code and click enter')
            self.__wait_and_click(LOCATORS['LOGIN_2fa_submit'], 0)
            resp = wait_for_possible_el()
            if resp == 0:
                when_captcha()
                resp = wait_for_possible_el()

        if resp == 3:
            self.is_logged = True
            self.page.goto('https://tiktok.com/messages?lang=en')
            return True

        if resp == False:
            self.logger.error("Could not login")
            self.save_screenshot()
            return False

    def close(self):
        try:
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
        except Exception:
            pass