r"""
Download the classic FACES and HOUSES pictures used in N170 brain experiments.

Source: NeuroTechX EEG-ExPy (github.com/NeuroTechX/EEG-ExPy), folder
eegnb/stimuli/visual/face_house. Originally from Haxby et al. (2001), Science 293,
2425-2430. Licence: Creative Commons Attribution-ShareAlike 3.0 (credit the authors).
The pictures are NOT stored in this repo; this script fetches them into stimuli/.

Run:  .venv\Scripts\python.exe -m tools.fetch_stimuli
"""
import json
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image

API = "https://api.github.com/repos/NeuroTechX/EEG-ExPy/contents/eegnb/stimuli/visual/face_house"
OUT = Path(__file__).resolve().parents[1] / "stimuli" / "face_house"
HEADERS = {"User-Agent": "nzeus-mind-stimuli-fetch"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:
        return r.read()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "LICENSE.txt").write_bytes(get(json.loads(get(API + "/LICENSE.txt"))["download_url"]))
    for folder in ("faces", "houses"):
        (OUT / folder).mkdir(exist_ok=True)
        files = [f for f in json.loads(get(f"{API}/{folder}")) if f["type"] == "file"]
        ok = 0
        for f in files:
            name = Path(f["name"]).name                 # plain file name only
            if Path(name).suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            data = get(f["download_url"])
            Image.open(BytesIO(data)).verify()         # make sure it's really a picture
            (OUT / folder / name).write_bytes(data)
            ok += 1
        print(f"{folder}: {ok} pictures")
    print(f"Saved to {OUT} (licence in LICENSE.txt)")


if __name__ == "__main__":
    main()
