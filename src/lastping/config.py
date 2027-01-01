"""Every rule of the subnet that is a number lives here."""

import math

# --- the version of the rules, also of those that are no number -------------
RULES = 1                      # every night and every payment names it, and where none is named it is 1
                               # How it changes: docs/design.md. The package needs a new number then too, or pip
                               # keeps the old copy

# --- the question ---------------------------------------------------------
HORIZONS = (24, 48, 72)        # hours after the last night's midnight
TRACK_HOURS = 120              # hours of track a model is shown
WIND_HOURS = tuple(range(-120, 73, 6))     # valid hours of the wind series
CURRENT_LEADS = (-36, 12, 36, 60)          # noon of day -2, then forecast noons
PATCH_KM = (-80.0, -40.0, 0.0, 40.0, 80.0) # currents are given on a 5 x 5 patch, km from the last position

# --- which buoys are asked about --------------------------------------------
LAST_REPORT_H = 2              # last report at most this long before midnight
MIN_TRACK_H = 24               # shortest track
NEAR_H = 0.5                   # a report this close to a full hour counts for it, hours without one are marked as missing
DAY_AGO_H = (12, 36)           # one report must lie between these hours, so that the last day's drift is known
MIN_MOVE_KM_48H = 3.0          # slower than this is stranded or moored
FROZEN_H = 6                   # the very same position for this long: broken GPS
TWIN_KM = 2.0                  # two codes this close for 48 h are one object
MAX_STEP_KM_H = 20.0           # faster than this between two hours is a glitch
MIN_CASES = 500                # a night with fewer questions is skipped

# --- the truth ----------------------------------------------------------------
TRUTH_WINDOW_H = 1             # a report within one hour of the horizon counts
MAX_KM_PER_DAY = 260.0         # nothing drifts faster

# --- the clock ------------------------------------------------------------------
BUILD_DELAY_H = 6              # the package is frozen six hours after midnight
TRUTH_DELAY_H = 6              # the truth is frozen six hours after the horizon

# --- the answer: a map made of up to five ellipses ------------------------------
COMPONENTS = 5
FIELDS = 6                     # weight, east, north, size 1, size 2, angle
NU = 4.0                       # heavy tails (Student t)
MIN_SIZE_KM = 1.0
UNIFORM = 0.01                 # 1% spread over every reachable place

# --- the mark -----------------------------------------------------------------------
YARDSTICK = "strong"           # our strongest formula: published, and the same for everybody
ONE_QUESTION = 3.0             # on one question no file counts as more than this better or worse than the yardstick (20 times the area)

# --- the file --------------------------------------------------------------------
MAX_FILE_BYTES = 3 * 1024 * 1024
MAX_PACE = 4.0                 # a file may take so many times as long as the yardstick on the same machine: about 5 seconds on a small server
MAX_MEMORY_BYTES = 1024 ** 3
DOWNLOAD_SECONDS = 60
MAX_UNANSWERED = 0.01          # so many questions of a night may stay without a valid map

# --- the line of champions ---------------------------------------------------------
EXAM_DAYS = 5                  # all nights since its lock decide whether a file gets in, and there have to be so many
RACE_NIGHTS = 30               # when there are more, the newest thirty decide
MARGIN = 0.02                  # a new champion needs a 2% smaller search area
TWIN = 0.002                   # files that differ by less than this much sea may be copies of each other
PRESENT = 0.5                  # who has answered on a smaller part of the nights holds up nobody
RACE_FILES = 3                 # so many files of one miner can wait for their turn
GUEST_NIGHTS = 10              # so long a file is asked even if its miner has been pushed out of the subnet
PAY_DAYS = 14
FULL_PAY = math.log(4 / 3)     # a quarter less sea earns the whole pool
HALF_LIFE_DAYS = 30            # the pay for a step halves in so many days

# --- the lock -------------------------------------------------------------------------
LOCK_PREFIX = "lastping1"
LOCK_CHANNEL = 1
MAX_LOCK_BYTES = 512
SAY_PREFIX = "lastping1:say:"   # what a miner tells everybody stands beside its lock, in a channel of its own (site/js/said.js)
SAY_CHANNEL = 2

# --- the record -----------------------------------------------------------------------------
KEEP_DAYS = 16                  # so long source data and world maps stay in the folder, later only in its history

# --- where things are --------------------------------------------------------------------
NETWORK = "test"                # Bittensor testnet
NETUID = 775                    # number of our subnet there
RECORD_URL = "https://furkan3152.github.io/last-ping-record"
PAGE_URL = "https://furkan3152.github.io/last-ping/"            # the same pages as at lastping.org. It stands in the feed, which the check compares word for word, so it stays
PROGRAM_URL = "https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip"      # what pip installs
TRAINING = tuple(f"{RECORD_URL}/training/{part}.npz" for part in ("2026-10-14_2026-11-17", "2026-11-18_2026-12-22"))
AUTUMN = f"{RECORD_URL}/training/2025-10-01_2025-12-31.npz"      # the same season a year before. The five unpaid files have not learned from it
OLDER = "https://raw.githubusercontent.com/furkan3152/last-ping-record/training/nights/"      # a branch of its own, so that the record stays small. index.txt names the files
