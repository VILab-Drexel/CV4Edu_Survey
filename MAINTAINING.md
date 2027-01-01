# Maintain the collection

[Home](README.md) · [Contribute](CONTRIBUTING.md)

## Each week

1. Open the latest **Find new papers** run under Actions and read its summary. It lists up to 15 candidates first.
2. Download `discovery-review` and open `proposals.tsv`. For each paper you want, read the source, then fill in `why`, `primary_topic` and `verified_source`. Check `year`, `venue` and `scope`.
3. Set `as_of` in `collection/taxonomy.json` to today. Then preview and apply your choice:

   ```sh
   python3 scripts/approve.py --proposals proposals.tsv --id arxiv:2501.00001
   python3 scripts/approve.py --proposals proposals.tsv --id arxiv:2501.00001 --write
   ```

   To stop seeing a candidate, decline it. A later revision brings it back.

   ```sh
   python3 scripts/approve.py --decline arxiv:2501.00002 --reason "No educational use" --write
   ```

4. Run `python3 scripts/build.py` and the tests, then open a pull request.

Nothing enters the list without these steps. The search only reads public indexes and has no permission to change the repository.

## What the search covers

| | Window | Notes |
|---|---|---|
| Monday | 14 days | arXiv and Crossref |
| 2nd of the month | 90 days | Catches late records |
| By hand | Any number of days | Use **Run workflow** after a missed week |

arXiv dates are submission dates, and Crossref dates are when a record was created. Edit the search terms in `collection/queries.json`. To add OpenAlex, set the repository variable `CV4EDU_OPENALEX` to `1`. To give Crossref a contact address, set `CV4EDU_CONTACT` to a lab address.

GitHub can pause scheduled runs in a public repository after 60 days without activity. Turn them on again under Actions and run the search by hand for the gap.

## Each month and quarter

- Read the **Check outside links** summary. Many publishers refuse automated requests, so open an uncertain link yourself before changing it.
- Once a quarter, look through the programs that keyword search misses: CVPR, ICCV, ECCV, ACL, EMNLP, CHI, ASSETS, AIED, EDM, LAK, and learning sciences and education journals.

## First-time setup

1. Under **Settings → Actions → General**, allow actions created by GitHub and keep workflow permissions read-only.
2. Run **Find new papers** once by hand and read the summary.
3. The [explorer](https://vilab-drexel.github.io/CV4Edu_Survey/) is hosted with GitHub Pages from `main`, folder `/docs`. It updates after each push.
