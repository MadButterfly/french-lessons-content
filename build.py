#!/usr/bin/env python3
"""Checks every lesson and joins them into one lessons.json for the app.

    python3 build.py --version 7 --out public

If anything is wrong it prints every problem, writes nothing and exits with 1.
"""
import argparse
import json
import re
import sys
from pathlib import Path

FORMAT = 1
MAX_BYTES = 2 * 1024 * 1024  # the app refuses anything bigger

# Field -> (kind of value, required). The app refuses fields it doesn't know, so typos are caught here.
LESSON = {"id": (str, True), "order": (int, True), "type": (str, True), "title": (str, True), "topic": (str, True),
          "level": (str, True), "unlock": (dict, True), "lines": (list, True), "keyWords": (list, True)}
UNLOCK = {"afterLesson": ((str, type(None)), False), "minKnownWords": (int, False)}
LINE = {"en": (str, True), "tokens": (list, True), "startsPart": (bool, False)}
TOKEN = {"t": (str, True), "g": ((str, type(None)), False), "punct": (bool, False), "card": ((dict, type(None)), False)}
CARD = {"fr": (str, True), "en": (str, True)}
KEY_WORD = {"fr": (str, True), "en": (str, True), "example": (str, True)}


def shape(value, fields, where):
    """Problems with the names and kinds of the fields in one JSON object."""
    if not isinstance(value, dict):
        return [f"{where}: should be an object in {{ }}"]
    out = [f"{where}: unknown field '{k}'" for k in value if k not in fields]
    for name, (kind, required) in fields.items():
        if name not in value:
            if required:
                out.append(f"{where}: '{name}' is missing")
        elif not isinstance(value[name], kind) or (kind is int and isinstance(value[name], bool)):
            out.append(f"{where}: '{name}' has the wrong kind of value")
        elif isinstance(value[name], str) and not value[name].strip():
            out.append(f"{where}: '{name}' is empty")
    return out


def lesson_shape(lesson, where):
    out = shape(lesson, LESSON, where)
    if out:
        return out
    out += shape(lesson["unlock"], UNLOCK, f"{where} unlock")
    for i, line in enumerate(lesson["lines"], 1):
        at = f"{where} line {i}"
        problems = shape(line, LINE, at)
        out += problems
        for j, token in enumerate([] if problems else line["tokens"], 1):
            wrong = shape(token, TOKEN, f"{at} word {j}")
            out += wrong
            if not wrong and token.get("card") is not None:
                out += shape(token["card"], CARD, f"{at} word {j} card")
    for i, word in enumerate(lesson["keyWords"], 1):
        out += shape(word, KEY_WORD, f"{where} key word {i}")
    return out


def normalize(s):
    """Two French strings are the same card when these are equal (the app's normalizeFr)."""
    return re.sub(r"\s+", " ", s.replace("\u2019", "'").replace("\u00a0", " ").strip()).lower()


def text_of(line):
    """The French sentence as the app shows it (the app's layoutLine)."""
    out, prev = "", None
    for token in line["tokens"]:
        t, punct = token["t"], token.get("punct", False)
        if prev is not None:
            if punct and t in list(",.…)"):
                pass
            elif punct and t in list("!?:;"):
                out += "\u00a0"
            elif prev.endswith("'") or prev == "(":
                pass
            else:
                out += " "
        out += t
        prev = t
    return out


def words(s):
    return re.sub(r"(?:[^\w-]|_)+", " ", normalize(s)).strip()


