# Handoff — 2026-11-26 00:00 UTC: what remains

For whoever picks this up next, including a cold CLI session. This file lists what
is left and where to start. It points to the documents that hold the numbers rather
than copying them: a fact stored twice in this repo has been corrected in one place
only, repeatedly.

**Read first, in this order:**
1. `CLAUDE.md`: standing rules. Where this file and `CLAUDE.md` disagree, `CLAUDE.md` wins.
2. `HANDOFF.md`: project state and the next action (§2), and every number that was
   wrong at some point (§4).
3. `HANDOFF-2026-11-25-during-fetch.md`: the session that produced the current state.
   Its §2 has the rules for working while the fetch runs, which still apply.
4. `specs/004-turn-of-month-separation.md`, section *Gap fill* and its dated
   amendments: how the fetched data must be used. Fixed before any of it was seen.

---

## 1. Where things stand

- **`main` is at PR #6** (merge `3588db6`, by the user, 2026-11-26 18:17 UTC), which carries
  this session's work up to `deb7291`. After it, `research/remaining-work` added the specs
  006-018 triage (`2cb2c67`) and its handoff notes; check `git log origin/main..` for
  what is not yet on `main`. Agents do not merge or push to `main`; `gh` is not installed
  on this machine, so the user opens and merges pull requests on GitHub.
- **Next session: start at `handoffs/README.md`** (the priority list, verified on a cold
  clone 2026-11-26), after the fetch check in §2. §6 below holds the detail behind each
  priority. All handoffs are in `handoffs/` since 2026-11-26.
- **Tasks 1–4 of the during-fetch handoff are done.** Task 3's analysis is written
  and tested but cannot run until the fetch completes.
- **Spec 004, in one line:** B beats zero and unmatched control, but not
  weekday-matched control at the declared bar; criterion 4 passes; criterion 5 is
  pending the measured spread. Figures in `HANDOFF.md` §2 and the spec's *Results*.
- **Tests:** 128 pass after Tasks 5 and 6, the hybrid clock and the EWMA seed fix (`~/.venvs/usdjpy-bot/bin/python -m pytest -q tests`).

## 2. The fetch

`scripts/download_gap_fill.py all`, writing `data/tokyo_hours/`. What is fetched and why:
`specs/README.md`, *Dukascopy fetch*.

**Status snapshot, 2026-11-27 12:17 UTC** (`scripts/fetch_status.py`; re-run it, do not
trust this):

| | |
|---|---|
| Fetch process | alive, PID 89264 (+ caffeinate 89265), up 1 h 17 min since the 10:59 restart |
| Supervisor | running, PID 90253, since 11:08 UTC; no restarts needed yet |
| Stage 1 / 2 | complete (156 / 466 days) |
| Stage 3 | 592 of 2,506 days; 1,914 days, 6,380 requests left; reached 2008-11-19 |
| Overall | 39.1% of 10,478 requests |
| Pace | 112 requests in the last hour; 77/h over 6 h (ceiling 120/h) |
| ETA | 2.2 days at full pace (~29 Nov 17:00 UTC); 3.4 days at the 6 h pace (~30 Nov 22:00 UTC) |
| Errors, last 200 log lines | 13 HTTP 429, 11 connection errors, 1 stage restart |
| Process restarts in the log | 8 |
| Power | **on battery, 83%**: sleep on battery kills it and the supervisor cannot prevent that |

