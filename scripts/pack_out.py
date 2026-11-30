"""Before committing: drop bulky intermediates and split anything over 90 MB (GitHub limit is 100 MB)."""
import pathlib, sys
LIMIT = 90 * 1024 * 1024
targets = [pathlib.Path(a) for a in sys.argv[1:]] or [d for d in pathlib.Path("out").iterdir() if d.is_dir()]
for d in targets:
    if not d.is_dir():
        continue
    finals = list(d.glob("*_final.mp4"))
    if finals:
        for f in list(d.glob("*.mp4")):
            if not f.name.endswith("_final.mp4"):
                f.unlink()
    for f in list(d.glob("*")):
        if f.is_file() and f.stat().st_size > LIMIT and ".part" not in f.name:
            data_len = f.stat().st_size
            with open(f, "rb") as src:
                i = 0
                while True:
                    chunk = src.read(LIMIT)
                    if not chunk:
                        break
                    (d / f"{f.name}.part{i:02d}").write_bytes(chunk)
                    i += 1
            f.unlink()
            print("split", f, data_len, "into", i, "parts")
