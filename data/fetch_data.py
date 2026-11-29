"""Download 160 real receipts (SROIE, ICDAR 2019) with images, boxes and field labels."""
import concurrent.futures
import os
import urllib.request

BASE = "https://raw.githubusercontent.com/zzzDavid/ICDAR-2019-SROIE/master/data/"
HERE = os.path.dirname(os.path.abspath(__file__))
IDS = [f"{i:03d}" for i in range(160)]


def fetch(rel: str) -> str:
    path = os.path.join(HERE, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        return path
    with urllib.request.urlopen(BASE + rel, timeout=60) as r, open(path, "wb") as fh:
        fh.write(r.read())
    return path


def main() -> None:
    jobs = [f"{kind}/{i}.{ext}" for i in IDS for kind, ext in
            (("img", "jpg"), ("box", "csv"), ("key", "json"))]
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for _ in ex.map(fetch, jobs):
            pass
    print(f"downloaded {len(jobs)} files into {HERE}")


if __name__ == "__main__":
    main()
