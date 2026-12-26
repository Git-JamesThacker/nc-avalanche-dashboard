# Northern Cairngorms – SAIS reports dashboard (GitHub-hosted)

A scheduled GitHub Action fetches the latest five Northern Cairngorms reports from SAIS, parses them,
saves `data/reports.json` and rebuilds a static dashboard page.

## Set up (about 10 minutes)
1. On GitHub create a new repository (choose Public on a free GitHub plan: Pages is not available for private repositories there) and upload everything in this folder, keeping the
   `.github/workflows/update.yml` path. (Web upload: "Add file" > "Upload files"; drag the folder contents in.)
2. Repository **Settings > Pages > Build and deployment > Source: GitHub Actions**.
3. **Actions** tab > "update-dashboard" > **Run workflow**. Open the run and read the log.
4. The page address appears in the deploy step when it succeeds.

## Know before you rely on it
* **Hazard colours:** the EAWS avalanche danger scale (avalanches.org, Downloads, Colors): Low #ccff66, Moderate #ffff00, Considerable #ff9900, High #ff0000, always shown with the category word as well. The EAWS colour page publishes no colour for Very High (it shares one icon with High), so it is shown black with a red border; change `.b.h-very-high` in `build_site.py` if SAIS uses something else.
* **Page order:** header, sticky notice banner (only when live), collection warnings (only when there is a problem), Timeline, daily detail, snow profiles, forecaster links, weekly snowpack summary (draft with Copilot), then Source and data quality. The sticky banner is bright cyan so it cannot be mistaken for the amber warnings.
* **Design and labelling:** dark theme (white text on black, green accents). Each report is dated by the day SAIS **published** it and shows its forecast for the next period (for example published Thu 17 Dec, forecast 6pm Thu 17 Dec to 6pm Fri 18 Dec). Weekdays are worked out from the dates, because the SAIS PDFs print fixed weekday names.
* **Roses:** each avalanche problem gets a compass rose of the aspects, read from the SAIS compass graphic itself (report page: the order and fills of the 8 wedges; PDF: the wedge shapes, with a geometry check). If the graphic cannot be read the card says so and points to the original report; nothing is guessed from the text.
* **Weekly snowpack summary (draft with Copilot):** a panel builds a prompt for Microsoft 365 Copilot from the reports and profiles collected for a chosen period (default: previous Thursday to Thursday), including a trend summary built from the same data (problems, trends, aspects, gaps). The prompt follows Copilot's goal / context / source / expectations structure, asks for a pithy title (2 to 6 words) and a summary of at most 500 characters (aim 300 to 400), includes a fallback style guide, and keeps hazard levels out entirely. Forecast-only reports are marked so forecasts are not described as events, and avalanche activity is never stated as absent. **Copy Prompt** puts it on the clipboard; **Open Copilot** opens m365.cloud.microsoft/chat (set the repository variable `COPILOT_URL` to change it; only Microsoft 365 addresses are accepted, so the button can never point at the personal Copilot). Copilot's prompt length limit varies by app and licence, so choose yours in the panel: the evidence is shortened automatically to fit, or use **Download as file** and attach it. Previous summaries can be attached or held where Copilot can read them, and the prompt tells Copilot to match their style. After Copilot replies, paste its title and summary into the **draft checker**, which counts characters, checks the 500 limit and 300 to 400 target, and flags hazard wording or a claim that no avalanches occurred. The draft always needs a forecaster's check and edit before publication.
* **Not in this version:** the hand-built freezing-level chart from the preview page (the reports give the freezing level as free text, so there is no reliable automatic number yet).
* **Snow profiles:** the fetcher reads the five profile links listed on the newest report page, parses each (`sais_profile.py`) and stores them in `data/reports.json`. A profile that cannot be read shows as NOT RETRIEVED on the page; one that fails after an earlier success keeps its old copy marked STALE.
* **Sticky notice banner:** `sticky_check.py` reads the SAIS home page using the same extraction logic as your sais-monitor repo (copied, so keep them in step if you change one) and writes `data/sticky.json`. It sends no email, so your monitor and its alerts carry on unchanged. The page shows **STICKY IS LIVE** only when the latest check succeeded, found a notice and is under 5 hours old; otherwise it says the status is unknown. A light run every 2 hours (at :17) does just this check and a rebuild; the full report fetch runs at the other times. The notice is the home page notice, which may concern another area (the current one is about Torridon): the banner shows its text so forecasters can judge.
* **What SAIS lets automated tools read (checked 18 Dec 2026 with the diagnose-sources workflow):** the home page, the RSS feed, the latest-report page (`/northern-cairngorms/`), report PDFs, snow profile pages and a JSON forecast endpoint all returned 200. Individual report pages (`?report_id=`) return 403 with a Cloudflare bot challenge, and this tool does **not** try to get round that. So each run reads the latest report and keeps every report already collected: the five-day history builds up day by day. Days not yet collected show as NOT RETRIEVED with links to the original and the PDF.
* **Earlier days from the report PDF:** `/_pdf/<id>/` is served to automated requests, so earlier days are read from it (`sais_pdf.py`, using pdfplumber). Tested on one real sample PDF only. It holds the forecast part only (hazard, period, problems with trend and elevation, forecast stability and weather); observed hazard, observations and comments are not in it, so those cards say NOT IN PDF. Aspect and the distribution/size bars are graphics and are not read. PDFs with several problems, or with an Observations section, are untested. The cross-check warns if the PDF's forecast period does not start on the feed date.
* **Back-filling earlier days (full detail):** open a report in your own browser, Save Page As (HTML only), and upload the file into `data/saved/` in the repository (Add file > Upload files). The next run imports it and marks it as manually added.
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
