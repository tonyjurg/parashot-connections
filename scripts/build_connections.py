"""Rebuild the static Connections explorer from the pinned 2021 TF exports.

Usage: python scripts/build_connections.py --download /tmp/parashot-tf
Omit --download to reuse the local TF files. Standard library only.
"""
import argparse
import hashlib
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
BHSADDONS = "fec3c4cecd53e73fe1f5128f87f4500cca6b465f"
ADDON_HASHES = {
    "parashanum": "dbfa155846d8eef9c2975591d4904671ea069a320091e9343edd6176e4dd2843",
    "parashaverse": "81fe55fb00884e5f9f873f88bfc816359886ff79c4e1559e75a1efb04fc22ac1",
}
FIRST_VERSE = 1414389
TORAH_VERSES = 5853
WORDS = ("lex", "lex_utf8", "gloss", "g_word_utf8", "trailer_utf8")
STRUCTURES = ("sentence", "clause", "phrase")
BOOKS = ["Gen", "Ex", "Lev", "Num", "Deut"]
RARE = 10
LENGTHS = range(3, 7)


def download(folder):
    folder.mkdir(exist_ok=True, parents=True)
    sources = (
        ("ETCBC/bhsa", BHSA, (*WORDS, "otype", "oslots", "verse", "chapter")),
        ("ETCBC/parallels", PARALLELS, ("crossref",)),
        ("tonyjurg/BHSaddons", BHSADDONS, ADDON_HASHES),
    )
    for repo, ref, features in sources:
        for name in features:
            url = f"https://raw.githubusercontent.com/{repo}/{ref}/tf/2021/{name}.tf"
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


def portion_labels():
    parts = json.loads((ROOT / "scripts" / "portions.json").read_text(encoding="utf-8"))
    if len(parts) != 54:
        raise ValueError("Expected 54 weekly portions")
    for number, part in enumerate(parts, 1):
        if set(part) != {"name", "path"}:
            raise ValueError("portions.json must contain only display names and page paths")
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


def addon_values(folder, name):
    """The pinned features start at the first BHSA verse and use one line per node."""
    path = folder / f"{name}.tf"
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != ADDON_HASHES[name]:
        raise ValueError(f"Missing or changed BHSaddons {path.name}. Refresh with --download.")
    values = objects(folder, name, FIRST_VERSE)
    return islice(values, TORAH_VERSES)


def assignments(numbers, positions):
    """Yield zero-based (portion, verse within portion) in BHSA verse-node order."""
    previous = position = 0
    for node, (number, ordinal) in enumerate(zip(numbers, positions, strict=True), FIRST_VERSE):
        if not number.isdecimal() or not 1 <= int(number) <= 54:
            raise ValueError(f"Invalid parashanum at BHSA verse node {node}")
        current = int(number)
        if current == previous + 1:
            position = 0
        elif current != previous:
            raise ValueError(f"Discontinuous parashanum at BHSA verse node {node}")
        # In this revision only Genesis has parashaverse. Never use it to split readings.
        if ordinal and ordinal != str(position + 1):
            raise ValueError(f"Inconsistent parashaverse at BHSA verse node {node}")
        yield current - 1, position
        previous = current
        position += 1


def structures(folder, slots):
    """Resolve each Torah slot to its BHSA sentence, clause and phrase node."""
    ranges = {}
    for line in rows(folder, "otype"):
        span, kind = line.split("\t")
        if kind in STRUCTURES:
            ranges[kind] = tuple(map(int, span.split("-")))
    last_node = max(ranges[kind][1] for kind in STRUCTURES)
    membership = [[None] * len(STRUCTURES) for _ in range(slots)]
    node = 0
    for line in rows(folder, "oslots"):
        *source, targets = line.split("\t")
        node = int(source[0]) if source else node + 1
        if node > last_node:
            break
        for index, kind in enumerate(STRUCTURES):
            first, last = ranges[kind]
            if not first <= node <= last:
                continue
            # A node can have several discontinuous slot ranges.
            for group in targets.split(","):
                limits = group.split("-")
                start, end = int(limits[0]), int(limits[-1])
                for slot in range(start, min(end, slots) + 1):
                    if membership[slot - 1][index] is not None:
                        raise ValueError(f"Overlapping {kind} membership at slot {slot}")
                    membership[slot - 1][index] = node
    if any(None in units for units in membership):
        raise ValueError("Incomplete BHSA structural membership")
    return membership


def corpus(folder, parts):
    # Node boundaries are specific to BHSA 2021, otype.tf and oslots.tf.
    first, count, slots = FIRST_VERSE, TORAH_VERSES, 112927
    features = [list(islice(rows(folder, key), slots)) for key in WORDS]
    lexicon, ids, tokens = {}, {}, []
    for lex, hebrew, gloss, surface, tail, units in zip(*features, structures(folder, slots), strict=True):
        if not lex or "\t" in lex or "\t" in surface:
            raise ValueError("Unexpected word feature format")
        index = ids.setdefault(lex, len(ids))
        lexicon.setdefault(index, [lex, hebrew, gloss, 0])[3] += 1
        tokens.append([index, surface, tail, *units])
    if len(tokens) != slots or len(ids) != 3514:
        raise ValueError("Incomplete Torah lexicon")

    limits = list(islice(rows(folder, "oslots"), 5))
    book_ends = [int(x.split("-")[-1]) for x in limits]
    spans = islice(rows(folder, "oslots"), first - 426591, first - 426591 + count)
    chapters = islice(objects(folder, "chapter", first), count)
    verses = islice(objects(folder, "verse", first), count)
    membership = assignments(addon_values(folder, "parashanum"),
                             addon_values(folder, "parashaverse"))
    readings = [[] for _ in parts]
    owners = {}
    book = prev = 0
    aligned = zip(spans, chapters, verses, membership, strict=True)
    for node, (span, ch, v, (i, offset)) in enumerate(aligned, first):
        lo, hi = map(int, span.split("-"))
        ref = f"{ch}:{v}"
        part = parts[i]
        if offset == 0:
            part.update(book=book, start=ref)
        if (lo != prev + 1 or hi < lo or hi > book_ends[book] or
                part["book"] != book or offset != len(readings[i])):
            raise ValueError(f"Invalid alignment at BHSA verse node {node}, {part['name']}")
        part["end"] = ref
        owners[node] = (i, offset)
        readings[i].append([ref, tokens[lo - 1:hi]])
        if hi == book_ends[book]:
            book += 1
        prev = hi
    if not all(readings) or (book, prev, len(owners)) != (5, slots, count):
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


def write_readings(out, readings):
    folder = out / "parashot"
    folder.mkdir(exist_ok=True, parents=True)
    for number, reading in enumerate(readings, 1):
        write(folder / f"{number:02d}.json", reading)


def build(folder, out=OUT):
    parts = portion_labels()
    lexicon, readings, links = corpus(folder, parts)
    scores, idf = matrices(readings, lexicon, links)
    out.mkdir(exist_ok=True, parents=True)
    write_readings(out, readings)
    write(out / "matrix.json", dict(parts=parts, books=BOOKS, scores=scores, rare=RARE,
                                    lexicon=lexicon, idf=idf, links=links,
                                    bhsa=BHSA, parallels=PARALLELS, bhsaddons=BHSADDONS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    if args.download:
        download(args.folder)
    build(args.folder)
