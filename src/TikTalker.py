import os
from TikTokWrapper import Session
from dotenv import load_dotenv

class TikTalk:
    DATA = "src/ReceipientData" or os.mkdir("src/ReceipientData")

    def __init__(self,envPath):
        load_dotenv(dotenv_path=envPath)
        self.username:str = os.getenv("TIKTOK_USERNAME")
        self.password:str = os.getenv("TIKTOK_PASSWORD")
        self.browser:str = os.getenv("BROWSER_EXECUTABLE") #support for chrome/edge (preferrably use edge)
        self.driver:str = os.getenv("BROWSER_DRIVER")

    def Helper(self):
        session = Session(profile_name="TikTalker", username=self.username,password=self.password, debug=False, browser_executable_path=self.browser)
        return session