def check(lessons):
    """Every problem in the whole set, each starting with the lesson's id."""
    out = []
    for l in lessons:
        out += lesson_shape(l, str(l.get("id", "?")) if isinstance(l, dict) else "?")
    if out:
        return out  # the rules below need well-formed lessons

    lessons = sorted(lessons, key=lambda l: l["order"])
    ids, owner = set(), {}
    for i, l in enumerate(lessons):
        name = l["id"]
        if name in ids:
            out.append(f"{name}: this id is used twice")
        ids.add(name)
        if l["order"] != i + 1:
            out.append(f"{name}: order is {l['order']}, expected {i + 1}")
        # An id never changes, even when lessons are reordered: progress on the phone belongs to it.
        if not re.fullmatch(r"[a-z0-9-]+", name):
            out.append(f"{name}: the id should have only small letters a-z, digits and hyphens")
        before = lessons[i - 1]["id"] if i else None
        if l["unlock"].get("afterLesson") != before:
            out.append(f"{name}: afterLesson should be {before}")
        if l["unlock"].get("minKnownWords", 0) != 0:
            out.append(f"{name}: minKnownWords should be 0")
        if l["level"] != "A1":
            out.append(f"{name}: level should be A1")
        if l["type"] != "text":
            out.append(f"{name}: type should be text")
        if not l["lines"] or any(not line["tokens"] for line in l["lines"]):
            out.append(f"{name}: lines are missing or empty")
        if not 6 <= len(l["keyWords"]) <= 8:
            out.append(f"{name}: {len(l['keyWords'])} key words, expected 6 to 8")

        for s in [l["title"], l["topic"]] + [k["example"] for k in l["keyWords"]]:
            if re.search(r" [!?:;]", s):
                out.append(f"{name}: '{s}' needs a no-break space before ! ? : ;")
        if l["lines"] and l["lines"][0].get("startsPart"):
            out.append(f"{name}: the first line always starts a part, so leave startsPart out of it")
        tokens = [t for line in l["lines"] for t in line["tokens"]]
        for t in tokens:
            if not t.get("punct") and not (t.get("g") or "").strip() and not t.get("card"):
                out.append(f"{name}: '{t['t']}' has no meaning")
            if "\u2019" in t["t"]:
                out.append(f"{name}: '{t['t']}' has a curly apostrophe, use '")

        text = " ".join(normalize(text_of(line)) for line in l["lines"])
        cards = {normalize(t["card"]["fr"]) for t in tokens if t.get("card")}
        plain = " " + " ".join(words(text_of(line)) for line in l["lines"]) + " "
        reused = {w for w in owner if f" {words(w)} " in plain}
        if i and len(reused) < 2:
            out.append(f"{name}: should reuse at least 2 key words from earlier lessons, has {len(reused)}")
        for k in l["keyWords"]:
            key = normalize(k["fr"])
            if not re.search(r"[^\W_]", key):
                out.append(f"{name}: key word '{k['fr']}' has no letters")
            if key not in text and key not in cards:
                out.append(f"{name}: key word '{k['fr']}' is not in the text")
            if key in owner:
                out.append(f"{name}: key word '{k['fr']}' is also in {owner[key]}")
            owner.setdefault(key, name)
    return out


def read_lessons(folder):
    lessons, problems = [], []
    for path in sorted(Path(folder).glob("*.json")):
        try:
            lesson = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            problems.append(f"{path.stem}: not valid JSON: {e}")
            continue
        if not isinstance(lesson, dict) or lesson.get("id") != path.stem:
            problems.append(f"{path.stem}: the id inside should be the same as the file name")
        lessons.append(lesson)
    if not lessons and not problems:
        problems.append(f"{folder}: no lessons found")
    return lessons, problems


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", type=int, required=True, help="must be higher than the last published one")
    p.add_argument("--out", required=True)
    p.add_argument("--lessons", default=Path(__file__).parent / "lessons")
    args = p.parse_args()

    lessons, problems = read_lessons(args.lessons)
    problems += check(lessons)
    if args.version < 1:
        problems.append("--version should be 1 or more")
    data = b""
    if not problems:
        bundle = {"format": FORMAT, "version": args.version, "lessons": sorted(lessons, key=lambda l: l["order"])}
        data = json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(data) > MAX_BYTES:
            problems.append(f"lessons.json would be {len(data)} bytes; the app accepts {MAX_BYTES}")
    if problems:
        print("\n".join(problems))
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "lessons.json").write_bytes(data)
    print(f"{len(lessons)} lessons, version {args.version}, {len(data) // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
