import os
from tiktok_web import Session
from dotenv import load_dotenv

load_dotenv()
username:str = os.getenv("TIKTOK_USERNAME")
password:str = os.getenv("TIKTOK_PASSWORD")

session = Session(username=username,password=password, debug=True)