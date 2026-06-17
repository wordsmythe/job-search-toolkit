#!/usr/bin/env python3
"""
Job Scorer — scores job postings against your personal criteria.

Configure your preferences in config.py (copy from config.example.py).
"""

import os
import re

# ---------------------------------------------------------------------------
# Load user config — falls back to safe defaults if config.py doesn't exist
# ---------------------------------------------------------------------------

try:
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import config
    HOME_ZIP             = getattr(config, 'HOME_ZIP', '')
    HOME_ADDRESS         = getattr(config, 'HOME_ADDRESS', '')
    MAX_COMMUTE_MINUTES  = getattr(config, 'MAX_COMMUTE_MINUTES', 60)
    MIN_SALARY_K         = getattr(config, 'MIN_SALARY_K', 0)
    MIN_SALARY_NONPROFIT_K = getattr(config, 'MIN_SALARY_NONPROFIT_K', 0)
    INDUSTRY_REDFLAGS    = getattr(config, 'INDUSTRY_REDFLAGS', [])
    APPLY_THRESHOLD      = getattr(config, 'APPLY_THRESHOLD', 100)
except ImportError:
    HOME_ZIP             = ''
    HOME_ADDRESS         = ''
    MAX_COMMUTE_MINUTES  = 60
    MIN_SALARY_K         = 0
    MIN_SALARY_NONPROFIT_K = 0
    INDUSTRY_REDFLAGS    = []
    APPLY_THRESHOLD      = 100


# Gmail search string to collect all emails parsed by this script.
# Paste into Gmail search, select all, and archive/label processed alerts.
GMAIL_SEARCH_STRING = (
    'is:unread '
    '('
    '(from:jobalerts-noreply@linkedin.com OR '
    ' from:jobs-noreply@linkedin.com OR '
    ' from:jobs-listings@linkedin.com OR '
    ' from:donotreply@match.indeed.com OR '
    ' from:donotreply@jobalert.indeed.com OR '
    ' from:jobalert@higheredjobs.com OR '
    ' from:no-reply@idealist.org OR '
    ' from:jobs@ziprecruiter.com OR '
    ' from:noreply@glassdoor.com OR '
    ' from:alerts@builtin.com) '
    '(subject:hiring OR subject:"job alert" OR subject:posted OR subject:opportunities OR subject:"new jobs")'
    ' OR from:hiring.cafe'
    ' OR from:welcometothejungle.com'
    ' OR from:trueup.io'
    ' OR from:getro.com'
    ')'
)


# ---------------------------------------------------------------------------
# Applied-jobs loader — parses pipeline markdown files to avoid duplicates
# ---------------------------------------------------------------------------

def load_applied_jobs(base_path=None):
    """
    Parse pipeline tracking files and return previously applied-to roles
    so score_job can skip duplicates.

    Reads:
        pipeline/tier1.md
        pipeline/tier2.md
        pipeline/archive.md

    Returns list of dicts:
        {
            'company': str,
            'role':    str,
            'status':  'active' | 'on_hold' | 'rejected' | 'eliminated',
            'source':  str,
        }
    """
    if base_path is None:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    files = {
        'tier1':   os.path.join(base_path, 'pipeline', 'tier1.md'),
        'tier2':   os.path.join(base_path, 'pipeline', 'tier2.md'),
        'archive': os.path.join(base_path, 'pipeline', 'archive.md'),
    }

    applied = []
    for kind, path in files.items():
        if not os.path.exists(path):
            continue
        with open(path, 'r') as f:
            content = f.read()
        if kind == 'archive':
            applied.extend(_parse_archive_file(content, path))
        else:
            applied.extend(_parse_pipeline_file(content, path))
    return applied


