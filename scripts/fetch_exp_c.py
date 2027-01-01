#!/usr/bin/env python3
"""Download the public run records used in Experiment C. Usage: fetch_exp_c.py FILE_LIST DATA_DIR

FILE_LIST is results/exp_c_files.txt (paths in the Hugging Face dataset benchflow/skillsbench-leaderboard).
Files that are already there are skipped. On Windows give DATA_DIR with the \\\\?\\ prefix, since some paths are long.
"""
import concurrent.futures as cf
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

COMMIT = "f104580363a9642563593c475620196ecd36687d"
BASE = f"https://huggingface.co/datasets/benchflow/skillsbench-leaderboard/resolve/{COMMIT}/"
wait_until = [0.0]


def get(name, root):
    out = os.path.join(root, *name.split("/"))
    if os.path.exists(out) and os.path.getsize(out):
        return None
    err = ""
    for _ in range(12):
        time.sleep(max(0.0, wait_until[0] - time.time()))
        try:
            data = urllib.request.urlopen(BASE + urllib.parse.quote(name), timeout=40).read()
            break
        except urllib.error.HTTPError as e:
            err = str(e)
            if e.code == 429:
                wait_until[0] = time.time() + int(e.headers.get("Retry-After") or 60) + 2
            else:
                time.sleep(3)
        except OSError as e:
            err = str(e)
            time.sleep(3)
    else:
        return name, err
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out + ".part", "wb") as fh:
        fh.write(data)
    os.replace(out + ".part", out)
    return None


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        files = [x.strip() for x in fh if x.strip()]
    with cf.ThreadPoolExecutor(10) as ex:
        bad = [r for r in ex.map(lambda f: get(f, sys.argv[2]), files) if r]
    print(len(files), "files,", len(bad), "failed", bad[:3])
    sys.exit(bool(bad))