**Restarts are automatic since 2026-11-27 11:08 UTC** (user's decision):
`data/disk-utility/fetch_supervisor.sh` runs from `~/usdjpy-fetch-supervisor/` on the internal
disk and relaunches the fetch within about a minute of any early exit, waits out drive
dropouts, caps itself at 6 restarts an hour, and exits when `fetch.log` reports `stage 3
complete`. Each restart it makes adds a dated `--- restarted ... by fetch_supervisor ---` line
to `fetch.log` and writes the Python PID to `fetch.pid`. Check it with
`bash ~/usdjpy-fetch-supervisor/fetch_supervisor.sh status`; details in
`data/disk-utility/README.md`. The manual procedure below is the fallback if it is stopped.
It cannot stop the Mac sleeping on battery: **keep the Mac on mains power.**

**Deaths so far:** 2026-11-25 ~22:43; 2026-11-26 ~13:44, ~19:19, 20:16, 20:18, 23:39
(the user unplugged the drive by accident); 2026-11-27 10:17 (on AC, at a write) and
10:59 (the Mac slept on battery). Each was restarted, with a dated line in `fetch.log`.

**Why it dies (found 2026-11-26 ~20:18 UTC): the external drive drops out.** At 20:18 the
working directory on `/Volumes/bzk Drive` vanished and the volume remounted seconds later;
the fetch restarted at 20:17 died with it. The drive is a USB "Portable" 2 TB disk, exFAT,
`disksleep` 0. Every death fits: no traceback, no crash report, no logged kill, no sleep;
each at a write to the drive (a day file, then its `fetch.log` line). A process whose
stdout and stderr are files on a vanished volume cannot report its own failure. Battery
was a coincidence or a contributor (bus power), not the cause: the 4th death (20:16) was on
AC. Restarted at ~20:19 UTC as **PID 65043**. **The fix is physical or a relocation, and
the user's call:** reseat or replace the USB cable, use a port without a hub or a powered
hub, or move `data/tokyo_hours/` (or the repo) to the internal disk. Until then every
dropout kills the fetch and needs a restart.

**Day files written at a death may be truncated** (13:44 → `2024-08-05`, 19:19 →
`2007-04-03`, 20:16 → `2007-05-11`, 20:18 → whichever day was in flight). They count as
fetched by name, so the fetch never revisits them. They must not be opened while the fetch
runs (blinding); a truncated parquet fails loudly when the analysis loads it. Before the
analysis runs, decide with the user how to check them (re-fetch those days, or an
integrity pass that reads parquet metadata only).

**Status, in one command** (file names, mtimes and the log only; never opens a day file):

```bash
~/.venvs/usdjpy-bot/bin/python scripts/fetch_status.py              # snapshot: alive?, bars, pace, ETA, log tail
~/.venvs/usdjpy-bot/bin/python scripts/fetch_status.py --watch 60   # refresh every minute
```

It finds the main checkout's `data/tokyo_hours` from a worktree by itself. It is on
`research/remaining-work` (and `main` once merged), not in the main checkout, which stays
on `research/002-intervention-disclosure` until the fetch ends: run it from the worktree
or a clone. The older checks still work:

```bash
cd "/Volumes/bzk Drive/usdjpy-bot"
tail -3 data/tokyo_hours/fetch.log
ps -p "$(cat data/tokyo_hours/fetch.pid)"            # alive?
~/.venvs/usdjpy-bot/bin/python scripts/004_gap_fill_analysis.py --check   # days left per stage (filenames only)
```

**PID file gotcha (bit twice):** started as `caffeinate -i python ...`, the Python fetch
and `caffeinate` get adjacent PIDs and the one `Popen` reports is not reliably the
Python one. After a restart, write the PID whose `ps -o command=` starts with the venv's
`python`, and check it with `ps -p`.

From a worktree, add `--tree-root "/Volumes/bzk Drive/usdjpy-bot/data/tokyo_hours"`:
the default reads the worktree's own `data/tokyo_hours`, which is deliberately not
linked, and reports every stage as untouched. Request counts (not just days):
`download_gap_fill.planned(*STAGES[s][:3], out_dir=...)`, also filenames only.

- **It has died three times** (2026-11-25 ~22:43; 2026-11-26 ~13:44 and ~19:19 UTC; no
  traceback any time) and was restarted each time, with a dated line in `fetch.log`. Restart it the way `HANDOFF-2026-11-25-during-fetch.md` §2
  describes, from the **main checkout** (`/Volumes/bzk Drive/usdjpy-bot`), never from
  a worktree: a worktree's script writes into the worktree's own `data/`. Start it
  with `start_new_session=True`, write its PID to `data/tokyo_hours/fetch.pid`, and
  add a dated line to `fetch.log`.
- **No deadline** (user's decision, spec 004 *Amendment: field standards*). A day
  leaves the requirement only by a dated note in spec 004 recording the user's
  decision that it is unnecessary; pass those days to the analysis with `--waived`.
- **While it runs:** do not read `data/tokyo_hours/` beyond filenames, do not call
  `load_minute_bars` on it, and send nothing to datafeed.dukascopy.com.

## 3. Remaining work, in order

1. **When the fetch completes** (the log ends with `stage 3 complete`, and `--check`
   shows 0 days everywhere): **tell the user before running anything.** They may want
   to review step 0's thresholds and the analysis code first. Then:
   `python scripts/004_gap_fill_analysis.py`. If step 0's 2007–2014 gate fails, the
   script stops; amend the spec with a dated note saying what was seen, and use no
   fill until then.
2. **Record the filled run in spec 004.** Put the *filled* column beside *as run* in
   *Results* for figures 1–7, plus the diagnostics. Write the status line from the
   **weekday-matched** test and the **measured** criterion 5 column, and say so if as
   run and filled disagree on any kill criterion. Then update the copies the spec
   lists (`CLAUDE.md` *Current state* and trial budget, `HANDOFF.md` §2, the
   `specs/README.md` index), each saying which sample it quotes.
3. ~~**Task 5, harness gaps**~~ **Done 2026-11-26.** What was built, the two
   `window_trades` defects fixed, the diff proof, the DFF fetch and BoJ stamp fix that
   followed, and the spec 005 restatement (on the user's decision, confirmed from a fresh
   clone) are in `HANDOFF-2026-11-25-during-fetch.md` Task 5.
4. ~~**Task 6, the volatility model**~~ **Done 2026-11-26** (`src/usdjpy/vol.py`). What
   was built, the real-data checks, the user's choice of the hybrid minute-of-week clock
   (for spec 007 too), and the finding that spec 007 should use the bid are in
   `HANDOFF-2026-11-25-during-fetch.md` Task 6.
5. ~~**Spec 003 re-run check**~~ **Done 2026-11-26: restated, with the `ewma_vol` fix,
   on the user's decision.**
   - *Attribution.* Spec 003's first table reproduces exactly (every printed figure) on
     current code with **both** the HistData DST fix and the exec-hour spread fix undone
     and the old seed. The note here had said the exec-hour fix was already in; it was in
     the commit that carried the table (`f35dfb3`) but the table predates it. The spec's
     MDE paragraph (0.0613) matches the code with only the DST fix undone, so it was
     computed later: mixed provenance, now gone.
   - *Decisions (user, 2026-11-26).* (a) Fix `signals.ewma_vol`'s seed and restate spec 003
     once with it, rather than twice. (b) Fix `stats.ewma_standardise` now, though no
     result used it. Both now share `stats.ewma_variance_past` (expanding mean of past
     squared returns for 20 days, then the recursion): v[0] had been the variance of
     the whole series, future included. The seed alone moves spec 003's t by at most
     0.01; the variant that drops a 20-day burn-in instead moved h=10 by 0.24 through
     sample composition, so it was not used. `ewma_standardise` now returns len(r) - 1
     values.
   - *Verified first.* Code committed alone (`2ecd0c6`), cloned fresh: 128 tests pass,
     `rate_path_study.py --data` stdout and CSV byte-identical to the run the figures came
     from, and the synthetic harness section unchanged. Only then were spec 003 *Results*,
     `CLAUDE.md` (inference rule, *Current state*), `HANDOFF.md` §1 and §4 rewritten.
   - *Result.* max |t_hc| 1.80 → 1.78, MDE Sharpe 0.97 → 0.98; verdict unchanged.
6. ~~**Spec 001 housekeeping**~~ **Done 2026-11-26, and the reading decided** (2022+ by
   mean > 0, `PESSIMISTIC` by full-sample t ≥ 2: both rules pass; spec 001 *Results* gives
   the power argument and the disclosure). The finding that prompted the decision:
   Spec 001's figures had never been recorded in git: its *Results* read "_Pending._", and
   the verdict existed only in `gotobi_report.py`'s gitignored HTML. They are now in spec
   001 *Results*, on current code (fresh clone at `81c7b13`) and on first-run code (exec-hour
   and DST fixes undone). **Finding:** the report template, committed with the first run,
   reads "effect absent in 2022+" and "fails under PESSIMISTIC" as t < 2 within those
   slices. On that reading rule **1b passes every criterion, and rule 1a fails 2022+ on any
   code (t 0.97 now, 0.74 first run) and failed `PESSIMISTIC` on first-run code (t 1.62)**,
   so "upheld" was never true of 1a on that reading. On the plain mean > 0 reading both
   rules pass. Status copies updated (`CLAUDE.md`, `HANDOFF.md` §1 and §4, the
   `specs/README.md` index) and `gotobi_report.py`'s template now applies the same reading.
   Not restated as Gotobi-proper.

## 4. Ask the user first

- **Running any of specs 006–018 on USDJPY 2007–2024.** About five hypotheses of
  trial headroom remain (`CLAUDE.md`, trial budget), and the user counts specs.
- **Spec 019**, which replaced the JPY-cross breadth study on 2026-11-27. It needs a new
  HistData fetch of six pairs, made only after the Dukascopy fetch completes, and its
  Stage 2 needs the user's confirmation. `fetch_official.py` hardcodes `usdjpy`.
- **New fetches of any kind**, anything after `HOLDOUT_START`, any edit to kill
  criteria, renaming branches, and merging.
- **Merging the remaining collaborator branch** (unmerged on `origin`):
  - ~~`research/trial-budget`~~ **Deleted from `origin` 2026-11-26 on the user's
    instruction**, after its one piece still of use, `specs/TRIAGE-006-018.md`, was brought
    to `research/remaining-work` and rewritten for N = 5 (`2cb2c67`). It had been
    deliberately not adopted: its ledger counted configurations (effective N=11) and
    concluded spec 004 fails the Deflated Sharpe hurdle; **the user chose to count specs,
    N=5 (2026-11-25; `CLAUDE.md`, trial budget), after seeing it.** Do not reopen the count
    on its authority. Its tip was `8f7f216` (parent `fe8da8c`, both 2026-11-25); the objects
    stay in the local repository until `git gc` prunes them, so while they last it can be
    recovered with `git branch research/trial-budget 8f7f216`. Its DSR sensitivities
    (variance-adjusted SR_0; intervention days excluded), run on DST-corrected trades on
    2026-11-26, change nothing at N=5 (all 0.979-0.994) and were not brought.
  - **`feature/dukascopy-fetch`** (a collaborator): a separate resumable Dukascopy
    downloader with its own 429 handling. It edits `src/usdjpy/datasets.py`, which
    `main` changed for the HistData fix, so a merge needs care there. It sends
    requests to datafeed.dukascopy.com: do not run it on this machine while the
    gap-fill fetch runs, since the two would share one rate limit.

## 5. Housekeeping

- **Worktree.** This session worked in `.claude/worktrees/during-fetch`. `data/` and
  `results/` there are symlinks into the main checkout (`data/tokyo_hours` is
  deliberately not linked). It now carries `research/remaining-work`; remove it with
  `git worktree remove` only once that branch is pushed and no longer needed. The main
  checkout is still on `research/002-intervention-disclosure` at `ff8aad9`, whose
  upstream is gone; leave it until the fetch, which was started from it, finishes.
- **`results/archive/004_as_run_pre_dst_fix/`** holds the pre-DST-fix trades that
  `scripts/004_dst_fix_verification.py` and the spec's "was" figures rely on.
  `results/` is gitignored; the verification script's docstring says how to
  regenerate the archive on a clean clone.
- **`stash@{0}`** holds edits superseded by `origin/main`, verified line by line in an
  earlier session. Do not pop it.
- **AppleDouble files.** The repo is on exFAT. If git reports "non-monotonic index",
  run `dot_clean -m . && find . -name '._*' -delete` (outside `data/tokyo_hours/`
  while the fetch runs).

## 6. Scope for continuing (written 2026-11-26 18:00 UTC, before the merge to `main`)

The user asked for this so the next session can continue after the fetch and, until then,
work on what the Dukascopy data does not block. It lists options; what is chosen is the
user's call. **Their order is the priority list in `handoffs/README.md`** (since
2026-11-27: group A, not blocked by the fetch, before group B, which needs it), which cites
the items below by number. Everything below "Not blocked" may run while the fetch does, under §2's
rules (never read `data/tokyo_hours/`; send nothing to datafeed.dukascopy.com).

**What this session (2026-11-26) delivered**, in order, each recorded where it says:
Task 5 harness gaps; DFF/DGS2 fetched; BoJ call-rate stamp fixed; spec 005 restated;
Task 6 volatility model; hybrid minute-of-week clock; past-only EWMA seed and spec 003
restated; spec 001 results recorded. Tests: 128 pass. Every restatement was confirmed on
a fresh clone before it was written. Records: `HANDOFF-2026-11-25-during-fetch.md` Tasks 5
and 6, §3 items 3-6 above, `HANDOFF.md` §4 (superseded values).

### Blocked on the fetch (`data/tokyo_hours/` stage 3)
1. §3 item 1: tell the user, let them review step 0's thresholds and the analysis code,
   then run `scripts/004_gap_fill_analysis.py`. Its code path changed under it in Task 5
   (`window_trades` refactor: output proven identical on as-run trades, plus three
   trailing columns, all 0 / 0.0 / NaN there).
2. §3 item 2: record the filled run in spec 004 and its copies.

### Decisions only the user can make (no data needed)
3. ~~**Spec 001's kill-criterion reading**~~ Decided 2026-11-26 (§3 item 6): both rules pass.
4. ~~**Spec 007's return series**~~ **Decided 2026-11-27: bid** (spec 007 *Amendment
   2026-11-27*). Its rule said "1-min mid"; the measurement said use the
   bid (Task 6 record). Its clock is decided (`hybrid`). Changing "mid" is a rule change
   to an unrun spec, so the user's.
