#!/usr/bin/env python3
"""Derive a draft output contract from the task statement.

Reads the task text and extracts what it says about the deliverable: output
paths, formats, JSON keys, CSV columns, and numeric precision. Writes a
contract.json ready for check_deliverable.py, with the sentence that justified
each constraint recorded alongside it.

This is a draft, not an answer. Confirm every field against the task before
building, and delete anything the task did not actually say. The generator is
deliberately conservative: it would rather miss a constraint than invent one.

Usage:
    python3 derive_contract.py task.md                  # print the draft
    python3 derive_contract.py task.md -o contract.json # write it
    python3 derive_contract.py -                        # read stdin
"""

from __future__ import annotations

import json
import os
import re
import sys

WRITE_VERBS = (r"(?:sav|writ|creat|output|generat|produc|export|stor|emit|plac|dump|"
               r"fill|populat|complet|append|updat|submit|deliver|return|provid|put)\w*")

# "in a file `report.json`", "json file called `answers.json`", "named `out.csv`"
NAMED_FILE = re.compile(
    r"\b(?:file|report|answer|output|result)s?\s+(?:is\s+)?(?:call|nam|titl)ed\s+[`'\"]([\w./+{}-]+\.\w{1,6})[`'\"]"
    r"|\bin\s+a\s+(?:new\s+)?file\s+[`'\"]([\w./+{}-]+\.\w{1,6})[`'\"]"
    r"|\b(?:call|nam)ed\s+[`'\"]([\w./+{}-]+\.\w{1,6})[`'\"]", re.I)

# "... in `/root` folder", "under /app/output/", "to the dir `/root/x`"
DIR_CONTEXT = re.compile(r"\bin\s+[`'\"]?(/[\w./+-]*)[`'\"]?\s+(?:folder|directory|dir)\b", re.I)

# A path in backticks or quotes, or a bare absolute path with an extension.
PATH_IN_MARKUP = re.compile(r"[`'\"]([~/]?[\w./+{}-]*\.\w{1,6})[`'\"]")
PATH_BARE = re.compile(r"(?<![\w`'\"])(/[\w./+{}-]+\.\w{1,6})(?![\w`'\"])")
PATH_DIR = re.compile(r"[`'\"](/[\w./+-]+/)[`'\"]")

EXT_FORMAT = {
    "json": "json", "geojson": "json", "jsonl": "text", "ndjson": "text",
    "csv": "csv", "tsv": "tsv", "psv": "csv",
    "xlsx": "xlsx", "xlsm": "xlsx",
    "txt": "txt", "md": "txt", "yaml": "txt", "yml": "txt",
    "png": "exists", "jpg": "exists", "jpeg": "exists", "pdf": "exists",
    "docx": "exists", "pptx": "exists", "stl": "exists", "obj": "exists",
    "py": "exists", "sh": "exists", "zip": "exists", "parquet": "exists",
}

INPUT_HINT = re.compile(
    r"\b(?:read|load|input|given|provided|located|stored|found|is in|are in|"
    r"downloaded to|dataset|available)\b", re.I)

DECIMALS = re.compile(
    r"\b(?:round(?:ed)?(?:\s+\w+){0,3}?\s+to|to)\s+(\w+|\d+)\s+decimal", re.I)
WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
            "zero": 0, "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "0": 0}

COLUMN_CUE = re.compile(
    r"\bcolumns?\b[^.\n]{0,200}", re.I)
BACKTICKED = re.compile(r"`([A-Za-z_][\w .-]{0,40})`")

# Formatting constraints tasks state in prose.
NO_SCIENTIFIC = re.compile(r"\bno\b[^.\n]{0,60}\bscientific\s+notation\b", re.I)
NO_THOUSANDS = re.compile(
    r"\bno\b[^.\n]{0,60}\bcommas?\b|\bwithout\b[^.\n]{0,30}\bthousands?\s+separator", re.I)
NO_MISSING = re.compile(
    r"\bno\b[^.\n]{0,40}\b(?:missing|empty|blank|null)\b|"
    r"\b(?:every|each|all)\s+(?:row|cell|field|record)s?\s+must\b|"
    r"\bcomplete(?:ly)?\s+filled\b", re.I)


def sentences(text: str):
    # Deliberately does not split on ':' - task statements routinely write
    # "save it to the dir: `/root/out.csv`", and splitting there would detach
    # the path from the verb that says what to do with it.
    parts = re.split(r"(?<=[.!?])\s+|\n{2,}", text)
    return [p.strip() for p in parts if p.strip()]


# "to", "into" and "as" reliably introduce a destination. "at" and "in" do not:
# "given a file at X" and "save it in X" use the same preposition for opposite
# roles, so they are left to the input cues below.
OUTPUT_PREP = re.compile(
    r"\b(?:to|into|as)\s+(?:the\s+|a\s+|an\s+|new\s+|dir\s*|directory\s*|folder\s*|file\s*)*"
    r"[:\s]*$", re.I)