def _classify_status(text):
    t = text.lower()
    if any(p in t for p in ['on hold', 'indefinite hold', 'position on hold',
                             'hiring on hold', 'paused', 'frozen', 'role definition']):
        return 'on_hold'
    if any(p in t for p in ['rejected', 'rejection', 'declined',
                             'not moving forward', 'not selected', 'no longer']):
        return 'rejected'
    if any(p in t for p in ['position eliminated', 'role eliminated',
                             'eliminated', 'no longer available as posted']):
        return 'eliminated'
    return 'active'


def _parse_pipeline_file(content, path):
    """Parse pipeline/tier1.md and pipeline/tier2.md."""
    entries = []
    blocks = re.split(r'\n##\s+', content)
    for block in blocks[1:]:
        first_line = block.split('\n')[0]
        company = re.sub(r'^[\d.\s⭐]+', '', first_line).strip()
        role_m = re.search(r'\*\*Role:\*\*\s*(.+)', block)
        role = role_m.group(1).strip() if role_m else ''
        status_m = re.search(r'\*\*Status:\*\*\s*(.+)', block)
        status_text = status_m.group(1).strip() if status_m else ''
        entries.append({
            'company': company,
            'role':    role,
            'status':  _classify_status(status_text + ' ' + block),
            'source':  path,
        })
    return entries


def _parse_archive_file(content, path):
    """Parse pipeline/archive.md."""
    entries = []
    blocks = re.split(r'\n##\s+', content)
    for block in blocks[1:]:
        company = block.split('\n')[0].strip()
        reason_m = re.search(r'\*\*Reason:\*\*\s*(.+)', block)
        note_m   = re.search(r'\*\*Note:\*\*\s*(.+)', block)
        combined = ' '.join(filter(None, [
            reason_m.group(1) if reason_m else '',
            note_m.group(1)   if note_m   else '',
        ]))
        entries.append({
            'company': company,
            'role':    '',
            'status':  _classify_status(combined),
            'source':  path,
        })
    return entries


# ---------------------------------------------------------------------------
# Matching helpers
# ---------------------------------------------------------------------------

def _normalize(text):
    return re.sub(r'[^\w\s]', '', text.lower()).strip()


def _token_overlap(a, b):
    """Fraction of b's tokens that appear in a."""
    tokens_a = set(_normalize(a).split())
    tokens_b = set(_normalize(b).split())
    stop = {'the', 'a', 'an', 'of', 'for', 'and', 'at', 'in', 'to', 'inc', 'llc', 'llp'}
    tokens_a -= stop
    tokens_b -= stop
    if not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_b)


# ---------------------------------------------------------------------------
# Scoring constants — customize these for your background and preferences
# ---------------------------------------------------------------------------

# Sectors where you have direct work experience (boosts score).
DOMAIN_SIGNALS = [
    # Examples — replace with your own:
    # 'healthcare', 'health it', 'health insurance',
    # 'insurance', 'insurtech',
    # 'financial services', 'fintech',
    # 'property management',
]

# Companies to hard-skip (intentional passes, added manually).
# Matched against company name (lowercase, substring).
SKIP_COMPANIES = set()

# Sectors or technologies you're particularly excited about (extra boost).
# Example: compliance automation tools, AI infrastructure, etc.
BOOST_SECTOR_SIGNALS = [
    # Examples:
    # 'compliance automation', 'grc platform', 'grc saas',
    # 'vanta', 'drata', 'secureframe', 'auditboard', 'hyperproof',
]

# Domains outside your background that, when *required*, signal a gap.
# Keys are search strings (lowercase); values are human-readable labels.
FOREIGN_DOMAIN_SIGNALS = {
    # Examples — add domains that are genuine gaps for you:
    # 'fundraising technology': 'fundraising tech',
    # 'martech':                'marketing tech (MarTech)',
    # 'manufacturing':          'manufacturing',
}