5. ~~**Spec 017 O2's HAR form**~~ **Deferred 2026-11-27** until spec 017 is unparked (spec 017
   *Note 2026-11-27*). Levels (as built; QLIKE slightly worse than naive at h=5)
   or log-HAR. Declare before spec 017 is run.
6. ~~**Trial budget for specs 006-018**~~ **Decided 2026-11-27: triage accepted with the
   JPY-cross amendment** (`specs/TRIAGE-006-018.md` *Sign-off*). Was (§4): about five hypotheses of headroom on USDJPY
   2007-2024, or route them to other pairs. **A per-spec proposal now exists:**
   `specs/TRIAGE-006-018.md` (brought from `research/trial-budget` 2026-11-26 and rewritten
   against N = 5). Accepted 2026-11-27 (see above).

### Not blocked by the Dukascopy data
7. **JPY-cross breadth study, replaced 2026-11-27 by spec 019** (yen-leg / dollar-leg split;
   the crosses share USDJPY's move, so they are not replication). The fetch it needs
   waits for the Dukascopy fetch to complete (user's instruction), though HistData is a
   different host. Originally: needs a
   HistData cross-pair fetch (a different host from Dukascopy, so no shared rate limit);
   `fetch_official.py` hardcodes `usdjpy`. Needs the user's go-ahead (new fetch). The
   harness from Tasks 5-6 applies unchanged.
8. **Data for specs 006-018**, each a new fetch or hand-built file, so each asks first:
   the US release calendar (specs 007, 008, 017 O5; `data/calendars/us_releases.csv`);
   S&P 500 for 012 and the other FRED series (full `fetch_official.py` run, which would
   also let the transcribed MOF intervention file be diffed against MOF's own CSV,
   `HANDOFF.md` §5). Already on disk: DFF, DGS2, VIX, COT, BoJ, FOMC, interventions.
9. **Done 2026-11-27 (A4; user accepted the restatement):** fixed-notional column in the
   table, `histdata`-only run, stale-close and block-phase checks recorded in spec 003
   *Follow-ups 2026-11-27*; verdict unchanged. Originally: **Spec 003 follow-ups its own *Results* list:** the "raw" column is not fixed-notional
   (`rate_path_signal` bakes in vol scaling; `sharpe_from_raw` mislabelled), and the clean
   re-run on `histdata` alone (2015-2024). Either changes figures: ask before restating.
10. **Specs whose inputs are ready, if the budget allows (item 6):** 013 (COT), 016
    (DGS2 + JGB + H.10 + portfolio simulator), 014 core (H.10 + DFF + BoJ + simulator),
    006 exit A/B (window and timestamp helpers; financing via DFF).

### Housekeeping after the merge
11. Once `research/remaining-work` is merged and the fetch has finished: remove the
    worktree (`git worktree remove`), and move the main checkout off
    `research/002-intervention-disclosure` (upstream gone; ask before renaming or deleting
    branches). Do not pop `stash@{0}`.
