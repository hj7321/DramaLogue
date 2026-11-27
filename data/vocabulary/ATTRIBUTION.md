# CEFR-J vocabulary profile

- Dataset: **The CEFR-J Wordlist Version 1.5**.
- Compiled by **Yukio Tono, Tokyo University of Foreign Studies**.
- Copyright: **Tono Laboratory at TUFS (Tokyo University of Foreign Studies)**.
- Distributor: [Open Language Profiles — English datasets from CEFR-J](https://github.com/openlanguageprofiles/olp-en-cefrj).
- Original project: [CEFR-J resources](https://cefr-j.org/download_eng.html).
- Downloaded on **2026-11-25** from [the CSV distributed by Open Language Profiles](https://raw.githubusercontent.com/openlanguageprofiles/olp-en-cefrj/master/cefrj-vocabulary-profile-1.5.csv).
- Terms: free research and commercial use with appropriate citation. See the unmodified [upstream README and Terms of use](CEFR-J-UPSTREAM-README.md). The upstream does not supply an MIT license for this data. DramaLogue's MIT code license does not replace these terms.

`cefrj-vocabulary-profile-1.5.csv` is an unmodified copy, 233,214 bytes and 7,799 data rows. It contains headwords, parts of speech, CEFR levels A1/A2/B1/B2, and some topic classifications. It contains no film/television transcripts. It is version **1.5**, not the newer version 1.6 linked on the original project website.

SHA-256:

```text
cefrj-vocabulary-profile-1.5.csv
b0dd3c635f1c9a4fdf1490c7e5b7c48e8bbe55b652ad0c9860a95f98e10ae498

CEFR-J-UPSTREAM-README.md
8b69f7366fa3c7be328cb9ba02ceb7b3725697f36125bb75b85131d664b5e359
```

The level is attached to a headword and part of speech. Multiple rows for a headword can have different levels. DramaLogue's low/medium/high grouping and everyday-use selection are product decisions, not official CEFR-J endorsements or grades. A row's presence does not prove that the expression occurs in a selected work, and the list does not comprehensively grade idioms.

## wordfreq 3.1.1

Author: **Robyn Speer**. Code: Apache-2.0; included frequency data: CC BY-SA 4.0 with the underlying source attributions in [NOTICE](wordfreq-NOTICE.md). Full [LICENSE](wordfreq-LICENSE.txt) and [upstream README](wordfreq-UPSTREAM-README.md) are preserved. The installed library and its data remain together; this directory does not contain a converted frequency CSV.

The three wordfreq notices were preserved from release commit [`355ef19cfa40e8a691966c5224ee50b4f096f8fe`](https://github.com/rspeer/wordfreq/commit/355ef19cfa40e8a691966c5224ee50b4f096f8fe), whose project version is 3.1.1; no `v3.1.1` Git tag exists. Source details and checksums are in [the research record](../../docs/recommendations-sources.md).

SUBTLEX data is publicly available and credited to Marc Brysbaert and collaborators in the original notices. Displayed Zipf values are general headword frequencies, not dialogue counts, sense-specific conversation frequencies, or learner-level assessments. No frequency or CEFR lookup is performed for idioms.
