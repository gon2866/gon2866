"""Download 25 book texts from the Project Gutenberg children's bookshelf (#636).

For each book found on the bookshelf's first page, follow the pattern:
    individual book page : https://www.gutenberg.org/ebooks/{id}
    text file download    : https://www.gutenberg.org/ebooks/{id}.txt.utf-8
    saved as              : gutenberg_books/{id}.txt
"""

import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BOOKSHELF_URL = "https://www.gutenberg.org/ebooks/bookshelf/636"
TXT_URL_TEMPLATE = "https://www.gutenberg.org/ebooks/{id}.txt.utf-8"
OUT_DIR = Path("gutenberg_books")
TARGET_COUNT = 25
REQUEST_DELAY_SECONDS = 0.7
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
}


def get_book_ids(html: str, limit: int = TARGET_COUNT) -> list[str]:
    """Parse book ids from the bookshelf page HTML, preserving page order."""
    soup = BeautifulSoup(html, "lxml")
    ids: list[str] = []
    seen = set()

    for a in soup.find_all("a", href=True):
        m = re.fullmatch(r"/ebooks/(\d+)", a["href"].strip())
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            ids.append(m.group(1))

    if len(ids) < limit:
        # Fallback in case the page markup changed: scan raw HTML for the pattern.
        for m in re.finditer(r'href="/ebooks/(\d+)"', html):
            book_id = m.group(1)
            if book_id not in seen:
                seen.add(book_id)
                ids.append(book_id)

    return ids[:limit]


def fetch_bookshelf_ids() -> list[str]:
    resp = requests.get(BOOKSHELF_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    ids = get_book_ids(resp.text, TARGET_COUNT)
    print(f"[책장 파싱] {len(ids)}개 책 ID 확보: {ids}")
    if len(ids) < TARGET_COUNT:
        raise RuntimeError(
            f"페이지 구조가 바뀐 것 같습니다. {TARGET_COUNT}개 중 {len(ids)}개만 파싱됨."
        )
    return ids


def download_book(book_id: str, out_dir: Path) -> tuple[bool, str]:
    url = TXT_URL_TEMPLATE.format(id=book_id)
    dest = out_dir / f"{book_id}.txt"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            return False, f"HTTP {resp.status_code}"
        resp.encoding = "utf-8"
        dest.write_text(resp.text, encoding="utf-8")
        size_kb = dest.stat().st_size / 1024
        return True, f"{size_kb:.1f} KB"
    except requests.RequestException as exc:
        return False, str(exc)


def main() -> int:
    OUT_DIR.mkdir(exist_ok=True)

    try:
        book_ids = fetch_bookshelf_ids()
    except requests.RequestException as exc:
        print(f"[오류] 책장 페이지를 가져오지 못했습니다: {exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"[오류] {exc}", file=sys.stderr)
        return 1

    results = []
    for i, book_id in enumerate(book_ids, start=1):
        ok, detail = download_book(book_id, OUT_DIR)
        status = "성공" if ok else "실패"
        print(f"  [{i:2d}/{len(book_ids)}] id={book_id:>6} -> {status} ({detail})")
        results.append((book_id, ok, detail))
        if i < len(book_ids):
            time.sleep(REQUEST_DELAY_SECONDS)

    success = [r for r in results if r[1]]
    failed = [r for r in results if not r[1]]

    print("\n=== 다운로드 요약 ===")
    print(f"총 대상: {len(results)}개")
    print(f"성공: {len(success)}개")
    print(f"실패: {len(failed)}개")
    if failed:
        print("실패 목록:")
        for book_id, _, detail in failed:
            print(f"  - id={book_id}: {detail}")

    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
