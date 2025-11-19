import json
from Tiktok_Web import Session

def fetch_creds(directory:str)->list:
    with open("credentials.json") as file:
        creds = json.load(file)
        return creds[directory]["username"], creds[directory]["password"], creds[directory]["ms_token"], creds[directory]["profile"]

username, password, token, profile = fetch_creds("tiktok")
session = Session(username=username,
                  password=password,
                  #token=token,
                  debug=False,
                  hidden=False)
session.send_msg(username="fourkah", msg="Your message here")