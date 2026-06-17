# config.example.py
# Copy this file to config.py and fill in your own values.
# config.py is gitignored — never commit it.

# ---------------------------------------------------------------------------
# Location
# ---------------------------------------------------------------------------

# Your home zip code — used to calculate commute time for on-site roles.
HOME_ZIP = "00000"

# Optional: a named landmark near you for CTA/transit accessibility checks.
# Leave blank to skip transit scoring.
HOME_ADDRESS = ""  # e.g. "1234 W Main St, Chicago, IL 60000"

# Maximum acceptable one-way commute in minutes (drive time).
MAX_COMMUTE_MINUTES = 60

# ---------------------------------------------------------------------------
# Compensation
# ---------------------------------------------------------------------------

# Minimum acceptable base salary (in thousands).
# Roles below this floor will be flagged or filtered.
MIN_SALARY_K = 150

# Optional: lower floor for mission-aligned roles (nonprofit, higher ed).
MIN_SALARY_NONPROFIT_K = 130

# ---------------------------------------------------------------------------
# Scoring preferences
# ---------------------------------------------------------------------------

# Industries or company types to automatically flag as red (values misalignment).
# Examples: "crypto", "gambling", "defense", "tobacco"
INDUSTRY_REDFLAGS = []

# Keywords that signal a role is likely individual-contributor (no direct reports).
# Matches against job title and description.
IC_SIGNALS = ["staff engineer", "senior engineer", "individual contributor"]

# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

# Number of days with no activity before a role is flagged as stale.
STALE_DAYS = 30

# Score threshold for the "apply this week" surfacing queue.
APPLY_THRESHOLD = 100
