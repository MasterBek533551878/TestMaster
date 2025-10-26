import os, json, argparse
from dotenv import load_dotenv
load_dotenv()

from google.cloud import firestore  # type: ignore

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--subject", required=True)
    ap.add_argument("--level", type=int, required=True)
    ap.add_argument("--locale", default="ru")
    ap.add_argument("--file", required=True, help="JSON with {'questions':[...]} OR just [...questions]")
    ap.add_argument("--collection", default=os.getenv("FS_COLLECTION","banks"))
    args = ap.parse_args()

    with open(args.file, "r", encoding="utf-8") as f:
        data = json.load(f)
    questions = data.get("questions") if isinstance(data, dict) else data
    if not isinstance(questions, list) or not questions:
        raise SystemExit("No questions found in file")

    db = firestore.Client(project=os.getenv("GCP_PROJECT") or None)
    doc_id = f"{args.subject.lower()}_{args.level}_{args.locale.lower()}"
    db.collection(args.collection).document(doc_id).set({"questions": questions})
    print(f"Uploaded {len(questions)} questions -> {args.collection}/{doc_id}")

if __name__ == "__main__":
    main()
