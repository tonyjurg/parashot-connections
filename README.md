[![Project Status: WIP – Initial development is in progress, but there has not yet been a stable, usable release suitable for the public.](https://www.repostatus.org/badges/latest/wip.svg)](https://www.repostatus.org/#wip) 

# Parashot Connections

Explore all 1,431 pairs of weekly Torah portions in a 54 × 54 heatmap. Compare rare lemmas, sequences of three to six lemmas, Jaccard similarity, TF-IDF cosine similarity and ETCBC cross-references. Choose a match to read the Hebrew verses and export the selected matrix as CSV.


## Link a weekly page

Once the site is published, add a link like this to a weekly page in the original repository.

```markdown
[Explore connections with Miketz](https://tonyjurg.github.io/Parashot-Connections/#a=10)
```

Change `10` to the reading number from 1 to 54. For a specific pair and method, use **Copy link** in the explorer. For example, `#a=17&b=45&m=seq&n=6` compares Yitro with Va’etchanan using six-lemma sequences.

To preview locally, run `python -m http.server 8000 --directory docs` and open <http://localhost:8000/>. For use without a server, generate the offline HTML file below.

## Rebuild

The explorer has no runtime APIs or CDN dependencies. Use Python 3.10+ and the standard library.
The following commands run from the repository root. Keep the downloaded TF cache outside the site.

```sh
python scripts/build_connections.py --download ../parashot-tf-2021
python scripts/test_connections.py
python scripts/offline_connections.py ../Parashot-Connections.html
```

Omit `--download` for subsequent builds with the same cache. The builder reads the pinned TF
2021 exports directly. Its dense row offsets, node IDs and integrity checks are specific to those
revisions. The 54 ranges and links in `scripts/portions.json` are based on the [Parashot index](https://github.com/tonyjurg/Parashot/blob/9b3fa73130017caa5ba622fbfe4d427c7ea300d9/parashot.md), with Eikev at Deuteronomy 7:12–11:25.
The Yitro boundary is adapted to Exodus 20:26 in BHSA. The build checks that each of the
112,927 word slots belongs to exactly one of 5,853 verses across 54 readings.

## Inspect the data

- `docs/matrix.json` contains the readings, normalized comparison matrices, raw count matrices, lexicon, IDF weights, cross-reference records and upstream commit hashes. Array indexes are zero-based. The URL uses one-based portion numbers. Self-comparisons are null in JSON and blank in CSV.
- Each book JSON maps the global reading index to a list of `[chapter:verse, words]` records. A word is `[lexicon index, g_word_utf8, trailer_utf8]`. A lexicon record is `[lex, lex_utf8, gloss, Torah count]`. The unexpressed article has a word slot and no surface characters.
- Keys in `links` use the smaller and larger reading indexes joined by a hyphen. Values contain `[left verse index, right verse index, original crossref score]`. Both verse indexes are local to the reading. The 4,368 links include each reciprocal pair once and exclude links within a reading.
- The page explains all five metrics under **Methods & sources**. The square-root color scale is recalculated per method. Rankings use the original scores. Sequences are ordered by increasing product of the component Torah frequencies. This ordering helps surface uncommon sequences. It does not change the count.
- Test coverage checks the metrics against the packaged data for every distinct pair, all four sequence lengths, cross-reference bounds and uniqueness, Torah totals and the opening verse.

## Data attribution

Derived from [BHSA 2021](https://github.com/ETCBC/bhsa/tree/f69b43c53344ab42d3f62f1cb4088632da896d4d/tf/2021),
Eep Talstra Centre for Bible and Computer, Vrije Universiteit Amsterdam,
[DOI 10.17026/dans-z6y-skyh](https://doi.org/10.17026/dans-z6y-skyh),
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
The explorer extracts Torah word and verse data, groups it by reading and computes similarity matrices.
Retain attribution and the noncommercial conditions when redistributing these data.
Verse links come from [ETCBC Parallels](https://github.com/ETCBC/parallels/tree/d0b3b42ab79b35d1ef349bda9dc1e62b2a56486e/tf/2021)
by Dirk Roorda and Martijn Naaijer. See `docs/LICENSE-parallels.txt`.
