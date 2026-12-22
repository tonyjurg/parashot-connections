[![Project Status: WIP – Initial development is in progress, but there has not yet been a stable, usable release suitable for the public.](https://www.repostatus.org/badges/latest/wip.svg)](https://www.repostatus.org/#wip) 

# Parashot Connections

This tool allows you to explore all 1,431 pairs of weekly Torah portions in a 54 × 54 heatmap. Compare rare lemmas, sequences of three to six lemmas, Jaccard similarity, TF-IDF cosine similarity and ETCBC cross-references. Choose a match to read the Hebrew verses and export the selected matrix as CSV.

Under **Verse display**, enable English lexical glosses or outline BHSA phrases, clauses and sentences in the matching verses. Each option can be selected independently. Discontinuous units appear as separate runs with the same BHSA node ID.


## Link a weekly page

To link to a weekly page you can do as in following example:

```markdown
[Explore connections with Miketz](https://tonyjurg.github.io/parashot-connections/#a=10)
```

Change `10` to the reading number from 1 to 54. For a specific pair and method, use **Copy link** in the explorer. For example, `#a=17&b=45&m=seq&n=6` compares Yitro with Va’etchanan using six-lemma sequences.

To preview locally, run `python -m http.server 8000 --directory docs` and open <http://localhost:8000/>. For use without a server, generate the offline HTML file as shown below.

## Rebuild

The explorer has no runtime APIs or CDN dependencies. Use Python 3.10+ and the standard library.
The following commands run from the repository root. Keep the downloaded TF cache outside the site.

```sh
python scripts/build_connections.py --download ../parashot-tf-2021
python scripts/test_connections.py
python scripts/offline_connections.py ../Parashot-Connections.html
```

Run with `--download` once if your cache predates the BHSaddons integration or does not yet include `otype.tf` for the linguistic annotations. Later builds can reuse the cache without that flag.

## Parasha boundaries

The builder reads the 2021 Text-Fabric files from [my BHSaddons dataset](https://github.com/tonyjurg/BHSaddons/tree/fec3c4cecd53e73fe1f5128f87f4500cca6b465f/tf/2021); ([DOI 10.5281/zenodo.14051603](https://doi.org/10.5281/zenodo.14051603)). It verifies both files against the pinned checksums before grouping verses.

- `parashanum.tf` assigns each BHSA verse node to a reading numbered 1–54. The first and last verse of each group supply its displayed range. Book and verse references come from BHSA.
- `parashaverse.tf` checks the one-based verse position wherever a value exists. The pinned revision supplies 1,533 positions in Genesis. For the other books, positions follow the order of the BHSA nodes within each group.
- `scripts/portions.json` holds only display names and links to the weekly pages. Missing, changed or discontinuous boundary data stop the build.

All five methods use the same grouping of 5,853 verses and 112,927 word slots. The builder reads the pinned TF exports directly with the Python standard library. To adopt a newer BHSaddons release, update `BHSADDONS` and `ADDON_HASHES` in the builder, refresh the source link in this file and in `docs/index.html`, then rebuild and check the tests. The generated matrix records the revision under `bhsaddons`.

## Inspect the data

- [`docs/matrix.json`](docs/matrix.json) contains the readings, normalized comparison matrices, raw count matrices, lexicon, IDF weights, cross-reference records and upstream commit hashes. Array indexes are zero-based. The URL uses one-based portion numbers. Self-comparisons are null in JSON and blank in CSV.
- `docs/parashot/01.json` through `54.json` each contain one reading as a list of `[chapter:verse, words]` records, loaded on demand and cached by the browser. A word is `[lexicon index, g_word_utf8, trailer_utf8, sentence node, clause node, phrase node]`. A lexicon record is `[lex, lex_utf8, gloss, Torah count]`. Structural node IDs come from BHSA `otype.tf` and `oslots.tf`. The unexpressed article has a word slot and no surface characters.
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
by Dirk Roorda and Martijn Naaijer. See [`docs/LICENSE-parallels.txt`](docs/LICENSE-parallels.txt).
