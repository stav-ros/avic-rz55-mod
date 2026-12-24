"""Step 2: replace the Japanese texts in initDB.dat with English ones.

Texts are overwritten in place, so an English text may never need more bytes than the Japanese one it replaces.
That rule is why some labels are so short (BND, LST, PHON). The tables come from the RZ09 community projects;
translations/additions.tsv holds what we shortened or added. It is keyed by a hash of the Japanese text, so this
repository does not carry the original texts; build/replacements.tsv lists both languages after a run.
"""
import collections
import csv
import hashlib
import json
import re

import paths

JAPANESE = re.compile("[\u3040-\u30ff\u4e00-\u9fff]")
CYRILLIC = re.compile("[\u0400-\u04ff]")
# Cyrillic letters that look Latin and slipped into Russian-made tables.
HOMOGLYPHS = str.maketrans("АВЕКМНОРСТХаеорсух", "ABEKMHOPCTXaeopcyx")
PLACEHOLDER = re.compile(r"%[-+ #0]*\d*(?:\.\d+)?(?:hh|h|ll|l|I64)?[diouxXeEfgGcsSp%]|\{\d+\}")


def records(path):
    raw = path.read_bytes()
    text = raw.decode("utf-16" if raw[:2] == b"\xff\xfe" else ("utf-16-le" if b"\0" in raw[:200] else "utf-8-sig"))
    table = {}
    for record in re.split(r"\r?\n(?=[0-9A-Fa-f]{8}\t)", text):
        fields = record.rstrip("\r\n").split("\t")
        if len(fields) >= 3 and fields[-1]:
            table[fields[-2]] = fields[-1]
    return table


def gpt_table(path):
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-16", "utf-16-le"):
        try:
            loaded = json.loads(raw.decode(encoding).lstrip("\ufeff"))
            break
        except (UnicodeError, json.JSONDecodeError):
            continue
    return {i["original"]: i["translation"] for i in loaded if i.get("translation")}


def key(japanese):
    return hashlib.sha1(japanese.encode("utf-16-le")).hexdigest()[:16]


class Additions:
    """One table of additions.tsv, looked up like a dictionary of Japanese texts."""

    def __init__(self, name):
        lines = (paths.ROOT / "translations/additions.tsv").read_text(encoding="utf-8").splitlines()[1:]
        rows = [line.split("\t") for line in lines]
        self.table = {k: json.loads(f'"{english}"') for table, k, english in rows if table == name}

    def get(self, japanese):
        return self.table.get(key(japanese))


def spans(data):
    """(start, end) of every text; texts end with 0 and unused space is filled with FF."""
    found, start = [], None
    for i in range(int.from_bytes(data[8:12], "little"), len(data) - 1, 2):
        unit = data[i:i + 2]
        if unit == b"\xff\xff":
            start = None
        elif unit == b"\0\0":
            if start is not None:
                found.append((start, i))
            start = None
        elif start is None:
            start = i
    return found


def main():
    repos = paths.THIRD_PARTY
    # Earlier sources win. The first four were made by people, the next two by machine.
    sources = [("EKibort", records(repos / "EKibort-RZ09/translation.txt")),
               ("alexk838", records(repos / "alexk838-RZ09/translation.txt")),
               ("Maccony", records(repos / "Maccony-AVIC-RZ09/translation.txt")),
               ("DJAGER47", records(repos / "DJAGER47-Pioneer-radio-translator/translation.txt")),
               ("DJAGER47 (GPT)", gpt_table(repos / "DJAGER47-Pioneer-radio-translator/translate_gpt.json")),
               ("Maccony (Google)", records(repos / "Maccony-AVIC-RZ09/parsed104_tr_all.txt")),
               ("our shortened", Additions("shortened")),
               ("our additions", Additions("gap"))]
    original = (paths.EXTRACTED / "initDB.dat").read_bytes()
    new, rows, total = bytearray(original), [], 0
    rejected, used = collections.Counter(), collections.Counter()
    for start, end in spans(original):
        text = original[start:end].decode("utf-16-le", "replace")
        if not JAPANESE.search(text):
            continue
        total += 1
        for label, table in sources:
            english = table.get(text)
            if not english:
                continue
            mapped = english.translate(HOMOGLYPHS)
            # A stray look-alike letter is fine; anything more is a Russian translation.
            if len(CYRILLIC.findall(english)) > 2 or CYRILLIC.search(mapped):
                rejected["Russian, not English"] += 1
                continue
            encoded = mapped.encode("utf-16-le")
            if len(encoded) > end - start:
                rejected["too long"] += 1
            elif sorted(PLACEHOLDER.findall(mapped)) != sorted(PLACEHOLDER.findall(text)):
                rejected["placeholders differ"] += 1
            else:
                new[start:end] = encoded + b"\0" * (end - start - len(encoded))
                used[label] += 1
                rows.append((f"{start:#08x}", label, text.replace("\n", "\\n"), mapped.replace("\n", "\\n")))
                break
    paths.TRANSLATED.write_bytes(new)
    with open(paths.BUILD / "replacements.tsv", "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["offset", "source", "japanese", "english"])
        writer.writerows(rows)
    print(f"replaced {len(rows)} of {total} Japanese texts ({len(rows) / total:.1%})")
    print("by source:", dict(used))
    print("not usable:", dict(rejected))


if __name__ == "__main__":
    main()
