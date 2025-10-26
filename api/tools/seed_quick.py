from dotenv import load_dotenv
import json, os
from google.cloud import firestore

# загрузить .env
load_dotenv(dotenv_path='.env')

proj = os.environ.get('GCP_PROJECT')
coll = os.environ.get('FS_COLLECTION', 'banks')
print('Project:', proj, '| Collection:', coll)

db = firestore.Client(project=proj)

# читать JSON с поддержкой BOM
with open('seed/math_l1_ru.json', 'r', encoding='utf-8-sig') as f:
    payload = json.load(f)

db.collection(coll).document('math_1_ru').set(payload)
print('Seeded: math_1_ru, questions:', len(payload.get('questions', [])))
