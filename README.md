# Northern Cairngorms – recent SAIS reports (GitHub-hosted)

A scheduled GitHub Action fetches the latest five Northern Cairngorms reports from SAIS, parses them,
saves `data/reports.json` and rebuilds a static dashboard page.

## Set up (about 10 minutes)
1. On GitHub create a new repository (choose Public on a free GitHub plan: Pages is not available for private repositories there) and upload everything in this folder, keeping the
   `.github/workflows/update.yml` path. (Web upload: "Add file" > "Upload files"; drag the folder contents in.)
2. Repository **Settings > Pages > Build and deployment > Source: GitHub Actions**.
3. **Actions** tab > "update-dashboard" > **Run workflow**. Open the run and read the log.
4. The page address appears in the deploy step when it succeeds.

## Know before you rely on it
* **Snow profiles:** the fetcher reads the five profile links listed on the newest report page, parses each (`sais_profile.py`) and stores them in `data/reports.json`. A profile that cannot be read shows as NOT RETRIEVED on the page; one that fails after an earlier success keeps its old copy marked STALE.
* **Sticky notice banner:** `sticky_check.py` reads the SAIS home page using the same extraction logic as your sais-monitor repo (copied, so keep them in step if you change one) and writes `data/sticky.json`. It sends no email, so your monitor and its alerts carry on unchanged. The page shows **STICKY IS LIVE** only when the latest check succeeded, found a notice and is under 5 hours old; otherwise it says the status is unknown. A light run every 2 hours (at :17) does just this check and a rebuild; the full report fetch runs at the other times. The notice is the home page notice, which may concern another area (the current one is about Torridon): the banner shows its text so forecasters can judge.
* **What SAIS lets automated tools read (checked 18 Dec 2026 with the diagnose-sources workflow):** the home page, the RSS feed, the latest-report page (`/northern-cairngorms/`), report PDFs, snow profile pages and a JSON forecast endpoint all returned 200. Individual report pages (`?report_id=`) return 403 with a Cloudflare bot challenge, and this tool does **not** try to get round that. So each run reads the latest report and keeps every report already collected: the five-day history builds up day by day. Days not yet collected show as NOT RETRIEVED with links to the original and the PDF.
* **Back-filling earlier days:** open a report in your own browser, Save Page As (HTML only), and upload the file into `data/saved/` in the repository (Add file > Upload files). The next run imports it and marks it as manually added.
* **Not yet run against the live SAIS site.** The parser is tested on a trimmed copy of one real report
  and the fetcher on mocked responses. The first real run is the test: if the "Fetch SAIS reports" step
  fails, send me the log. The dashboard still builds and shows the failure on the page.
* **GitHub Pages sites are public** (private-repo Pages needs a paid GitHub plan with access control).
  The content is public SAIS information, but there are no logins, forecaster comments or review marks.
* Scheduled runs can start several minutes late. Two UTC times (04:30, 05:30) cover GMT and BST.
* Please check with SAIS that automated retrieval is acceptable. The fetcher identifies itself, pauses
  between requests and fetches ~6 pages per run.
* Text shown is SAIS wording taken from the report pages; hazard categories are never inferred.

## Run locally
    pip install -r requirements.txt
    python -m pytest -q
    python fetch_reports.py && python build_site.py   # then open site/index.html
