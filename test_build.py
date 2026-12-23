"""Tests for build.py. Run: python3 -m unittest"""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import build

HERE = Path(__file__).parent


class RealLessons(unittest.TestCase):
    def test_the_lessons_in_this_repository_are_good(self):
        lessons, problems = build.read_lessons(HERE / "lessons")
        self.assertEqual([], problems + build.check(lessons))

    def test_build_writes_one_file(self):
        with tempfile.TemporaryDirectory() as out:
            run = [sys.executable, str(HERE / "build.py"), "--version", "7", "--out", out]
            subprocess.run(run, check=True, capture_output=True)
            bundle = json.loads((Path(out) / "lessons.json").read_text(encoding="utf-8"))
        self.assertEqual((1, 7), (bundle["format"], bundle["version"]))
        self.assertEqual(list(range(1, len(bundle["lessons"]) + 1)), [l["order"] for l in bundle["lessons"]])

    def test_a_problem_stops_the_build(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "01-x.json").write_text("{oops", encoding="utf-8")
            run = [sys.executable, str(HERE / "build.py"), "--version", "7", "--out", d + "/out", "--lessons", d]
            r = subprocess.run(run, capture_output=True, text=True)
            self.assertEqual(1, r.returncode)
            self.assertIn("01-x", r.stdout)
            self.assertFalse((Path(d) / "out" / "lessons.json").exists())


class Rules(unittest.TestCase):
    """Breaks one thing at a time in the real lessons and expects a problem that names the lesson."""

    @classmethod
    def setUpClass(cls):
        cls.good, _ = build.read_lessons(HERE / "lessons")

    def expect(self, change, words, lesson=1):
        lessons = copy.deepcopy(self.good)
        change(lessons[lesson])
        problems = build.check(lessons)
        self.assertTrue(any(lessons[lesson]["id"] in p and words in p for p in problems), problems)

    def test_order(self): self.expect(lambda l: l.update(order=40), "order")
    def test_id_with_other_characters(self): self.expect(lambda l: l.update(id="02 Où/x"), "small letters")
    def test_chain(self): self.expect(lambda l: l["unlock"].update(afterLesson=None), "afterLesson")
    def test_min_known_words(self): self.expect(lambda l: l["unlock"].update(minKnownWords=3), "minKnownWords")
    def test_level(self): self.expect(lambda l: l.update(level="B2"), "level")
    def test_type(self): self.expect(lambda l: l.update(type="song"), "type")
    def test_first_line_marked(self): self.expect(lambda l: l["lines"][0].update(startsPart=True), "startsPart")
    def test_unknown_field(self): self.expect(lambda l: l.update(titel="x"), "titel")
    def test_missing_field(self): self.expect(lambda l: l.pop("topic"), "topic")
    def test_wrong_kind_of_value(self): self.expect(lambda l: l.update(title=5), "title")
    def test_no_lines(self): self.expect(lambda l: l.update(lines=[]), "lines")
    def test_plain_space_before_a_question_mark(self): self.expect(lambda l: l.update(title="Combien ?"), "no-break")
    def test_too_few_key_words(self): self.expect(lambda l: l.update(keyWords=l["keyWords"][:3]), "key words")
    def test_key_word_not_in_the_text(self): self.expect(lambda l: l["keyWords"][0].update(fr="zèbre"), "zèbre")
    def test_empty_key_word(self): self.expect(lambda l: l["keyWords"][0].update(fr=" "), "empty")
    def test_key_word_without_letters(self): self.expect(lambda l: l["keyWords"][0].update(fr="."), "no letters")
    def test_empty_meaning(self): self.expect(lambda l: l["keyWords"][0].update(en=""), "empty")
    def test_empty_title(self): self.expect(lambda l: l.update(title=""), "empty")
    def test_empty_translation(self): self.expect(lambda l: l["lines"][0].update(en=" "), "empty")
    def test_empty_token(self): self.expect(lambda l: l["lines"][0]["tokens"][0].update(t=""), "empty")

    def test_empty_card(self):
        self.expect(lambda l: l["lines"][0]["tokens"].append({"t": "eau", "card": {"fr": "", "en": "water"}}), "empty")

    def test_unknown_field_in_a_token(self): self.expect(lambda l: l["lines"][0]["tokens"][0].update(colour="red"), "colour")

    def test_word_without_a_meaning(self):
        def change(l):
            token = next(t for t in l["lines"][0]["tokens"] if not t.get("punct"))
            token.pop("g", None)
            token.pop("card", None)
        self.expect(change, "no meaning")

    def test_curly_apostrophe(self):
        self.expect(lambda l: l["lines"][0]["tokens"].append({"t": "l\u2019eau", "g": "water"}), "apostrophe")

    def test_key_word_used_twice(self):
        first = self.good[0]["keyWords"][0]
        self.expect(lambda l: l["keyWords"].__setitem__(0, dict(first)), "also in")

    def test_reuses_earlier_words(self):
        def change(l):
            l["lines"] = [{"en": "Hi.", "tokens": [{"t": "zut", "g": "darn"}]}]
        self.expect(change, "reuse")

    def test_a_new_lesson_can_go_first_and_the_others_keep_their_ids(self):
        lessons = copy.deepcopy(self.good)
        a, b = lessons[0], lessons[1]  # swap the first two: only order and the chain change
        a["order"], b["order"] = 2, 1
        a["unlock"]["afterLesson"], b["unlock"]["afterLesson"] = b["id"], None
        lessons[2]["unlock"]["afterLesson"] = a["id"]
        self.assertFalse([p for p in build.check(lessons) if "reuse" not in p])

    def test_same_id_twice(self):
        lessons = copy.deepcopy(self.good) + [copy.deepcopy(self.good[0])]
        self.assertTrue(any("twice" in p for p in build.check(lessons)))


if __name__ == "__main__":
    unittest.main()
