"""Phase 39 -- intent/query plan, written and frozen BEFORE any collection.

Selection criteria (pre-declared, mechanical, not GOLD-derived):
  - generic, recurring OPERATIONAL pain for a small business / small team
  - plausible on all three available platforms (github, hackernews, youtube --
    meta_ad_library and apify have no token in this environment; reddit is
    out of scope for query provenance per decision D38-15)
  - phrased idiomatically per platform, never copy-pasted across platforms
  - does NOT reuse production intentions (INT-MANUAL-WORK, INT-GADGET-ADS)
  - does NOT deliberately target the 3 Phase 34 domains (code review, time
    zone scheduling, expense reports) that already showed strong signal --
    picking known-good topics here would be selecting the population because
    it gives good expected results, which the Phase 39 protocol (S0) forbids

Each entry becomes one INTENT, with one query per platform. limit=8 per
platform per intent (~24 candidates/intent before dedup, ~360 total before
any filtering) -- an order of magnitude finer than Phase 34's 3 intentions,
per the Phase 37 conclusion (audit S17: 10-20 intentions needed).
"""

INTENTS = [
    ("INT-INVOICE-CHASING", {
        "github": 'is:issue "chasing invoices" OR "unpaid invoice" in:title,body',
        "hackernews": "chasing late invoice payments small business",
        "youtube": "how to follow up on unpaid invoices small business",
    }),
    ("INT-ONBOARDING-DOCS", {
        "github": 'is:issue "onboarding checklist" OR "onboarding docs" in:title,body',
        "hackernews": "new employee onboarding documentation checklist",
        "youtube": "new hire onboarding checklist small team",
    }),
    ("INT-INVENTORY-TRACKING", {
        "github": 'is:issue "inventory tracking" spreadsheet in:title,body',
        "hackernews": "manual inventory tracking spreadsheet small business",
        "youtube": "inventory tracking spreadsheet small business tutorial",
    }),
    ("INT-SUPPORT-TICKETS", {
        "github": 'is:issue "support tickets" scattered OR channels in:title,body',
        "hackernews": "managing customer support tickets across channels",
        "youtube": "how to organize customer support tickets small team",
    }),
    ("INT-SOCIAL-SCHEDULING", {
        "github": 'is:issue "social media" scheduling posts in:title,body',
        "hackernews": "scheduling social media posts across platforms tool",
        "youtube": "social media post scheduling tool small business",
    }),
    ("INT-RESUME-SCREENING", {
        "github": 'is:issue resume OR "job applicant" screening in:title,body',
        "hackernews": "screening job applicants resumes small team",
        "youtube": "how to screen job applicants resumes efficiently",
    }),
    ("INT-MEETING-NOTES", {
        "github": 'is:issue "meeting notes" action items in:title,body',
        "hackernews": "taking meeting notes action items remote team",
        "youtube": "how to take meeting notes action items effectively",
    }),
    ("INT-DATA-BACKUP", {
        "github": 'is:issue "data backup" small business in:title,body',
        "hackernews": "backing up small business data disaster recovery",
        "youtube": "small business data backup disaster recovery plan",
    }),
    ("INT-CONTRACT-REVIEW", {
        "github": 'is:issue "contract review" vendor in:title,body',
        "hackernews": "reviewing vendor contracts small business legal",
        "youtube": "how to review vendor contracts small business",
    }),
    ("INT-SHIFT-SCHEDULING", {
        "github": 'is:issue "shift scheduling" employees in:title,body',
        "hackernews": "shift scheduling small team employees tool",
        "youtube": "employee shift scheduling small business tutorial",
    }),
    ("INT-RETURNS-PROCESSING", {
        "github": 'is:issue "returns processing" refund in:title,body',
        "hackernews": "processing product returns refunds small business",
        "youtube": "how to process returns refunds small business",
    }),
    ("INT-PASSWORD-SHARING", {
        "github": 'is:issue "shared passwords" team in:title,body',
        "hackernews": "managing shared passwords across small team",
        "youtube": "how to manage shared passwords team securely",
    }),
    ("INT-DOCUMENT-VERSIONING", {
        "github": 'is:issue "document versioning" final draft in:title,body',
        "hackernews": "avoiding document versioning mess final_v3",
        "youtube": "document version control small team tutorial",
    }),
    ("INT-CUSTOMER-FEEDBACK", {
        "github": 'is:issue "customer feedback" collecting organizing in:title,body',
        "hackernews": "collecting organizing customer feedback small business",
        "youtube": "how to collect organize customer feedback small business",
    }),
    ("INT-VENDOR-COMPARISON", {
        "github": 'is:issue "vendor comparison" suppliers in:title,body',
        "hackernews": "comparing vendors suppliers purchasing decision",
        "youtube": "how to compare vendors suppliers small business",
    }),
]

LIMIT_PER_PLATFORM = 8

# Platforms in this plan, in collection order.
PLATFORMS = ("github", "hackernews", "youtube")
