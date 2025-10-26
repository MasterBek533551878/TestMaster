import os
from dotenv import load_dotenv


load_dotenv()
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')
PASS_THRESHOLD = 0.80
QUESTIONS_PER_TEST = 20