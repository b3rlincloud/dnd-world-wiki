import os
import json
from collections import Counter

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

file_types = Counter()
mime_types = Counter()
folder_count = 0
file_count = 0


def inspect_folder(folder_id):
    global folder_count, file_count

    page_token = None

    while True:
        response = drive.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken, files(id, name, mimeType)",
            pageSize=1000,
            pageToken=page_token
        ).execute()

        for item in response.get("files", []):
            mime = item["mimeType"]
            mime_types[mime] += 1

            if mime == "application/vnd.google-apps.folder":
                folder_count += 1
                inspect_folder(item["id"])
            else:
                file_count += 1
                name = item["name"]
                extension = (
                    os.path.splitext(name)[1].lower() or "[без расширения]"
                )
                file_types[extension] += 1

        page_token = response.get("nextPageToken")
        if not page_token:
            break


inspect_folder(FOLDER_ID)

print("Проверка Google Drive завершена.")
print(f"Папок внутри: {folder_count}")
print(f"Файлов внутри: {file_count}")

print("\nТипы файлов:")
for extension, count in file_types.most_common():
    print(f"{extension}: {count}")

print("\nТипы Google Drive:")
for mime, count in mime_types.most_common():
    print(f"{mime}: {count}")