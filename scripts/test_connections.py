"""Audit the published matrices against the downloadable Hebrew readings."""
import json
import math
import unittest
from tempfile import TemporaryDirectory
from collections import Counter
from itertools import combinations
from pathlib import Path

if __package__:
    from . import build_connections as builder
else:
    import build_connections as builder

OUT = Path(__file__).resolve().parents[1] / "docs"


def load(name):
    return json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))


class TestBoundaries(unittest.TestCase):
    def test_feature_changes_own_the_boundary(self):
        # The same verse changes owner when the feature changes on that node.
        self.assertEqual(list(builder.assignments(["1", "1", "2"], ["1", "2", ""])),
                         [(0, 0), (0, 1), (1, 0)])
        self.assertEqual(list(builder.assignments(["1", "2", "2"], ["1", "", ""])),
                         [(0, 0), (1, 0), (1, 1)])

    def test_bad_assignments(self):
        for numbers in (["2"], ["1", ""], ["1", "3"], ["1", "2", "1"], ["1", "55"]):
            with self.subTest(numbers=numbers), self.assertRaisesRegex(ValueError, "parashanum"):
                list(builder.assignments(numbers, [""] * len(numbers)))
        with self.assertRaisesRegex(ValueError, "parashaverse"):
            list(builder.assignments(["1", "2"], ["1", "2"]))
        with self.assertRaises(ValueError):
            list(builder.assignments(["1", "2"], ["1"]))

    def test_no_fallback_to_manual_ranges(self):
        self.assertTrue(all(set(p) == {"name", "path"} for p in builder.portion_labels()))
        with TemporaryDirectory() as tmp:
            for feature in builder.ADDON_HASHES:
                with self.assertRaisesRegex(ValueError, "BHSaddons"):
                    builder.addon_values(Path(tmp), feature)
                (Path(tmp) / f"{feature}.tf").write_bytes(b"unexpected data")
                with self.assertRaisesRegex(ValueError, "BHSaddons"):
                    builder.addon_values(Path(tmp), feature)


class TestConnections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load("matrix")
        cls.readings = {i: load(f"parashot/{i+1:02d}") for i in range(54)}
        cls.counts = [Counter(w[0] for _, words in cls.readings[i] for w in words) for i in range(54)]
        cls.scores = cls.data["scores"]

    def test_coverage(self):
        self.assertEqual({p.name for p in (OUT / "parashot").glob("*.json")},
                         {f"{i:02d}.json" for i in range(1, 55)})
        self.assertEqual(self.data["bhsaddons"], builder.BHSADDONS)
        self.assertEqual(len(self.data["parts"]), 54)
        self.assertEqual(sum(map(len, self.readings.values())), 5853)
        self.assertEqual(sum(c.total() for c in self.counts), 112927)
        self.assertEqual(len(self.data["lexicon"]), 3514)
        counts = sum(self.counts, Counter())
        self.assertEqual([counts[i] for i in range(len(counts))],
                         [entry[3] for entry in self.data["lexicon"]])
        refs = set()
        for i, part in enumerate(self.data["parts"]):
            self.assertEqual(self.readings[i][0][0], part["start"])
            self.assertEqual(self.readings[i][-1][0], part["end"])
            for ref, words in self.readings[i]:
                refs.add((part["book"], ref))
                self.assertTrue(words)
        self.assertEqual(len(refs), 5853)
        self.assertEqual(self.readings[16][-1][0], "20:26")
        self.assertEqual(self.readings[45][0][0], "7:12")
        self.assertEqual(self.readings[45][-1][0], "11:25")
        self.assertEqual(self.readings[53][-1][0], "34:12")
        text = "".join(surface + tail for _, surface, tail, *_ in self.readings[0][0][1])
        self.assertEqual(text.strip(), "בְּרֵאשִׁ֖ית בָּרָ֣א אֱלֹהִ֑ים אֵ֥ת הַשָּׁמַ֖יִם וְאֵ֥ת הָאָֽרֶץ׃")

    def test_structural_membership(self):
        for reading in self.readings.values():
            for _, words in reading:
                for _, _, _, sentence, clause, phrase in words:
                    self.assertTrue(1172308 <= sentence <= 1236024)
                    self.assertTrue(427559 <= clause <= 515689)
                    self.assertTrue(651573 <= phrase <= 904775)
        opening = self.readings[0][0][1]
        self.assertEqual(opening[0][3:], [1172308, 427559, 651573])
        self.assertEqual(opening[-1][3:], [1172308, 427559, 651576])
        # A discontinuous clause in Genesis 1:7 resumes after another clause.
        words = dict(self.readings[0])["1:7"]
        self.assertEqual([words[i][4] for i in (6, 11, 17)], [427578, 427579, 427578])

    def test_matrices(self):
        for matrix in self.scores.values():
            self.assertEqual(len(matrix), 54)
            for i, row in enumerate(matrix):
                self.assertEqual(len(row), 54)
                self.assertIsNone(row[i])
                for j, value in enumerate(row):
                    self.assertEqual(value, matrix[j][i])
        df = Counter(i for counts in self.counts for i in counts)
        vectors = []
        for counts in self.counts:
            v = {i: (1 + math.log(c)) * (1 + math.log(55 / (df[i] + 1)))
                 for i, c in counts.items()}
            vectors.append((v, math.hypot(*v.values())))
        for a, b in combinations(range(54), 2):
            left, right = set(self.counts[a]), set(self.counts[b])
            common = left & right
            self.assertAlmostEqual(self.scores["jaccard"][a][b], len(common) / len(left | right))
            self.assertEqual(self.scores["rare"][a][b],
                             sum(self.data["lexicon"][i][3] <= 10 for i in common))
            (x, nx), (y, ny) = vectors[a], vectors[b]
            self.assertAlmostEqual(self.scores["cosine"][a][b],
                                   sum(x[i]*y[i] for i in common) / (nx*ny))

    def test_sequences(self):
        for n in range(3, 7):
            sets = []
            for i in range(54):
                grams = set()
                for _, words in self.readings[i]:
                    ids = [w[0] for w in words]
                    grams.update(zip(*(ids[k:] for k in range(n))))
                sets.append(grams)
            for a, b in combinations(range(54), 2):
                self.assertEqual(len(sets[a] & sets[b]), self.scores[f"seq{n}"][a][b])

    def test_crossrefs(self):
        total = 0
        for a, b in combinations(range(54), 2):
            pairs = self.data["links"].get(f"{a}-{b}", [])
            self.assertEqual(len(pairs), self.scores["crossref"][a][b])
            self.assertEqual(len({(v, w) for v, w, _ in pairs}), len(pairs))
            for v, w, score in pairs:
                self.assertTrue(0 <= v < len(self.readings[a]))
                self.assertTrue(0 <= w < len(self.readings[b]))
                self.assertTrue(0 < score <= 100)
            total += len(pairs)
        self.assertEqual(total, 4368)


if __name__ == "__main__":
    unittest.main()
