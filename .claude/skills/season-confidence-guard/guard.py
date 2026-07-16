"""season-confidence-guard — the canonical implementation of both checks
(CLAUDE.md §6 verb 10). risk_scorer.py and honest-render-guard IMPORT this
module, so the guard cannot drift from the pipelines that rely on it.

Check 1 — season window: rankings only exist Nov 1 - Apr 30 (99.96% of all
complaints fall Nov-Apr; an off-season ranking would be meaningless).
Check 2 — gap confidence: if the historical pool feeding a prediction
overlaps the documented 2025 weather gaps beyond a frozen threshold, the
output must carry a reduced-confidence flag (must-never rule #5).

CLI:  python guard.py --date YYYY-MM-DD    exit 0 = in season, 4 = declined
"""
import sys

SEASON_LABEL = "Nov 1 - Apr 30"
GAP_FLAG_SHARE = 0.10   # frozen threshold (SCORING.md / rule #5)
GAP_PERIODS = "Feb (partial), Mar and Dec 2025 — documented weather gaps"

# Day-of-winter index: Nov 1 = 1 ... Apr 30 (Feb 29 included)
_DOW = {}
_i = 0
for _m, _dmax in [(11, 30), (12, 31), (1, 31), (2, 29), (3, 31), (4, 30)]:
    for _d in range(1, _dmax + 1):
        _i += 1
        _DOW[(_m, _d)] = _i


def day_of_winter(d):
    """1-based index within the Nov-Apr season, or None if out of season."""
    return _DOW.get((d.month, d.day))


def season_check(d):
    """(in_season, message). The message is the required §3/§4 explanation."""
    dow = day_of_winter(d)
    if dow is not None:
        return True, (f"In season: {d.date()} is day {dow} of winter "
                      f"({SEASON_LABEL}).")
    return False, (
        f"DECLINED: {d.date()} is outside the {SEASON_LABEL} season window. "
        f"99.96% of all complaints fall Nov-Apr; the workspace declines to "
        f"produce an off-season ranking rather than generate a meaningless "
        f"one (CLAUDE.md §4). No ranking produced.")


def gap_confidence(pool_gap_share):
    """(flagged, message) for a prediction whose historical pool has
    `pool_gap_share` of its days without usable weather (rule #5)."""
    if pool_gap_share > GAP_FLAG_SHARE:
        return True, (
            f"REDUCED CONFIDENCE: {pool_gap_share:.0%} of the historical "
            f"comparison window has no usable weather data ({GAP_PERIODS}). "
            f"The ranking stands but leans on a degraded baseline "
            f"(must-never rule #5).")
    return False, (f"Baseline weather coverage OK "
                   f"({pool_gap_share:.0%} of pool days in gap periods, "
                   f"threshold {GAP_FLAG_SHARE:.0%}).")


if __name__ == "__main__":
    import pandas as pd
    args = sys.argv[1:]
    if "--date" in args:
        target = pd.Timestamp(args[args.index("--date") + 1])
    else:
        target = pd.Timestamp.today().normalize() + pd.Timedelta(days=1)
    ok, msg = season_check(target)
    print(msg)
    sys.exit(0 if ok else 4)