# Phrases that mark the path as something the agent was handed. Checked over a
# wider window than the preposition, because the cue is often a few words back:
# "You are given a PDF file at `X`", "the model described in `X`".
INPUT_CUE = re.compile(
    r"\b(?:given|provided|supplied|input|source|template|described|specified|"
    r"stored|located|available|contained|found|downloaded|read|reads|reading|"
    r"loads?|loading|based\s+on|using|use|according\s+to|refer\s+to|"
    r"you\s+have|you\s+will\s+be|there\s+is|is\s+in|are\s+in)\b", re.I)


def preceding_words(sent: str, path: str, span: int = 44) -> str:
    """The text just before a path mention, where its role is signalled."""
    idx = sent.find(path)
    if idx == -1:
        return ""
    start = max(0, idx - span)
    lead = sent[start:idx]
    # Drop the opening quote/backtick so the preposition sits at the end.
    return lead.rstrip("`'\"([ \t")


def strip_frontmatter(text: str) -> str:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[end + 4:]
    return text


def fenced_blocks(text: str):
    for m in re.finditer(r"```(\w*)\n(.*?)```", text, re.S):
        yield m.group(1).lower(), m.group(2)


def json_keys_from_block(block: str):
    """Top-level and nested key names from a JSON-ish skeleton.

    Task statements show structure with placeholders, ellipses and trailing
    commas, so this cannot use json.loads. It walks brace depth and records
    quoted keys with the depth they appear at.
    """
    keys = []
    depth = 0
    in_str = False
    esc = False
    buf = ""
    pending = None
    for ch in block:
        if esc:
            buf += ch
            esc = False
            continue
        if ch == "\\" and in_str:
            esc = True
            continue
        if ch == '"':
            if in_str:
                pending = buf
                buf = ""
                in_str = False
            else:
                in_str = True
                buf = ""
            continue
        if in_str:
            buf += ch
            continue
        if ch == ":" and pending is not None:
            keys.append((depth, pending))
            pending = None
        elif ch in "{[":
            depth += 1
            pending = None
        elif ch in "}]":
            depth -= 1
            pending = None
        elif ch == ",":
            pending = None
    top = [k for d, k in keys if d == 1]
    nested = [k for d, k in keys if d == 2]
    seen = set()
    top = [k for k in top if not (k in seen or seen.add(k))]
    seen = set()
    nested = [k for k in nested if not (k in seen or seen.add(k))]
    return top, nested


def block_top_level(block: str) -> str:
    for ch in block.strip():
        if ch == "[":
            return "array"
        if ch == "{":
            return "object"
    return ""


def find_output_paths(text: str):
    """Paths the task asks the agent to produce, with the justifying sentence."""
    found = {}
    for sent in sentences(text):
        cands = set(PATH_IN_MARKUP.findall(sent)) | set(PATH_BARE.findall(sent))
        named = {g for m in NAMED_FILE.finditer(sent) for g in m.groups() if g}
        cands |= named
        if not cands:
            continue
        writes = re.search(WRITE_VERBS, sent, re.I)
        required = re.search(r"\b(required to|must|should)\b", sent, re.I)
        looks_input = INPUT_HINT.search(sent)

        # "in json file called `answers.json` in `/root` folder" - rejoin the
        # filename with the directory stated in the same sentence.
        dirm = DIR_CONTEXT.search(sent)
        if dirm and named:
            base = dirm.group(1).rstrip("/")
            for n in list(named):
                if not n.startswith("/"):
                    cands.add(f"{base}/{n}")

        for path in cands:
            ext = path.rsplit(".", 1)[-1].lower()
            if ext not in EXT_FORMAT:
                continue
            score = 0
            if writes:
                score += 2
            if path in named:
                score += 2  # "a file called X" is an explicit deliverable
            if required:
                score += 1
            if looks_input and not writes:
                score -= 2
            if path.startswith("/"):
                score += 1

            # One sentence often names both an input and an output:
            # "compute the stats from `packets.pcap` and fill in `/root/out.csv`".
            # The preposition immediately before the path says which role it
            # plays, so it discriminates where a sentence-level verb cannot.
            lead = preceding_words(sent, path)
            if OUTPUT_PREP.search(lead):
                score += 2
            if INPUT_CUE.search(preceding_words(sent, path, span=55)):
                score -= 2

            if score < 2:
                continue
            prev = found.get(path)
            if prev is None or score > prev[0]:
                found[path] = (score, sent)
    return found



