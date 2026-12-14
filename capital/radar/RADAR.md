# Opportunity radar

Weekly, capped (see `OPERATING.md`). Score each item 0 to 3 on: money already changing hands, a cheap test exists, our edge, time pressure. Promote at 8 or more, or when a test would cost almost nothing.

## Watchlist (what to re-check each week)
- Regulation and deadlines that force businesses to buy something by a date.
- UK award notices (pipeline in `ops/`): new categories, buyers or surges.
- Marketplace demand data that is public (for example the Apify store pull in `ops/apify_store_probe.py`).
- Small assets for sale with verifiable revenue (Flippa, Microns, Acquire and similar).
- Platform rule changes that open or close a channel.
- New technical capabilities that remove a cost somebody still charges for.

## Log
| Date | Item | Evidence | Score | Status |
|---|---|---|---|---|
| 2026-11-28 | NHS England: every new above-threshold tender needs a full Carbon Reduction Plan from 1 April 2027 | NHS England guidance 9 June 2026, checked at source | money 2, test 3, edge 1, time 3 = 9 | E3 built and suspended by owner; restart pack exists |
| 2026-11-28 | Vendors pay for public-sector sales intelligence; nobody found selling category renewal reports to small vendors | Stotles £99 to £475 a month; 2,577 software and IT awards to 1,566 suppliers in 23 months | money 2, test 3, edge 2, time 1 = 8 | Promoted: experiment E4 |
| 2026-11-28 | Cyber Essentials "First Step Fund" (75% discount, announced 3 Nov 2026) may lift demand for the 350+ certification bodies | Research note `research/mechanisms/intel.txt`; terms not yet read | money 2, test 2, edge 2, time 2 = 8 | Read the terms; possible second vendor-intelligence feed |
| 2026-11-28 | Commercial Payments Bill (introduced May 2026): 60-day payment cap and adjudication; Royal Assent expected 2027 | `research/mechanisms/recovery.txt`, unconfirmed timing | money 2, test 1, edge 1, time 1 = 5 | Re-check when it passes |
| 2026-11-28 | Upwork's 2026 beta lets connected AI agents search and draft; the account holder confirms binding actions | Upwork help centre and terms summaries | money 2, test 2, edge 0, time 1 = 5 | Watch for general release |
| 2026-11-28 | Apify marketplace: payouts growing fast but new listings get a median of one user | Own pull of 60,000 listings | money 2, test 3, edge 0, time 0 = 5 | Rejected as a core mechanism; a portfolio of listings was offered for sale at 2.9 times revenue (asset watch) |
| 2026-11-28 | Small online assets: content sites falling out of favour, small software and video channels rising | Marketplace reports 2026, `research/mechanisms/acquire.txt` | money 2, test 2, edge 1, time 1 = 6 | Simulated asset watch started; owner may fund an exceptional find |
| 2026-11-28 | Ticket resale price cap planned in the UK | `research/mechanisms/arbitrage.txt` | n/a | Closed: avoid |
| 2026-11-28 | UK retail cannot trade crypto derivatives; new crypto authorisation regime from 25 Oct 2027 | `research/mechanisms/trading.txt` | n/a | Constraint noted |
| 2026-11-28 | Tender tools (Stotles, BidSkim) sell expiry data from published notices only; unpublished contracts are a gap they share | Their own pages; our count of 69 English councils with a live published occupational health contract | money 3, test 3, edge 2, time 1 = 9 | In E4 (re-scoped) |
| 2026-11-28 | The same unpublished-contract data could be sold or licensed to the tender-tool companies | Inference from the gap above; no contact made | money 2, test 2, edge 2, time 1 = 7 | Hold until E4 data exists |
| 2026-11-28 | Fixing a measured weakness for hand-picked small companies | `research/mechanisms/outreach.txt`; 564 sites already checked | money 2, test 2, edge 1, time 1 = 6 | Candidate E5 |
| 2026-11-28 | Checked prospect lists are themselves a product: firms that sell to a group of companies may pay for a verified list of who lacks the thing they sell | 39 UK sellers of Carbon Reduction Plan services found, prices £199 to £4,195; none advertises buying leads | money 2, test 3, edge 2, time 3 = 10 | Promoted: experiment E6 (prepared) |
| 2026-11-28 | Plan sellers pay on results: one advertises £1,000 per referred client; others run partner schemes | Sellers' own pages, read by a research agent; terms not read | money 2, test 2, edge 1, time 2 = 7 | Follow-on to E6 if list buyers prefer paying on results |
| 2026-11-30 | Weekly pass (3 searches; titles only, pages unreadable from shell). NHS CRP 2027 requirement still published by NHS England; Commercial Payments Bill commentary says it is "progressing at pace" (Royal Assent not confirmed); Cyber Essentials 75% funding package page exists on gov.uk (terms not read) | Search result titles only | n/a | [U] No promotion; no change in scores. Re-read terms when open web allows |
| 2026-12-02 | MHCLG "software market intelligence tool" for councils (blog 18 Sep 2025; pilot collecting which systems councils use; Local Digital "council technology" page) | Search summaries only; `research/2026-12-02-shortlist-deep-dive.md` | n/a (threat) | [U] Possible free substitute for E4's council install-base edge, mainly market B (LMS). Check coverage at source when open web allows, before any P3 statutory requests |
| 2026-12-02 | *CILEX v Mazur* [2026] EWCA Civ 369, 31 Mar 2026: High Court overturned; supervised unauthorised staff may do litigation tasks | Law-firm notes (HSF Kramer, Bevan Brittan) via search | n/a | Recorded. Recovery mechanism stays rejected (court steps still need an authorised person) |
| 2026-12-07 | Weekly pass (3 searches; titles only, pages unreadable from shell). Commercial Payments Bill: Parliament page and SBC 'progresses at pace' update only, Royal Assent not confirmed. NHS 2027 CRP requirement page still published; PPN 006 pages unchanged in titles. Cyber Essentials funding package page and 3 Nov coverage still the only items; terms not read | Search result titles only | n/a | [U] No promotion; no score change. Re-read at source when open web allows |
| 2026-12-14 | Weekly pass (2 searches; titles only). Commercial Payments Bill: Parliament page, gov.uk overview and law-firm notes; Royal Assent not confirmed from titles. NHS 2027 CRP requirement page, June 2026 supplier roadmap and market-sounding report still published | Search result titles only | n/a | [U] No promotion; no score change |
