import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
MODEL = "openai/gpt-oss-120b"

MIN_AUTO_APPROVE_MARGIN_PCT = 18.0
HIGH_VALUE_THRESHOLD_SAR = 500_000.0