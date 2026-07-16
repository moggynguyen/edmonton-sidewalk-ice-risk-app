"""Fixed pipeline — CLAUDE.md §6 verb 6.

Joins complaints <-> neighbourhood boundaries on name (case-insensitive,
the documented 99.4% join) and classifies every complaint row:

  matched                    joined to a boundary; used for modelling
  excluded_known_mismatch    one of the FOUR documented renames/mismatches
                             (must-never rule #6): excluded from
                             neighbourhood-level modelling, counted on-screen
  excluded_no_neighbourhood  blank neighbourhood (documented ~2.3%): cannot
                             join, excluded and counted separately
  UNRECOGNIZED_ESCALATE      any OTHER unmatched value — per §7 governance
                             this is NOT auto-excluded; the pipeline flags
                             it loudly and exits non-zero so a human
                             adjudicates before anything ships

Outputs (cached in Knowledge/Dataset/derived/):
  complaints_joined.csv   complaint rows + nbhd_key + join_status
  join_exclusions.json    the on-screen exclusion summary downstream
                          outputs must display (rule #6)

Exit codes: 0 ok; 3 = unrecognized mismatch needs human review.
"""
import json
import os
import sys

import pandas as pd

DS = os.path.join("Knowledge", "Dataset")
DERIVED = os.path.join(DS, "derived")
OUT_CSV = os.path.join(DERIVED, "complaints_joined.csv")
OUT_JSON = os.path.join(DERIVED, "join_exclusions.json")

KNOWN_MISMATCHES = {
    "OLIVER",                        # renamed -> Wîhkwêntôwin
    "CHAPPELLE AREA",                # boundaries carry CHAPPELLE
    "HERITAGE VALLEY TOWN CENTRE",   # code mismatch documented; name may join
    "LEWIS FARMS INDUSTRIAL",
}


def run(force=False):
    os.makedirs(DERIVED, exist_ok=True)
    if not force and os.path.exists(OUT_CSV) and os.path.exists(OUT_JSON):
        with open(OUT_JSON) as f:
            summary = json.load(f)
        print("Loaded from cache (use --force to recompute).")
        return summary

    c = pd.read_csv(os.path.join(DS, "snow_on_walk_complaints.csv"), dtype=str)
    b = pd.read_csv(os.path.join(DS, "neighbourhood_boundaries.csv"), dtype=str)

    boundary_names = set(b["name"].str.strip().str.upper())
    key = c["neighbourhood"].str.strip().str.upper()

    status = pd.Series("matched", index=c.index)
    status[c["neighbourhood"].isna()] = "excluded_no_neighbourhood"
    unmatched = key.notna() & ~key.isin(boundary_names)
    status[unmatched & key.isin(KNOWN_MISMATCHES)] = "excluded_known_mismatch"
    status[unmatched & ~key.isin(KNOWN_MISMATCHES)] = "UNRECOGNIZED_ESCALATE"

    c_out = c.copy()
    c_out["nbhd_key"] = key
    c_out["join_status"] = status
    c_out.to_csv(OUT_CSV, index=False)

    total = len(c)
    known = c_out[status == "excluded_known_mismatch"]
    summary = {
        "total_rows": total,
        "matched": int((status == "matched").sum()),
        "excluded_known_mismatch": int(len(known)),
        "excluded_known_mismatch_pct": round(len(known) / total * 100, 2),
        "excluded_known_breakdown":
            known["nbhd_key"].value_counts().to_dict(),
        "excluded_no_neighbourhood": int(
            (status == "excluded_no_neighbourhood").sum()),
        "excluded_no_neighbourhood_pct": round(
            (status == "excluded_no_neighbourhood").mean() * 100, 2),
        # The on-screen caveat total (CLAUDE.md rule #6): BOTH components.
        "excluded_total": int(status.isin(
            ["excluded_known_mismatch", "excluded_no_neighbourhood"]).sum()),
        "excluded_total_pct": round(status.isin(
            ["excluded_known_mismatch",
             "excluded_no_neighbourhood"]).mean() * 100, 2),
        "unrecognized_escalate": int(
            (status == "UNRECOGNIZED_ESCALATE").sum()),
        "unrecognized_values": sorted(
            c_out.loc[status == "UNRECOGNIZED_ESCALATE", "nbhd_key"]
            .dropna().unique().tolist()),
    }
    with open(OUT_JSON, "w") as f:
        json.dump(summary, f, indent=2)
    return summary


if __name__ == "__main__":
    force = "--force" in sys.argv
    s = run(force=force)
    print(json.dumps(s, indent=2))
    if s["unrecognized_escalate"]:
        print("\n*** ESCALATE (CLAUDE.md §7): unrecognized neighbourhood "
              "mismatches found — NOT auto-excluded. A human must adjudicate "
              f"these values before outputs ship: {s['unrecognized_values']}")
        sys.exit(3)
    print(f"\nOK — matched {s['matched']:,} of {s['total_rows']:,}; "
          f"rule-#6 exclusions {s['excluded_known_mismatch']} "
          f"({s['excluded_known_mismatch_pct']}%); "
          f"no-neighbourhood {s['excluded_no_neighbourhood']:,}.")