def expand_brace_range(path: str):
    """`paper{1-3}.pdf` -> three concrete paths."""
    m = re.search(r"\{(\d+)-(\d+)\}", path)
    if not m:
        return [path]
    lo, hi = int(m.group(1)), int(m.group(2))
    if hi - lo > 20 or hi < lo:
        return [path]
    return [path[:m.start()] + str(i) + path[m.end():] for i in range(lo, hi + 1)]


def columns_near(text: str, path: str):
    """Column names stated near a path mention."""
    idx = text.find(path)
    if idx == -1:
        return [], ""
    window = text[idx: idx + 500]
    m = COLUMN_CUE.search(window)
    if not m:
        return [], ""
    seg = m.group(0)
    cols = [c.strip() for c in BACKTICKED.findall(seg) if " " not in c.strip()]
    seen = set()
    cols = [c for c in cols if not (c in seen or seen.add(c))]
    return cols, seg.strip()


def derive(text: str) -> dict:
    text = strip_frontmatter(text)
    artifacts = []
    notes = []

    blocks = [(lang, b) for lang, b in fenced_blocks(text)
              if lang in ("json", "") and ("{" in b or "[" in b)]

    paths = find_output_paths(text)
    if not paths:
        notes.append("No output path found. If the task names one, add it by hand.")

    for path, (score, sent) in sorted(paths.items()):
        for concrete in expand_brace_range(path):
            ext = concrete.rsplit(".", 1)[-1].lower()
            fmt = EXT_FORMAT.get(ext, "exists")
            art = {"path": concrete, "format": fmt,
                   "source_quote": " ".join(sent.split())[:300]}

            if fmt == "json" and blocks:
                idx = text.find(path)
                best, best_dist = None, 10 ** 9
                for lang, b in blocks:
                    bidx = text.find(b)
                    dist = abs(bidx - idx)
                    if dist < best_dist:
                        best, best_dist = b, dist
                if best is not None and best_dist < 1500:
                    top, nested = json_keys_from_block(best)
                    tl = block_top_level(best)
                    if tl:
                        art["top_level"] = tl
                    if tl == "array" and nested:
                        art["record_required_keys"] = nested[:12]
                    elif top:
                        art["required_keys"] = top[:12]
                        if nested:
                            notes.append(
                                f"{concrete}: nested keys seen ({', '.join(nested[:6])}); "
                                "check them by hand, the deriver only asserts the top level.")

            if fmt in ("csv", "tsv"):
                cols, quote = columns_near(text, path)
                if cols:
                    art["required_columns"] = cols
                    art["exact_columns"] = True
                    art["min_rows"] = 1
                    if quote:
                        art["source_quote"] = " ".join(quote.split())[:300]
                else:
                    notes.append(f"{concrete}: no column names found; add required_columns by hand.")

                # Checks that do not need the column names, so they still apply
                # when the statement never lists them. A grader parsing numbers
                # rejects scientific notation whether or not the task says so;
                # drop this if the column is genuinely meant to hold one.
                art["forbid_scientific"] = True
                if NO_THOUSANDS.search(text):
                    art["forbid_thousands_sep"] = True
                if NO_MISSING.search(text):
                    art["no_missing"] = True

            m = DECIMALS.search(text)
            if m and fmt in ("csv", "tsv"):
                n = WORD_NUM.get(m.group(1).lower())
                if n is not None:
                    notes.append(
                        f"{concrete}: task mentions {n} decimal places; "
                        f'add "decimals": {{"<column>": {n}}} for the columns it applies to.')

            artifacts.append(art)

    if not artifacts:
        artifacts.append({"path": "<FILL IN: exact path from the task>",
                          "format": "json",
                          "source_quote": "<FILL IN: the sentence that says so>"})

    return {"artifacts": artifacts, "_notes": notes}


def main(argv) -> int:
    args = [a for a in argv[1:] if not a.startswith("-") or a == "-"]
    if not args:
        print(__doc__)
        return 2
    src = args[0]
    if src == "-":
        text = sys.stdin.read()
    else:
        if not os.path.exists(src):
            print(f"no such file: {src}")
            return 2
        with open(src, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()

    contract = derive(text)
    notes = contract.pop("_notes", [])

    out = json.dumps(contract, indent=2)
    dest = None
    for i, a in enumerate(argv):
        if a in ("-o", "--out") and i + 1 < len(argv):
            dest = argv[i + 1]
    if dest:
        with open(dest, "w", encoding="utf-8") as fh:
            fh.write(out + "\n")
        print(f"wrote {dest}")
    else:
        print(out)

    if notes:
        print("\nConfirm before using:", file=sys.stderr)
        for n in notes:
            print(f"  - {n}", file=sys.stderr)
    print("\nThis is a draft. Check every field against the task statement, delete",
          file=sys.stderr)
    print("anything the task did not say, and add what the deriver could not see.",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
