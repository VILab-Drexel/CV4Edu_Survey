# Contribute to CV4Edu

**No Python or Git needed:** [suggest a paper or resource](https://github.com/VILab-Drexel/CV4Edu_Survey/issues/new?template=paper.yml) or [report a correction](https://github.com/VILab-Drexel/CV4Edu_Survey/issues/new?template=correction.yml). For example:

> **Title:** the full title of the paper<br>
> **Link:** its DOI or arXiv page<br>
> **Why does it belong here?** It tests whether a tutor can find the wrong step in a student’s geometry drawing.

## What we include

- **Education research:** vision used for teaching, learning, training or school decisions. Negative and null results are welcome.
- **Enabling research:** a general vision method, dataset or benchmark with a stated use in education research. The entry has to say what that use is.
- **Tools, guides and surveys** that help people do this research.

We leave out text-only systems, promotional material and general AI work with no educational use. Preprints are welcome and are never described as peer reviewed. The list is selective and does not aim to be complete.

## Edit the tables

| File | What it holds |
|---|---|
| [collection/resources.tsv](collection/resources.tsv) | Everything added after the survey |
| [collection/annotations.tsv](collection/annotations.tsv) | Topic choices and updates for papers in the survey |
| [collection/evidence.tsv](collection/evidence.tsv) | Evidence tags, each with its public source |
| [collection/taxonomy.json](collection/taxonomy.json) | Topics, routing rules and the `as_of` date |
| [papers/index.tsv](papers/index.tsv) | The survey’s 308 studies. **Do not edit.** The build stops if this file changes. |

Then run this with Python 3.9 or later. Nothing else needs to be installed.

```sh
python3 scripts/build.py
python3 -m unittest discover -s tests
```

Commit the tables together with the generated pages. Edit text outside the `build:` markers in the README and [survey page](survey/README.md) by hand.

### Columns

- `id`: `arxiv:2501.00001`, `doi:10.1145/…` or `url:host/path`. It never changes, even when a preprint is published.
- `year`: the year the conference took place, the year of the journal volume, or the year a preprint first appeared. Proceedings are often published a year later, so check the event date. `first_public_date` is when the work first appeared. `added_at` is when it joined this list, and it stays empty for the resources carried over from an earlier version.
- `primary_topic`: the topic of the research problem. `secondary_topics`: up to three more, separated by `;`. Methods such as gaze tracking do not decide a topic. Read the abstract when the title leaves doubt, and use `review` if it still does.
- `kinds`: use `dataset` or `benchmark` only when the paper says it introduces one. Training or testing on existing data does not count.
- `scope`: `education` or `enabling`. This is the [source type](topics/index.md#source-type). Survey papers keep the label from the survey, and an empty one shows as “Not classified”.
- `short_name`: a name readers search for, such as ScienceQA.
- `area`: only for entries with the primary topic `enabling`, from the list in `taxonomy.json`. An entry there needs no claim about learning.
- `assistance` in `evidence.tsv`: for learning tags only. Use `stated`, `procedure` or `unclear`, as the source describes the test.
- `why`: one specific sentence of up to 25 words on the task, comparison or limit.
- `verified_source`: the page where you checked the title, date and version.
- Leave a column empty when you do not know the answer.

When a listed preprint is published, update its existing row with the new title, link, year and venue. Do not add a second row. A survey paper gets that update in `annotations.tsv`, and the survey map keeps the original. Set `status` to `withdrawn` or `retracted` instead of deleting a row.

### Evidence tags

A tag says which test a study ran, never how it turned out. Each one needs a public source, the section or table, and a person who checked it. Do not copy records from the restricted archive, and do not assign tags from a title or abstract. See the [evidence guide](evidence/README.md).

Maintainers can follow the [weekly routine](MAINTAINING.md). Original text and classifications use CC BY 4.0, and code uses MIT. Authors keep the rights to linked work.
