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


def check(api, competition, sort_by, previous):
    kernels = api.kernels_list(competition=competition, sort_by=sort_by, page_size=5)
    if not kernels:
        raise RuntimeError("公開コードを取得できませんでした")

    ranking = "\n\n".join(
        f"{i}位: {k.title}（{k.author}）\nhttps://www.kaggle.com/code/{k.ref}"
        for i, k in enumerate(kernels, start=1)
    )
    current = {"ref": kernels[0].ref, "last_run": str(kernels[0].last_run_time)}

    if previous is None:
        send_mail(f"[{competition}] 監視を開始しました", ranking)
    elif previous != current:
        send_mail(f"[{competition}] 公開コードの1位が更新されました", ranking)
    else:
        print(f"{competition}: 変更はありません")
    return current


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
