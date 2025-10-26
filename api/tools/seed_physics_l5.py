from dotenv import load_dotenv
import json, os
from google.cloud import firestore

load_dotenv(dotenv_path='.env')
proj = os.environ.get('GCP_PROJECT')
coll = os.environ.get('FS_COLLECTION', 'banks')
db = firestore.Client(project=proj)

with open('seed/physics_l5_ru.json', 'r', encoding='utf-8-sig') as f:
    payload = json.load(f)

db.collection(coll).document('physics_5_ru').set(payload)
print('Seeded: physics_5_ru, questions:', len(payload.get('questions', [])))
