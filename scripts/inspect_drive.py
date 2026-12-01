import os
import json

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

FOLDER_ID = os.environ["GDRIVE_FOLDER_ID"]
SERVICE_ACCOUNT = json.loads(os.environ["GDRIVE_SERVICE_ACCOUNT_JSON"])

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

credentials = Credentials.from_service_account_info(
    SERVICE_ACCOUNT,
    scopes=SCOPES
)

drive = build("drive", "v3", credentials=credentials)


def inspect_folder(folder_id, path=""):
    page_token = None

    while True:
        response = drive.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken, files(id, name, mimeType)",
            pageSize=1000,
            pageToken=page_token
        ).execute()

        items = sorted(
            response.get("files", []),
            key=lambda item: item["name"].lower()
        )

        for item in items:
            name = item["name"]
            mime = item["mimeType"]
            current_path = f"{path}/{name}" if path else name

            if mime == "application/vnd.google-apps.folder":
                print(f"[ПАПКА] {current_path}/")
                inspect_folder(item["id"], current_path)
            else:
                print(f"[ФАЙЛ]  {current_path} ({mime})")

        page_token = response.get("nextPageToken")
        if not page_token:
            break


print("Структура Google Drive:")
inspect_folder(FOLDER_ID)
print("\nПроверка завершена.")