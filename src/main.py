import os
from tiktok_chrome import Session
from dotenv import load_dotenv

load_dotenv()
username:str = os.getenv("TIKTOK_USERNAME")
password:str = os.getenv("TIKTOK_PASSWORD")
browser:str = os.getenv("BROWSER_EXECUTABLE") #support for chrome/edge (preferrably use edge)
driver:str = os.getenv("BROWSER_DRIVER")

session = Session(profile_name="TikTalker", username=username,password=password, debug=False, browser_executable_path=browser)
session.send_msg(username="", msg="Your message here")