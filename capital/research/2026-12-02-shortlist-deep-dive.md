# Shortlist deep dive (2026-12-02)

> **Status: evidence only.** This was written in an owner chat session that had been working from a stale copy of the records (round 2, 2026-11-27). The operator's records govern: `goal.json`, `DASHBOARD.md` and the experiment files. The mechanism screen had already rejected contingency recovery, and E4 had already been re-scoped after the Stotles and BidSkim check.
>
> What is new here and not yet in the records:
> 1. MHCLG is building a council software market intelligence tool. This may become a free source of council install-base data, which bears on E4's "unpublished contracts" edge for councils, especially market B (LMS).
> 2. *CILEX v Mazur* [2026] EWCA Civ 369 (31 March 2026) overturned the High Court. Unauthorised staff may do litigation tasks only under an authorised person's supervision. This replaces "reported inconsistently" in `research/round2/services.md`. It does not change the recovery rejection.
> 3. The Find a Tender OCDS API is under OGL and reportedly needs no authentication. That confirms published-notice data is free to everyone.
>
> Section 4 below is input for the operator, not a backlog. The owner setup list drafted alongside this note was dropped in favour of `infrastructure/SETUP-GUIDE.md`.

Owner brief: for contract intelligence, check recurring revenue, the real addressable base, data acquisition cost and maintenance. For late-payment recovery, check legal responsibilities, sensitive data, dispute handling and how much human intervention it needs. Do not commit resources yet.

Method: web search summaries only. The session's network is still limited, so primary pages (gov.uk, legislation.gov.uk, vendor sites) could not be opened directly. Each claim is marked EVIDENCE (with source) or ASSUMPTION. Anything marked "verify" must be checked against the primary page once network access is open.

## Summary verdicts

| | Before | After this dive | Why |
|---|---|---|---|
| Contract intelligence | Rank 1 | **Downgraded to conditional.** Survives only as a narrow niche that a free government tool and a £50/user/month incumbent don't cover | New-contract data is free and open; government is mapping council software itself; Stotles is priced below our planned tier |
| Late-payment recovery | Rank 2 | **Downgraded to parked.** Not viable as an "AI-operated, owner-light" business in its contingency form | Court steps need a solicitor; disputes need judgement; new law gives suppliers a free official route; claiming on paid invoices carries relationship and reputational risk |

No product is selected. Neither candidate clears the gates as originally framed.

---

## 1. Public-sector contract and renewal intelligence

### Data acquisition cost
- **New contracts are free.** EVIDENCE: Find a Tender's OCDS API publishes notice data under the Open Government Licence v3.0. A third-party listing says it needs no authentication; verify that. Daily XML zips are also on data.gov.uk. Under the Procurement Act 2023, contract details notices cover below-threshold and direct awards too, and the enhanced service launched 24 February 2025. ([Find a Tender docs](https://www.find-tender.service.gov.uk/Developer/Documentation), [OCDS endpoint](https://www.find-tender.service.gov.uk/apidocumentation/1.0/GET-ocdsReleasePackages), [GOV.UK CDP guide](https://www.gov.uk/government/publications/procurement-act-2023-short-guides/buyers-and-suppliers-how-to-use-the-central-digital-platform-the-enhanced-find-a-tender-service-html))
  - Consequence: anyone can ingest this, so it is not a moat. Our cost is near £0 in cash, but it is equally cheap for every competitor.
