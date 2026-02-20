import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    POLL_INTERVAL_SECONDS = int(os.getenv("POLL_INTERVAL_SECONDS", "30"))

    # Outlook settings
    OUTLOOK_ACCOUNT = os.getenv("OUTLOOK_ACCOUNT", "barney.w@biomedglobal.com")
    OUTLOOK_FOLDER = os.getenv("OUTLOOK_FOLDER", "Exstock to send")

    # Identity
    MY_NAME = "Barney Wong"
    MY_DISPLAY_NAME = "Barney W"
