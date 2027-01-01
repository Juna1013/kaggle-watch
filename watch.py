import json
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

from kaggle.api.kaggle_api_extended import KaggleApi

COMPETITION = os.environ["COMPETITION"]
SORT_BY = os.environ["SORT_BY"]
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


# 公開コードをスコア順に5件取得する
api = KaggleApi()
api.authenticate()
kernels = api.kernels_list(competition=COMPETITION, sort_by=SORT_BY, page_size=5)
if not kernels:
    raise SystemExit("公開コードを取得できませんでした")

ranking = "\n\n".join(
    f"{i}位: {k.title}（{k.author}）\nhttps://www.kaggle.com/code/{k.ref}"
    for i, k in enumerate(kernels, start=1)
)
current = {"ref": kernels[0].ref, "last_run": str(kernels[0].last_run_time)}

# 前回の1位と比較し、必要な場合だけメールを送る
if not STATE.exists():
    send_mail(f"[{COMPETITION}] 監視を開始しました", ranking)
elif json.loads(STATE.read_text()) != current:
    send_mail(f"[{COMPETITION}] 公開コードの1位が更新されました", ranking)
else:
    print("変更はありません")

STATE.write_text(json.dumps(current, indent=2))