- **Legacy install base costs FOI effort.** This means systems bought before 2025, perpetual licences, and renewals never re-tendered. EVIDENCE: council disclosure logs do answer "system, supplier, year implemented, expiry, extensions". One example shows Civica with expiry 23 June 2029. ([Merthyr disclosure log example](https://www.merthyr.gov.uk/council/data-protection-and-freedom-of-information/disclosure-log?id=34051))
  - Cash cost: £0 per request by email. WhatDoTheyKnow Pro (£200/year) is only needed for managing batches, so it is optional.
  - Time cost: 20 working days per cycle. Late responses are common in ICO decision notices, and contract values are often withheld under section 43. There is no published compliance rate. ([ICO decision notices](https://ico.org.uk/action-weve-taken/decision-notices/2022/11/ic-128396-j6q7/)) ASSUMPTION: expect 60–80% usable responses on system and supplier, with values less reliable.
- **Re-use:** FOI is applicant-blind, so commercial use is lawful. Facts such as supplier names and dates are not protected by copyright. ASSUMPTION: low legal risk, but confirm before selling any compiled dataset.

### Competition and substitutes (new evidence, material)
- **The government is building the council version itself.** EVIDENCE: MHCLG's "software market intelligence tool" (blog, 18 September 2025) aims to help councils be intelligent buyers. Its guidance note finds most council software markets highly concentrated. A pilot is collecting which systems councils use, and a "Digital Markets Dashboard" appears to be the public output. The Local Digital site has a page titled "Understanding council technology to support better decision making". ([MHCLG blog](https://mhclgdigital.blog.gov.uk/2025/09/18/building-understanding-of-software-markets-in-local-government/), [Local Digital suppliers page](https://www.localdigital.gov.uk/council/suppliers/), [GDS blog Nov 2025](https://technology.blog.gov.uk/2025/11/07/sourcing-the-stack-for-local-government-technology/))
  - Consequence: a free, official council install-base map would remove most of the value of a paid local-government product. **Verify its current coverage first; this is a kill test.**
- **Stotles undercuts our planned price.** EVIDENCE: Stotles' own pricing shows Free, Basic at £50/user/month, Growth from about £450–475/month, and Expert on quote. Reported funding: $13M Series A, 1,000+ customers. Tussell is quote-only. ([Stotles pricing](https://stotles.com/pricing), [Capterra](https://www.capterra.com/p/235578/Stotles/pricing/))
  - Consequence: a £149–£299/month tier is only defensible with data Stotles doesn't hold, i.e. FOI-derived install base and expiries for systems never tendered on the new platform.
- NHS: Digital Health Intelligence and LaingBuisson already sell NHS market data. LaingBuisson charges £3,500 to £22,250/year, but for contacts, not IT install base. That shows willingness to pay in the NHS, and also that incumbents are present.

### Addressable customer base
- EVIDENCE: about 90% of G-Cloud suppliers are SMEs, and 70% are micro or small. This likely refers to G-Cloud 15 and the true count is unverified; historically several thousand suppliers. SMEs take under 40% of G-Cloud spend. ([GCA](https://www.gca.gov.uk/news/g-cloud-14-agreement-live-ccs), [Computer Weekly](https://www.computerweekly.com/feature/The-UK-governments-G-Cloud-procurement-framework-Everything-you-need-to-know))
- ASSUMPTION: the real buyers are SME vendors selling one software category into one sector, for example a challenger in council revenues and benefits, or in NHS theatre systems. Each category has perhaps 5–30 vendors. That is a small pool per category.
- Implication: £10k/month needs about 35–70 subscribers at £149–£299. That needs several categories or sectors, which multiplies FOI and maintenance work. This is a slow build, not a quick one.

### Recurring revenue potential
- Renewals are the recurring hook: expiry dates roll forward and new notices arrive monthly. ASSUMPTION: buyers would value a quarterly refresh plus alerts.
- Churn risk: once a vendor has the list, its value decays slowly. A one-off snapshot (£400–£900) may be the natural product, rather than a subscription. ASSUMPTION; the validation test should offer both.

### Ongoing maintenance
- Automated: OCDS ingestion, matching notices to buyers and suppliers, expiry alerts. Modest, and AI can run it.
- Manual-ish: an FOI cycle per category per year, about 400+ bodies per sector. Parsing free-text responses, chasing non-responders, and judgement on data quality. AI can do most of it; the owner must be the named FOI requester or the business must exist as an entity.
- Data-quality liability: wrong expiry dates sent to paying vendors. Needs a correction process and terms of sale.

### What would still make it work (narrow form)
A sector or category where (a) the MHCLG tool doesn't reach, (b) Stotles' notice-derived data misses legacy systems, and (c) vendors already pay for intelligence. Candidates are NHS trust non-EPR clinical systems, universities, and police and fire. All unverified.
- Next test once the network opens (£0): check MHCLG/Local Digital coverage, then check what Stotles shows for one legacy category. If either already provides install base plus expiry, stop.

---

## 2. Late-payment compensation and interest recovery

### Legal responsibilities
- **FCA:** EVIDENCE: B2B invoice recovery is generally outside FCA debt-collecting authorisation, which is tied to consumer credit and consumer hire agreements. The SRA's worked example (a firm recovering unpaid trade invoices for a builder) concludes no FCA authorisation is needed. This is guidance from a different regulator, so verify against FCA PERG 2. ([SRA case studies](https://www.sra.org.uk/solicitors/guidance/consumer-credit-activities/), [FCA PERG 2.11](https://www.Handbook.fca.org.uk/handbook/PERG/2/11.pdf))
- **Reserved legal activity:** conducting litigation, such as issuing and running a claim on someone else's behalf, is reserved under the Legal Services Act 2007. EVIDENCE: in *CILEX v Mazur* [2026] EWCA Civ 369 (31 March 2026), the Court of Appeal held that unauthorised staff may perform litigation tasks only for, and under the supervision of, an authorised person who carries on the litigation. Pre-litigation work and advice were listed as unlikely to be "conduct of litigation". ([HSF Kramer note](https://www.hsfkramer.com/notes/litigation/2026-04/court-of-appeal-confirms-unauthorised-individuals-can-lawfully-perform-tasks-that-amount-to-the-conduct-of-litigation-provided-they-do-so-for-and-on-behalf-of-and-under-the-supervision-of-an-authorised-person-who-is-carrying-on-that-litigation), [judiciary.uk](https://www.judiciary.uk/judgments/julia-mazur-and-another-v-charles-russell-speechlys-llp-and-others/))
  - Consequence: an unregulated AI business can do calculation, claim letters and letters before action. **It cannot issue or run court claims for clients.** Any case that needs court action must go to a solicitor partner, or back to the client to issue in person.
- **Statutory position:** interest at 8% above base rate plus fixed compensation of £40/£70/£100. Claimable on invoices already paid, for 6 years in England and Wales and reportedly 5 in Scotland. A contract can displace it only with a "substantial remedy". Courts read that strictly, but a fair contractual regime, including no interest on genuinely disputed sums, can stand. ([s.9](https://www.legislation.gov.uk/ukpga/1998/20/section/9), [CMS](https://cms.law/en/gbr/legal-updates/ousting-the-late-payment-act-what-exactly-is-a-substantial-remedy), [Stephensons](https://www.stephensons.co.uk/site/businesses/srvdebt/late-payment-charges/))
- **New law changes the market.** EVIDENCE: announced in the King's Speech on 13 May 2026, a late payments bill (names vary: Commercial Payments Bill or Small Business Protections (Late Payments) Bill) would:
  - cap large-to-small payment terms at 60 days, and 30 days for public bodies;
  - make statutory interest non-excludable, overriding the "substantial remedy" escape;
  - give the Small Business Commissioner powers to fine up to 1% of UK turnover and to settle disputes out of court;
  - require large firms to report statutory interest owed versus paid.
  - Implementation was expected early 2027, and it reportedly won't apply to pre-commencement contracts. Its current stage is unverified. ([GOV.UK overview](https://www.gov.uk/government/publications/commercial-payments-bill-factsheets/commercial-payments-bill-overview), [ICAEW](https://www.icaew.com/insights/viewpoints-on-the-news/2026/may-2026/uk-government-ploughs-ahead-with-late-payments-bill), [Baker McKenzie](https://www.bakermckenzie.com/en/insight/publications/2026/05/united-kingdom-late-payment-bill-impact-for-commercial-contracts))
  - Consequence, two-sided:
    - Claims become easier to win.
    - A free, official dispute route (the Small Business Commissioner, which has recovered £10m since 2017) competes directly with a 10–25% contingency fee.
    - Large payers will start paying interest automatically once they must report it, which shrinks the pool of future unpaid interest. The 6-year back-book of already-paid late invoices remains, but it erodes as the law beds in. ([OSBC](https://www.smallbusinesscommissioner.gov.uk/10-million-of-late-payments-got-back-by-small-business-commissioner/))

### Sensitive financial data
- The service needs the client's sales ledger (invoice dates, due dates, payment dates, amounts) and contract terms. That is commercially sensitive and, where debtors are sole traders or partnerships, personal data under UK GDPR.
- Requirements:
  - ICO registration (£52 tier 1).
  - A data processing agreement with each client. ASSUMPTION: we would be a processor for the calculation and arguably a controller when pursuing claims.
  - Secure intake. Accounting-software read access (Xero/QuickBooks OAuth) is the practical route and raises the trust bar.
  - A retention and deletion policy.
- Client money: never hold debtor payments. Debtors pay the client directly and we invoice our fee. This avoids client-account rules and reconciliation risk. ASSUMPTION; confirm with a solicitor.

### Dispute handling
- Typical debtor responses: "we never agreed terms"; "contract rate applies, so it's a substantial remedy"; "the invoice was disputed and the due date ran from resolution"; "the credit period was agreed by course of dealing"; set-off; "you waived it". Each needs reading contracts and correspondence and applying law, which is legal judgement and drifts toward advice.
- Reputational hazard. EVIDENCE: the Small Business Commissioner has publicised a case of a collection agency demanding nearly £10,000 for invoices paid 1–3 days late over 6 years. Liquidators and collectors chasing historic interest are criticised. ([OSBC](https://www.smallbusinesscommissioner.gov.uk/?p=61265), [Cripps](https://www.cripps.co.uk/thinking/late-payers-beware-the-late-payment-act-can-bite/))
  - Consequence: aggressive back-book claims risk complaints, regulator attention and the client losing its customer.
- Clients often won't claim against key customers. ASSUMPTION, but consistently reported, and it caps take-up.

### Human intervention needed
- Unavoidable:
  - a solicitor for any court step;
  - a qualified human for contested disputes;
  - the owner as the accountable named person on letters;
  - client onboarding and consent for each debtor pursued.
- AI can do: ledger analysis, calculation, claim packs, standard letters, tracking.
- Net: this is a legal-services business with AI tooling. It is not an AI-operated business with near-zero owner time, and it conflicts with the mandate's core aim.

### Competitors seen (light check)
StatClaim (10%), CPA (cpa.co.uk/lpc), law firms on conditional fees that keep the interest and compensation (Birketts), and the free Small Business Commissioner. Reported market fees: 10–25% contingency, or £150–£500 fixed for pre-legal work. ([Novuna](https://www.novuna.co.uk/business-cash-flow/solutions/late-payment-solutions/debt-recovery/), [Birketts](https://www.birketts.co.uk/service/litigation-and-dispute-resolution/debt-recovery/debt-recovery-fees/))

### What survives
A low-touch variant: a fixed-fee claim pack covering ledger analysis, the interest and compensation calculation, and draft letters the client sends itself, with no contingency, no debtor contact and no disputes. That sits close to free calculators (the Small Business Commissioner has one). ASSUMPTION: weak willingness to pay. Recorded, not recommended.

---

## 3. Marketplace apps (owner clarification)
Marketplace apps remain eligible on evidence. Atlassian is parked, not rejected: the Data Center end-of-life migration gap and the 0% revenue share on the first $1M are still the strongest structural facts found. The vendor-page data pull (installs, reviews, parity gaps per app category) is still blocked by network access, and it is the next marketplace task.

## 4. Implications for next work
1. Once the network opens, run three £0 desk kill tests:
   - MHCLG/Local Digital council tool coverage;
   - Stotles legacy-data coverage for one category;
   - the Atlassian vendor-page pull.
2. Don't prepare late-payment assets further. The calculator test asset in the backlog is cancelled.
3. If both kill tests go against contract intelligence, return to discovery with the marketplace lens restored. Weight it toward businesses where AI can deliver the whole service without regulated or court steps.
