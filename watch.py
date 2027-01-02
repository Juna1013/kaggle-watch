import json
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

from kaggle.api.kaggle_api_extended import KaggleApi

# 監視するコンペ（増やす場合は行を追加する）
# スコアが大きいほど良い: scoreDescending / 小さいほど良い: scoreAscending
TARGETS = {
    "name-that-llm": "scoreDescending",
    "novartis-breastcancer": "scoreDescending",
}

ADDRESS = os.environ["GMAIL_ADDRESS"]
PASSWORD = os.environ["GMAIL_APP_PASSWORD"].replace(" ", "")
STATE = Path("state.json")


def send_mail(subject, body):
    mail = EmailMessage()
    mail["Subject"] = subject
    mail["From"] = ADDRESS
    mail["To"] = ADDRESS
    mail.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(ADDRESS, PASSWORD)
        smtp.send_message(mail)


def get_score(api, kernel):
    """コードの題名で検索し、URLが一致するもののPublic Scoreを返す"""
    response = api.search(kernel.title, document_types=["notebook"], page_size=50)
    for doc in response.documents:
        if doc.owner_user and f"{doc.owner_user.user_name}/{doc.slug}" == kernel.ref:
            if doc.kernel_document and doc.kernel_document.best_public_score:
                return doc.kernel_document.best_public_score
    raise RuntimeError(f"スコアを取得できませんでした: {kernel.ref}")


def check(api, competition, sort_by, previous):
    kernels = api.kernels_list(competition=competition, sort_by=sort_by, page_size=5)
    if not kernels:
        raise RuntimeError("公開コードを取得できませんでした")

    top = kernels[0]
    score = get_score(api, top)
    best = (previous or {}).get("score")  # これまでの最高スコア
    body = f"{top.title}（{top.author}）\nhttps://www.kaggle.com/code/{top.ref}"

    if best is None:
        send_mail(f"[{competition}] 監視を開始しました（現在 {score}）", body)
    elif (score < best) if sort_by == "scoreAscending" else (score > best):
        send_mail(f"[{competition}] 最高スコア更新 {best} → {score}", body)
    else:
        print(f"{competition}: 更新なし（最高 {best} / 現在の1位 {score}）")
        return previous
    return {"ref": top.ref, "score": score}


api = KaggleApi()
api.authenticate()
state = json.loads(STATE.read_text()) if STATE.exists() else {}
failed = False

for competition, sort_by in TARGETS.items():
    try:
        state[competition] = check(api, competition, sort_by, state.get(competition))
    except Exception as e:
        print(f"{competition}: 失敗しました: {e}")
        failed = True

STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False))
if failed:
    raise SystemExit(1)