# Industries or keywords to flag as cultural/values misalignment.
# Add your own dealbreakers here or in config.py via INDUSTRY_REDFLAGS.
_BUILTIN_CULTURE_REDFLAGS = {
    'crypto': re.compile(
        r'\b(blockchain|cryptocurrency|crypto|web3|defi|nft|decentralized\s+finance|digital\s+assets)\b',
        re.IGNORECASE,
    ),
    'gambling': None,  # handled via keyword list below
}
_GAMBLING_KEYWORDS = [
    'sports betting', 'sportsbook', 'online gambling', 'igaming', 'i-gaming',
    'online casino', 'daily fantasy', 'fantasy sports', 'wagering',
]

# Compiled pattern for required-experience language
_REQ_LANGUAGE_RE = re.compile(
    r'\b(required|must\s+have|proven\s+experience|demonstrated\s+experience|'
    r'\d+\+?\s+years?\s+(?:of\s+)?(?:experience\s+)?(?:in|with|within))\b',
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Main scorer
# ---------------------------------------------------------------------------

def score_job(job_data, applied_jobs=None, skip_location=False):
    """
    Score a job posting against your configured criteria.

    job_data fields:
        title          (str): job title
        description    (str): full job description text
        location       (str): location string from the posting
        salary         (str): salary text (e.g. "$150K-$180K")
        company        (str): company name
        source         (str): job board or source identifier
        url            (str): link to the posting
        commute_minutes (int, optional): drive time from your home location
        cta_accessible  (bool, optional): True if reachable via public transit

    applied_jobs (list, optional): output of load_applied_jobs()

    Returns dict:
        score          (int)
        tier           ('strong' | 'maybe' | 'filtered')
        url            (str)
        reasons        (list[str])
        green_flags    (list[str])
        red_flags      (list[str])
        low_confidence (bool)
    """

    score = 0
    reasons = []
    green_flags = []
    red_flags = []

    title           = job_data.get('title', '').lower()
    description     = job_data.get('description', '').lower()
    location        = job_data.get('location', '').lower()
    salary          = job_data.get('salary', '')
    company         = job_data.get('company', '').lower()
    source          = job_data.get('source', '').lower()
    url             = job_data.get('url', '')
    commute_minutes = job_data.get('commute_minutes')
    cta_accessible  = job_data.get('cta_accessible')

    # ------------------------------------------------------------------
    # Hard skip — company on intentional pass list
    # ------------------------------------------------------------------
    if any(skip in company for skip in SKIP_COMPANIES):
        return {
            'score':          0,
            'tier':           'filtered',
            'url':            url,
            'reasons':        [],
            'green_flags':    [],
            'red_flags':      [f"Company on skip list: {job_data.get('company', '')}"],
            'low_confidence': False,
        }

    # ------------------------------------------------------------------
    # 0. Nonprofit / University (+15 points, green flag)
    # ------------------------------------------------------------------
    nonprofit_sources = ['highered', 'idealist']
    nonprofit_company_keywords = [
        'nonprofit', 'non-profit', 'not-for-profit', '501(c)', '501c',
        'university', 'college', 'foundation', 'association', 'institute',
        'ngo', 'charity', 'charitable',
    ]
    _nonprofit_desc_patterns = [
        r'\b(?:non[-\s]?profit|not-for-profit|501\(c\)|501c|ngo|charity|charitable)\b',
        r'\b(?:university|college)\b',
        r'(?<![a-z] )(?<!itil )(?<!pmi )(?<!agile )(?<!linux )\bfoundation\b',
        r'(?<![a-z] )(?<!itil )(?<!pmi )\binstitute\b',
        r'\bassociation\b',
    ]
    is_nonprofit = (
        any(s in source for s in nonprofit_sources)
        or any(k in company for k in nonprofit_company_keywords)
        or any(re.search(p, description, re.IGNORECASE) for p in _nonprofit_desc_patterns)
    )
    if is_nonprofit:
        score += 15
        green_flags.append("Nonprofit or university employer")

    # ------------------------------------------------------------------
    # 1. Title / Level (+30 / +15 / +5 points)
    # ------------------------------------------------------------------
    weak_manager_patterns = [
        r'\bhelp\s*desk\s+manager\b',
        r'\bsupport\s+manager\b',
        r'\bservice\s*desk\s+manager\b',
        r'\bdesktop\s+support\s+manager\b',
        r'\bsite\s+reliability\s+(engineer|manager)\b',
        r'\bsre\s+manager\b',
    ]
    senior_titles = ['senior', 'director', 'vp', 'vice president', 'head of', 'chief']
    if any(t in title for t in senior_titles):
        score += 30
        reasons.append("Senior-level title")
    elif 'manager' in title and 'senior' not in title:
        if any(re.search(p, title, re.IGNORECASE) for p in weak_manager_patterns):
            score += 5
            red_flags.append("Weak manager title (help desk / support / SRE) — likely too narrow")
        else:
            score += 15
            reasons.append("Manager-level title")
    else:
        red_flags.append("Title may be too junior")

    # ------------------------------------------------------------------
    # 2. Location / Remote (+25 / +20 points)
    # ------------------------------------------------------------------
    if not skip_location:
        _remote_desc = bool(re.search(
            r'\b(fully\s+remote|100%\s+remote|work\s+remotely|remote\s+work|'
            r'remote\s+position|remote[\s,/]+us|remote[\s,/]+united\s+states|'
            r'location\s*:\s*remote|work\s+from\s+(?:home|anywhere))\b',
            description, re.IGNORECASE,
        ))
        is_remote = 'remote' in location or _remote_desc
        if is_remote:
            score += 25
            reasons.append("Remote position")
        else:
            if commute_minutes is not None and commute_minutes > MAX_COMMUTE_MINUTES:
                score -= 40
                red_flags.append(
                    f"Commute {commute_minutes} min exceeds {MAX_COMMUTE_MINUTES}-min limit"
                )
            elif 'hybrid' in description or (HOME_ZIP and HOME_ZIP[:5] in location):
                score += 20
                reasons.append("Local/Hybrid location")
                if cta_accessible:
                    score += 5
                    green_flags.append("Transit-accessible from your location")
                elif commute_minutes is not None:
                    reasons.append(f"~{commute_minutes} min drive from home")
            else:
                red_flags.append("Location unclear or not remote")

    # ------------------------------------------------------------------
    # 2b. Travel burden (-25, red flag)
    # ------------------------------------------------------------------
    travel_heavy = False

    _local_travel = ['local travel', 'metro area', 'within the city', 'day trip', 'local site']

    def _is_local_travel(ctx):
        return any(phrase in ctx for phrase in _local_travel)

    for m in re.finditer(r'(\d{1,3})\s*%', description, re.IGNORECASE):
        pct = int(m.group(1))
        if pct > 10:
            ctx_start = max(0, m.start() - 80)
            ctx_end   = min(len(description), m.end() + 80)
            ctx = description[ctx_start:ctx_end]
            if 'travel' in ctx and not _is_local_travel(ctx):
                travel_heavy = True
                break

    if not travel_heavy:
        for m in re.finditer(r'\b(\d+)\s+weeks?\b', description, re.IGNORECASE):
            if int(m.group(1)) > 4:
                ctx_start = max(0, m.start() - 80)
                ctx_end   = min(len(description), m.end() + 80)
                ctx = description[ctx_start:ctx_end]
                if 'travel' in ctx and not _is_local_travel(ctx):
                    travel_heavy = True
                    break

    if travel_heavy:
        score -= 25
        red_flags.append("High travel requirement (>~4 weeks/year)")

    # ------------------------------------------------------------------
    # 3. Broad scope vs. narrow specialization (+20 / -30 points)
    # ------------------------------------------------------------------
    broad_keywords  = ['infrastructure', 'operations', 'end user', 'it leadership',
                       'technology', 'enterprise', 'platform']
    narrow_keywords = ['disaster recovery only', 'grc only', 'compliance only',
                       'security only', 'backup specialist']

    if any(k in title or k in description for k in broad_keywords):
        score += 20
        reasons.append("Broad IT leadership scope")

    if any(k in title for k in narrow_keywords):
        score -= 30
        red_flags.append("Narrow specialization concern")

    # ------------------------------------------------------------------
    # 4. Industry fit (+15 / -20 points)
    # ------------------------------------------------------------------
    good_industries = ['healthcare', 'saas', 'technology', 'software', 'fintech']
    if any(ind in description for ind in good_industries):
        score += 15
        reasons.append("Industry alignment")

    if _BUILTIN_CULTURE_REDFLAGS['crypto'].search(description) or \
       _BUILTIN_CULTURE_REDFLAGS['crypto'].search(company):
        score -= 20
        red_flags.append("Crypto/blockchain/web3 industry")

    if any(k in description or k in company for k in _GAMBLING_KEYWORDS):
        score -= 20
        red_flags.append("Gambling/sports-betting industry")

    consulting_keywords = ['staffing firm', 'managed service provider', 'msp reseller',
                           'consulting firm', 'systems integrator', 'it staffing']
    if any(k in description for k in consulting_keywords):
        score -= 15
        red_flags.append("Pure consulting/staffing firm — prefer internal IT roles")

    # User-configured industry red flags (from config.py)
    for flag in INDUSTRY_REDFLAGS:
        if flag.lower() in description or flag.lower() in company:
            score -= 20
            red_flags.append(f"Industry flag: {flag}")

    # ------------------------------------------------------------------
    # 4b. Domain experience alignment (+15 green / -20 red)
    # ------------------------------------------------------------------
    if DOMAIN_SIGNALS:
        domain_match = any(sig in description or sig in company for sig in DOMAIN_SIGNALS)
        if domain_match:
            score += 15
            green_flags.append("Sector matches your experience")

    domain_gap_label = None
    if FOREIGN_DOMAIN_SIGNALS:
        for sig, label in FOREIGN_DOMAIN_SIGNALS.items():
            for m in _REQ_LANGUAGE_RE.finditer(description):
                ctx_start = max(0, m.start() - 30)
                ctx_end   = min(len(description), m.end() + 200)
                ctx       = description[ctx_start:ctx_end]
                if sig in ctx:
                    domain_gap_label = label
                    break
            if domain_gap_label:
                break

    if domain_gap_label:
        score -= 20
        red_flags.append(f"Required experience in domain outside your background: {domain_gap_label}")

    # ------------------------------------------------------------------
    # 4c. Boost sector (+15 green flag)
    # ------------------------------------------------------------------
    if BOOST_SECTOR_SIGNALS:
        boost_match = any(sig in description or sig in company for sig in BOOST_SECTOR_SIGNALS)
        if boost_match:
            score += 15
            green_flags.append("High-interest sector match")

    # ------------------------------------------------------------------
    # 5. Salary (+10 / red flag)
    # ------------------------------------------------------------------
    if salary and (MIN_SALARY_K or MIN_SALARY_NONPROFIT_K):
        k_nums = re.findall(r'\$(\d[\d,]*)\s*[kK]', salary)
        full_nums = [
            int(n.replace(',', '')) // 1000
            for n in re.findall(r'\$(\d[\d,]+)', salary)
            if int(n.replace(',', '')) >= 10_000
        ]
        if k_nums:
            min_salary = int(k_nums[0].replace(',', ''))
        elif full_nums:
            min_salary = full_nums[0]
        else:
            min_salary = None

        if min_salary is not None:
            threshold = MIN_SALARY_NONPROFIT_K if (is_nonprofit and MIN_SALARY_NONPROFIT_K) \
                        else MIN_SALARY_K
            if threshold:
                if min_salary >= threshold:
                    score += 10
                    reasons.append(f"Salary ${min_salary}K+ meets minimum (threshold: ${threshold}K)")
                else:
                    red_flags.append(f"Salary ${min_salary}K below ${threshold}K minimum")

    # ------------------------------------------------------------------
    # 6. People leadership (+20 green) / IC signal (-15 / -5 red)
    # ------------------------------------------------------------------
    full_text = title + ' ' + description

    leadership_patterns = [
        r'\bdirect reports?\b',
        r'\blead(?:ing|s)? a team\b',
        r'\bmanag(?:ing|es|e) a team\b',
        r'\boversee(?:ing|s)? a team\b',
        r'\bsupervis(?:e|ing|es)\b',
        r'\bpeople (manager|management|leadership)\b',
        r'\b\d+[\s\-]+(direct reports?|person team|member team)\b',
        r'\b(build|grow|scale|hire for) (a |the |your )?team\b',
        r'\bmanage (staff|employees|engineers|analysts|technicians)\b',
        r'\bteam of \d+\b',
    ]
    ic_patterns = [
        r'\bno direct reports?\b',
        r'\bindividual contributor\b',
        r'\bsole (it|technologist|engineer|analyst)\b',
        r'\bdepartment of one\b',
        r'\bnon[\s\-]?management\b',
        r'\bthis role does not manage\b',
        r'\bthis is not a (people |management )?management role\b',
    ]
    ic_weak_patterns = [
        r'\binaugural\b',
    ]

    has_leadership = any(re.search(p, full_text, re.IGNORECASE) for p in leadership_patterns)
    has_ic_signal  = any(re.search(p, full_text, re.IGNORECASE) for p in ic_patterns)
    has_ic_weak    = any(re.search(p, full_text, re.IGNORECASE) for p in ic_weak_patterns)

    if has_leadership:
        score += 20
        green_flags.append("Confirmed people leadership")
    elif has_ic_signal:
        score -= 15
        red_flags.append("Likely IC/solo role — no direct reports indicated")
    elif has_ic_weak:
        score -= 5
        red_flags.append("Inaugural role — may be IC/solo (verify team structure)")

    # ------------------------------------------------------------------
    # 7. Duplicate / already-applied check
    # ------------------------------------------------------------------
    if applied_jobs:
        for prior in applied_jobs:
            company_sim = _token_overlap(company, prior['company'])
            role_sim    = _token_overlap(title,   prior['role']) if prior['role'] else 0.0

            company_match = company_sim >= 0.6
            role_match    = role_sim >= 0.5

            if not company_match:
                continue

            if role_match or not prior['role']:
                if prior['status'] == 'active':
                    score -= 50
                    red_flags.append(
                        f"Already active in pipeline: {prior['company']} — {prior['role']}"
                    )
                elif prior['status'] == 'on_hold':
                    green_flags.append(
                        f"Previously on hold at {prior['company']} — may have reopened"
                    )
                elif prior['status'] == 'rejected':
                    score -= 50
                    red_flags.append(f"Previously rejected at {prior['company']}")
                elif prior['status'] == 'eliminated':
                    reasons.append(
                        f"Note: prior req at {prior['company']} was eliminated — "
                        f"this may be a new hire cycle"
                    )
                break
            else:
                reasons.append(
                    f"Note: different role previously at {prior['company']} ({prior['role']})"
                )

    # ------------------------------------------------------------------
    # Tier determination
    # ------------------------------------------------------------------
    if score >= 70:
        tier = 'strong'
    elif score >= 50:
        tier = 'maybe'
    else:
        tier = 'filtered'

    desc_words = len(description.split())
    low_confidence = desc_words < 50 or not title.strip()

    return {
        'score':          score,
        'tier':           tier,
        'url':            url,
        'reasons':        reasons,
        'green_flags':    green_flags,
        'red_flags':      red_flags,
        'low_confidence': low_confidence,
    }
