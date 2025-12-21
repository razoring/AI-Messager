import os
from CopilotAI import CopilotClient
from pathlib import Path
from threading import Thread
from TikTokWrapper import Session
from dotenv import load_dotenv

prompt = "Read this header thoroughly. Imagine you and a friend are speaking on tiktok. You are the 'Recipient' in the following conversation log. Your friend is the 'User.' Imagine you were responding to your friend. What would you say? Respond with just the message. If a message is presented saying the message type is not supported, ask the User to describe what it is. Do respond with quotation marks around your message. try to match the personality of 'Recipient.' Do not ever mention 'User' or 'Recipient.' The following is an imaginary conversation with your friend: "

class TikTalker():
    def __init__(self, env="./.env", setup=False):
        self.RDATA_PATH = Path("./ReceipientData/") 
        self.RDATA_PATH.mkdir(exist_ok=True) 
        self.TTDATA_PATH = "./TikTalkerData.txt" 

        load_dotenv(dotenv_path=env)
        self.username: str = os.getenv("TIKTOK_USERNAME")
        self.password: str = os.getenv("TIKTOK_PASSWORD")
        self.browser: str = os.getenv("BROWSER_EXECUTABLE")
        self.driver: str = os.getenv("BROWSER_DRIVER")

        self.session = Session(profile_name="TikTalker", username=self.username, password=self.password, debug=setup, browser_executable_path=self.browser)
        self.sessions = []
        self.ai = CopilotClient('app')

    def message(self, *usernames):
        queuedMessages = {}
        while True:
            for user in usernames:
                queuedMessages[user] = queuedMessages.get(user) if user in queuedMessages else None
                messages = self.session.scrape_dm(username=user,passby=queuedMessages.get(user))
                if isinstance(messages, list):
                    messages[user] = None
                    user_file_path = self.RDATA_PATH / f"{user}.txt"
                    
                    try:
                        with open(user_file_path, "r", encoding="utf-8") as file:
                            existing = file.read()
                    except FileNotFoundError:
                        existing = prompt
                    with open(user_file_path, "a", encoding="utf-8") as file:
                        for m in messages:
                            message_text = m.get("message")
                            if message_text not in existing:
                                lines = f"[{m.get('timestamp')}] {m.get('sender')}: {message_text}\n"
                                file.write(lines)
                                messages = [{"role": "user", "content": file.read()}]
                                result = self.ai.create_chat("gpt-4o-mini", messages)
                                queuedMessages[user] = result