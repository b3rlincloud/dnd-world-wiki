
import os
import io
import re
import json
import shutil
from pathlib import Path

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload


FOLDER_ID = os.environ["GDRIVE_FOLDER_ID"]
SERVICE_ACCOUNT = json.loads(os.environ["GDRIVE_SERVICE_ACCOUNT_JSON"])

OUTPUT_DIR = Path("content/world")

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

credentials = Credentials.from_service_account_info(
    SERVICE_ACCOUNT,
    scopes=SCOPES
)

drive = build("drive", "v3", credentials=credentials)

SKIP_NAMES = {
    ".chronicler",
    ".chronicler-cache",
}

IMAGE_TYPES = {
    "image/png",
    "image/jpeg",
    "image/gif",
    "image/webp",
    "image/svg+xml",
}


def is_private(content):
    """Проверяет private в YAML frontmatter."""
    match = re.match(
        r"\A---\s*\n(.*?)\n---",
        content,
        flags=re.DOTALL
    )

    if not match:
        return False

    frontmatter = match.group(1)

    return bool(re.search(
        r"(?im)^private:\s*['\"]?true['\"]?\s*$",
        frontmatter
    ))


def list_folder(folder_id, path=""):
    """Рекурсивно получает файлы и папки Google Drive."""
    result = []
    page_token = None

    while True:
        response = drive.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken, files(id, name, mimeType)",
            pageSize=1000,
            pageToken=page_token
        ).execute()

        for item in response.get("files", []):
            name = item["name"]

            if name in SKIP_NAMES:
                continue

            if name == ".chronicler.vault.json":
                continue

            current_path = f"{path}/{name}" if path else name

            if item["mimeType"] == "application/vnd.google-apps.folder":
                result.extend(
                    list_folder(item["id"], current_path)
                )
            else:
                result.append({
                    "id": item["id"],
                    "name": name,
                    "path": current_path,
                    "mime": item["mimeType"],
                })

        page_token = response.get("nextPageToken")

        if not page_token:
            break

    return result


def download_file(file_id):
    """Скачивает файл из Google Drive в память."""
    request = drive.files().get_media(fileId=file_id)
    buffer = io.BytesIO()

    downloader = MediaIoBaseDownload(buffer, request)

    done = False
    while not done:
        _, done = downloader.next_chunk()

    return buffer.getvalue()


def main():
    print("Получаю структуру Google Drive...")

    files = list_folder(FOLDER_ID)

    markdown_files = [
        item for item in files
        if item["name"].lower().endswith(".md")
    ]

    public_notes = []
    private_notes = []

    for item in markdown_files:
        content = download_file(item["id"]).decode(
            "utf-8-sig",
            errors="replace"
        )

        if is_private(content):
            private_notes.append(item)
        else:
            public_notes.append((item, content))

    print(f"Всего Markdown-файлов: {len(markdown_files)}")
    print(f"Публичных заметок: {len(public_notes)}")
    print(f"Приватных заметок: {len(private_notes)}")

    print("\nПриватные заметки (не будут опубликованы):")
    for item in private_notes:
        print(" -", item["path"])

    print("\nПубличные заметки:")
    for item, _ in public_notes:
        print(" -", item["path"])

    # Подготавливаем отдельную папку для публикации.
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Копируем только публичные Markdown-заметки.
    for item, content in public_notes:
        destination = OUTPUT_DIR / item["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8")

    
    # Находим изображения, используемые публичными заметками.
    referenced_images = set()

    for _, content in public_notes:
        # Obsidian: ![[image.png]]
        wikilinks = re.findall(
            r"!\[\[([^\]]+)\]\]",
            content
        )

        # Markdown: ![описание](images/image.png)
        markdown_images = re.findall(
            r"!\[[^\]]*\]\(([^)]+)\)",
            content
        )

        for reference in wikilinks + markdown_images:
            reference = reference.split("|")[0].split("#")[0].strip()
            reference = reference.replace("\\", "/")

            if reference:
                referenced_images.add(reference)
                referenced_images.add(Path(reference).name)

    # Копируем только найденные изображения.
    copied_images = 0

    for item in files:
        if item["mime"] not in IMAGE_TYPES:
            continue

        if (
            item["path"] not in referenced_images
            and item["name"] not in referenced_images
        ):
            continue

        destination = OUTPUT_DIR / item["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(download_file(item["id"]))
        copied_images += 1

    print(f"Изображений найдено и скопировано: {copied_images}")
if __name__ == "__main__":
    main()
