"""Read selected public specimen entries from Zenodo without extracting an archive."""
import io
import json
from pathlib import Path
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import zipfile

ROOT = Path('private/external')
MIDV = 18504926
FRAME = 15
EXCLUDED = ("18_dza", "46_ury")
GROUPS = ("05_aze", "06_bra", "11_cze", "25_grc", "27_hrv", "28_hun", "32_lva", "34_mda",
          "41_srb", "45_ukr")
SCENES = ("TA", "TS", "KA", "KS", "HA", "HS", "CA", "CS", "PA", "PS")


def catalog(record):
    dest = ROOT / f"{record}.json"
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(f"https://zenodo.org/api/records/{record}", timeout=40) as response:
            data = json.load(response)
        if str(data["id"]) != str(record):
            raise ValueError("Unexpected record")
        files = {f["key"]: f["size"] for f in data["files"]}
        dest.write_text(json.dumps(files, indent=2), encoding="utf-8")
    return json.loads(dest.read_bytes())


class Remote(io.RawIOBase):
    """Seekable subset reader. Verify byte offsets and archive member CRCs."""
    def __init__(self, record, name):
        self.size = catalog(record)[name]
        self.url = f"https://zenodo.org/records/{record}/files/{name}?download=1"
        self.name = name
        self.root = ROOT / str(record) / name
        self.root.mkdir(exist_ok=True, parents=True)
        self.pos = 0
        self.start = 0
        self.data = b""

    def tell(self):
        return self.pos

    def seekable(self):
        return True

    def seek(self, offset, whence=0):
        self.pos = [0, self.pos, self.size][whence] + offset
        if self.pos < 0:
            raise IOError("negative seek")
        return self.pos

    def block(self, start, end):
        path = self.root / f"{start}-{end}"
        n = end - start
        if path.is_file() and path.stat().st_size == n:
            return path.read_bytes()
        request = Request(self.url, headers={"Range": f"bytes={start}-{end - 1}"})
        expected = f"bytes {start}-{end - 1}/{self.size}"
        for attempt in range(5):
            try:
                with urlopen(request, timeout=60) as response:
                    if response.status != 206 or response.getheader("Content-Range") != expected:
                        raise ValueError("Missing or unexpected byte range")
                    payload = response.read(n + 1)
                    if len(payload) != n:
                        raise IOError("short response")
                    path.write_bytes(payload)
                    return payload
            except OSError as e:
                if attempt == 4 or (isinstance(e, HTTPError) and e.code in (403, 404)):
                    raise
                retry = e.headers.get("Retry-After", "") if isinstance(e, HTTPError) and e.headers else ""
                delay = min(100, int(retry)) if retry.isdecimal() else 0
                time.sleep(max(2**attempt, delay))

    def read(self, n=-1):
        pos = self.pos
        end = self.size if n < 0 else min(pos + n, self.size)
        if end <= pos:
            return b""
        if pos < self.start or end > self.start + len(self.data):
            if end == self.size:
                self.start = max(0, min(pos, self.size - 262144))
                upper = end
            else:
                self.start = pos
                upper = min(self.size, max(end, pos + 65536))
            self.data = self.block(self.start, upper)
        self.pos = end
        return self.data[pos - self.start:end - self.start]


def member(z, name):
    entry = z.getinfo(name)
    if entry.file_size > 64_000_000 or entry.compress_size > 64_000_000:
        raise ValueError("Unexpected entry size")
    fp = z.fp
    start = entry.header_offset
    end = min(fp.size, start + entry.compress_size + 4096)
    fp.start, fp.data = start, fp.block(start, end)
    return z.read(entry)


def template(group):
    if group not in (*GROUPS, *EXCLUDED):
        raise ValueError("Not a selected passport archive")
    return group + "_passport"


def labels(archive, group):
    key = template(group)
    raw = json.loads(member(archive, f"{key}/ground_truth/{key}.json"))
    return tuple(item["value"].strip() for name, item in sorted(raw.items())
                 if name.startswith("field") and len(item.get("value", "").strip()) == 44)


def frame(archive, group, scene):
    return member(archive, f"{template(group)}/images/{scene}/{scene}{group[:2]}_{FRAME:02d}.tif")


def fetch(group):
    with zipfile.ZipFile(Remote(MIDV, template(group) + ".zip")) as archive:
        labels(archive, group)
        if group in GROUPS:
            for scene in SCENES:
                frame(archive, group, scene)
        print(group, "verified", flush=True)


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(fetch, (*GROUPS, *EXCLUDED)))
