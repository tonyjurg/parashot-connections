"""Rebuild the static Connections explorer from the pinned 2021 TF exports.

Usage: python scripts/build_connections.py --download /tmp/parashot-tf
Omit --download to reuse the local TF files. Standard library only.
"""
import argparse
import json
import math
from collections import Counter, defaultdict
from itertools import combinations, islice
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs"
BHSA = "f69b43c53344ab42d3f62f1cb4088632da896d4d"
PARALLELS = "d0b3b42ab79b35d1ef349bda9dc1e62b2a56486e"
WORDS = ("lex", "lex_utf8", "gloss", "g_word_utf8", "trailer_utf8")
BOOKS = ["Gen", "Ex", "Lev", "Num", "Deut"]
RARE = 10
LENGTHS = range(3, 7)


def download(folder):
    folder.mkdir(exist_ok=True, parents=True)
    for name in (*WORDS, "oslots", "verse", "chapter", "crossref"):
        repo, ref = ("parallels", PARALLELS) if name == "crossref" else ("bhsa", BHSA)
        url = f"https://raw.githubusercontent.com/ETCBC/{repo}/{ref}/tf/2021/{name}.tf"
        with urlopen(url, timeout=90) as response:
            (folder / f"{name}.tf").write_bytes(response.read())


def rows(folder, name):
    """Read the specific dense TF exports used here. Empty word strings matter."""
    with (folder / f"{name}.tf").open(encoding="utf-8") as source:
        for line in source:
            if line == "\n":
                break
        for line in source:
            yield line.rstrip("\n")


def edges(lines):
    # In a two-column TF edgeValues row the source increments implicitly.
    node = 0
    for line in lines:
        if not line:
            continue
        *src, targets, score = line.split("\t")
        node = int(src[0]) if src else node + 1
        for group in targets.split(","):
            limits = group.split("-")
            for end in range(int(limits[0]), int(limits[-1]) + 1):
                yield (node, end), int(score)


def portions():
    parts = json.loads((ROOT / "scripts" / "portions.json").read_text(encoding="utf-8"))
    if len(parts) != 54:
        raise ValueError("Expected 54 weekly portions")
    for number, part in enumerate(parts, 1):
        if not part["path"].startswith(f"WeeklyParasha/{number:02d}%20-"):
            raise ValueError(f"Unexpected reading order at {number}")
    return parts


def objects(folder, name, first):
    data = rows(folder, name)
    for line in data:
        if line.startswith(f"{first}\t"):
            yield line.split("\t")[1]
            yield from data
            return
    raise ValueError(f"Missing {name} node {first}")


def corpus(folder, parts):
    # Node boundaries are specific to BHSA 2021, otype.tf and oslots.tf.
    first, count, slots = 1414389, 5853, 112927
    features = [list(islice(rows(folder, key), slots)) for key in WORDS]
    lexicon, ids, tokens = {}, {}, []
    for lex, hebrew, gloss, surface, tail in zip(*features, strict=True):
        if not lex or "\t" in lex or "\t" in surface:
            raise ValueError("Unexpected word feature format")
        index = ids.setdefault(lex, len(ids))
        lexicon.setdefault(index, [lex, hebrew, gloss, 0])[3] += 1
        tokens.append([index, surface, tail])
    if len(tokens) != slots or len(ids) != 3514:
        raise ValueError("Incomplete Torah lexicon")

    limits = list(islice(rows(folder, "oslots"), 5))
    book_ends = [int(x.split("-")[-1]) for x in limits]
    spans = islice(rows(folder, "oslots"), first - 426591, first - 426591 + count)
    chapters = objects(folder, "chapter", first)
    verses = objects(folder, "verse", first)
    readings = [[] for _ in parts]
    owners = {}
    i = book = prev = 0
    for node, (span, ch, v) in enumerate(zip(spans, chapters, verses), first):
        lo, hi = map(int, span.split("-"))
        ref = f"{ch}:{v}"
        part = parts[i]
        if (lo != prev + 1 or book != part["book"] or
                (not readings[i] and ref != part["start"]) or hi > book_ends[book]):
            raise ValueError(f"Gap or overlap at {BOOKS[book]} {ref}, {part['name']}")
        owners[node] = (i, len(readings[i]))
        readings[i].append([ref, tokens[lo - 1:hi]])
        if ref == part["end"]:
            i += 1
        if hi == book_ends[book]:
            book += 1
        prev = hi
    if (i, book, prev, len(owners)) != (54, 5, slots, count):
        raise ValueError("Torah coverage failed")

    links = defaultdict(list)
    refs = dict(edges(rows(folder, "crossref")))
    if len(refs) != 31742 or any(refs.get((b, a)) != s for (a, b), s in refs.items()):
        raise ValueError("Expected reciprocal 2021 verse edges")
    for (a, b), score in refs.items():
        if a < b and a in owners and b in owners:
            (x, left), (y, right) = owners[a], owners[b]
            if x != y:
                links[f"{x}-{y}"].append([left, right, score])
    for pairs in links.values():
        pairs.sort(key=lambda triple: -triple[2])
    return list(lexicon.values()), readings, links


def profile(reading, lexicon):
    counts, grams = Counter(), {n: set() for n in LENGTHS}
    for _, words in reading:
        seq = tuple(w[0] for w in words)
        counts.update(seq)
        for n in LENGTHS:
            grams[n].update(seq[k:k + n] for k in range(len(seq) - n + 1))
    rare = {i for i in counts if lexicon[i][3] <= RARE}
    return counts, rare, grams


def matrices(readings, lexicon, links):
    profiles = [profile(r, lexicon) for r in readings]
    size = len(profiles)
    df = Counter(i for counts, _, _ in profiles for i in counts)
    idf = [1 + math.log((1 + size) / (1 + df[i])) for i in range(len(lexicon))]
    norms = []
    for counts, _, _ in profiles:
        vector = {i: (1 + math.log(c)) * idf[i] for i, c in counts.items()}
        norm = math.sqrt(sum(x * x for x in vector.values()))
        norms.append({i: x / norm for i, x in vector.items()})
    keys = ["rare", "jaccard", "cosine", "crossref", *(f"seq{n}" for n in LENGTHS)]
    result = {key: [[None] * size for _ in profiles] for key in keys}
    for x, y in combinations(range(size), 2):
        a, r, g = profiles[x]
        b, s, h = profiles[y]
        shared = a.keys() & b.keys()
        scores = dict(rare=len(r & s), jaccard=len(shared) / len(a.keys() | b.keys()),
                      cosine=math.fsum(norms[x][i] * norms[y][i] for i in shared),
                      crossref=len(links.get(f"{x}-{y}", [])))
        for n in LENGTHS:
            scores[f"seq{n}"] = len(g[n] & h[n])
        for key, value in scores.items():
            result[key][x][y] = result[key][y][x] = round(value, 8)
    return result, idf


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8")


def build(folder, out=OUT):
    parts = portions()
    lexicon, readings, links = corpus(folder, parts)
    scores, idf = matrices(readings, lexicon, links)
    out.mkdir(exist_ok=True, parents=True)
    for b, book in enumerate(BOOKS):
        write(out / f"{book}.json", {i: r for i, r in enumerate(readings) if parts[i]["book"] == b})
    write(out / "matrix.json", dict(parts=parts, books=BOOKS, scores=scores, rare=RARE,
                                    lexicon=lexicon, idf=idf, links=links,
                                    bhsa=BHSA, parallels=PARALLELS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    if args.download:
        download(args.folder)
    build(args.folder)
