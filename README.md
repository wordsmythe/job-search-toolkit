# Job Search Toolkit

Python tooling and markdown templates for a structured, systematic job search — built around the [Never Search Alone](https://www.phyl.org/nsa) methodology by Phyl Terry.

## What's in the box

- **Job scorer** (`scripts/job_scorer.py`) — scores job postings against your configured criteria and returns a score, tier, and a list of green and red flags
- **Pipeline templates** (`templates/pipeline/`) — markdown files for tracking active applications (Tier 1), your watchlist (Tier 2), and closed roles (archive)
- **Accomplishments database template** (`templates/accomplishments/database.md`) — STAR-format story library organized by skill domain; the source of truth for resume and cover letter generation
- **Setup guide** (`docs/setup.md`) — how to get started

## Built-in assumptions — read before using

The scorer was built for a specific search and ships with opinions baked in. You will need to adjust these for your situation:

**Role level:** The scoring weights favor senior-level titles (Director, VP, Head of, Senior Manager) and penalizes titles that read as individual-contributor or first-line support. If you're searching at a different level, tune the title logic in `job_scorer.py`.

**People leadership:** Confirmed people management (direct reports, team leadership) is a green flag; IC roles are penalized. If you're not looking for management roles, flip this.

**Location:** Remote roles score highest. On-site roles are scored against a configurable commute limit. Set `HOME_ZIP` and `MAX_COMMUTE_MINUTES` in `config.py`.

**Salary floor:** Roles below your configured minimum salary are flagged. Nonprofits and universities can have a separate (lower) floor. Set `MIN_SALARY_K` and `MIN_SALARY_NONPROFIT_K` in `config.py`.

**Industry red flags:** Crypto/blockchain and gambling/sports-betting are penalized by default as values misalignments. Add your own via `INDUSTRY_REDFLAGS` in `config.py`, or remove the defaults from the scorer if they don't apply to you.

**Domain signals:** `DOMAIN_SIGNALS` (sectors where you have experience) and `FOREIGN_DOMAIN_SIGNALS` (domains that would be a gap) are empty by default. Fill them in with your background.

**Boost sector:** `BOOST_SECTOR_SIGNALS` lets you add a score bump for industries or technologies you're particularly interested in. Empty by default.

## Gmail integration

The `scan_job_alerts.py` script is designed to work with [Claude Code](https://claude.ai/code)'s Gmail MCP integration. Without it, the scorer can still be called directly — you just won't have automated email ingestion. See the script header for details.

The `GMAIL_SEARCH_STRING` in `job_scorer.py` includes senders for LinkedIn, Indeed, HigherEdJobs, Idealist, ZipRecruiter, Glassdoor, Builtin, HiringCafe, Welcome to the Jungle, TrueUp, and Getro. If you receive job alerts from other sources, add their sender addresses to that string.

## Configuration

```bash
cp config.example.py config.py
# edit config.py with your preferences
```

`config.py` is gitignored. Never commit it.

## License

[GNU Affero General Public License v3](LICENSE) — free to use, modify, and share; derivative works must remain open source.
