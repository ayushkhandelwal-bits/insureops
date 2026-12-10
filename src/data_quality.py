"""Data quality checks for the processed IRDAI tables.

Writes docs/data_quality_report.md and data/processed/dq_issues.csv.
Usage: python -I src/data_quality.py <project_root>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ISSUES = []
RESULTS = []   # (table, check, outcome, detail)


def note(table, check, ok, detail):
    if isinstance(ok, str):
        outcome = "WARN"
    else:
        outcome = "PASS" if bool(ok) else "FAIL"
    RESULTS.append((table, check, outcome, detail))


def issue(table, key, check, expected, actual):
    ISSUES.append(dict(table=table, key=key, check=check, expected=expected, actual=actual,
                       gap=None if expected is None or actual is None else actual - expected))


# --------------------------------------------------------------- T66
def check_t66(d):
    t = "irdai_t66"
    note(t, "Non-numeric cells", d.value.isna().sum() == 0, f"{d.value.isna().sum()} cells")
    dup = d.duplicated(["fiscal_year", "section", "line_item", "handling", "claim_type", "measure"]).sum()
    note(t, "Duplicate keys", dup == 0, f"{dup} duplicates")
    neg = d[d.value < 0]
    note(t, "Negative values", len(neg) == 0 or "warn",
         f"{len(neg)} negative cells: " + "; ".join(sorted({f"{r.fiscal_year} {r.line_item} ({r.handling}, {r.claim_type})" for r in neg.itertuples()}))[:400])

    w = d.pivot_table(index=["fiscal_year", "handling", "claim_type", "measure"], columns="line_item", values="value")
    O, N, P, R, C = ("Claims outstanding at the beginning of the FY", "New claims registered during the FY",
                     "Claims paid during the FY", "Claims repudiated during the FY", "Claims outstanding at the end of the FY")
    D = "Claims Disallowed"
    bad_cnt = bad_amt = 0
    for idx, r in w.iterrows():
        yr, h, ct, m = idx
        if any(pd.isna(r.get(k)) for k in (O, N, P, R, C)):
            continue
        dis = r.get(D, np.nan)
        if m == "Amount" and pd.isna(dis):
            continue  # amounts cannot reconcile before 'Disallowed' was reported (2020-21)
        exp = r[O] + r[N] - r[P] - r[R] - (dis if m == "Amount" else 0)
        tol = 1.0 if m == "Number" else 1.0  # 1 claim / Rs 1 lakh
        if abs(exp - r[C]) > tol:
            issue("irdai_t66", f"{yr}|{h}|{ct}|{m}", "roll-forward", exp, r[C])
            if m == "Number":
                bad_cnt += 1
            else:
                bad_amt += 1
    n_cnt = len([i for i in w.index if i[3] == "Number"])
    note("irdai_t66", "Roll-forward: opening + new - paid - repudiated = closing (counts)",
         "warn" if bad_cnt else True, f"{bad_cnt} of {n_cnt} year x channel x type combinations differ by >1 claim")
    note("irdai_t66", "Roll-forward incl. disallowed (amounts, 2020-21 on)",
         "warn" if bad_amt else True, f"{bad_amt} combinations differ by >Rs 1 lakh")

    g = d[(d.handling == "Grand Total") & (d.measure == "Number")].pivot_table(index="fiscal_year", columns="line_item", values="value")
    yrs = list(g.index)
    breaks = []
    for a, b in zip(yrs[:-1], yrs[1:]):
        gap = g.loc[b, O] - g.loc[a, C]
        if abs(gap) > 1:
            breaks.append(f"{a}->{b}: {gap:+,.0f}")
            issue("irdai_t66", f"{a}->{b}|Grand Total|Number", "closing(t) = opening(t+1)", g.loc[a, C], g.loc[b, O])
    note("irdai_t66", "Continuity: closing O/S (t) = opening O/S (t+1)", "warn" if breaks else True,
         "; ".join(breaks) or "all equal")

    # channel additivity: TPA + Direct = Grand Total (Total claim type)
    s = d[(d.claim_type == "Total")].pivot_table(index=["fiscal_year", "line_item", "measure"], columns="handling", values="value")
    s = s.dropna()
    diff = (s["TPA"] + s["Direct"] - s["Grand Total"]).abs()
    note("irdai_t66", "TPA + Direct = Grand Total", (diff <= 1).all() or "warn",
         f"{(diff > 1).sum()} of {len(diff)} cells differ by >1 (max {diff.max():,.1f})")

    # claim types add to Total within channel
    sub = d[(d.handling != "Grand Total")]
    parts = sub[sub.claim_type != "Total"].groupby(["fiscal_year", "line_item", "handling", "measure"]).value.sum()
    tot = sub[sub.claim_type == "Total"].set_index(["fiscal_year", "line_item", "handling", "measure"]).value
    j = pd.concat([parts.rename("parts"), tot.rename("total")], axis=1).dropna()
    dd = (j.parts - j.total).abs()
    note("irdai_t66", "Claim types sum to channel Total", (dd <= 1).all() or "warn",
         f"{(dd > 1).sum()} of {len(dd)} cells differ by >1 (max {dd.max():,.1f})")

    # ageing buckets sum to totals
    probs = 0
    for sec, total_item in [("Ageing of Paid claims", "Paid Claims Total"),
                            ("Ageing of repudiated claims", "Repudiated Claims Total"),
                            ("Ageing of outstanding claims", "Outstanding Claims Total")]:
        x = d[d.section == sec]
        b = x[x.line_item != total_item].groupby(["fiscal_year", "handling", "claim_type", "measure"]).value.sum()
        tt = x[x.line_item == total_item].set_index(["fiscal_year", "handling", "claim_type", "measure"]).value
        jj = pd.concat([b.rename("b"), tt.rename("t")], axis=1).dropna()
        probs += int(((jj.b - jj.t).abs() > 1).sum())
    note("irdai_t66", "Ageing buckets sum to section total", probs == 0 or "warn", f"{probs} cells differ by >1")

    # ageing totals agree with development lines
    m = []
    for tot_item, dev_item in [("Paid Claims Total", P), ("Repudiated Claims Total", R), ("Outstanding Claims Total", C)]:
        a = d[(d.line_item == tot_item)].set_index(["fiscal_year", "handling", "claim_type", "measure"]).value
        b = d[(d.line_item == dev_item)].set_index(["fiscal_year", "handling", "claim_type", "measure"]).value
        jj = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
        m.append(int(((jj.a - jj.b).abs() > 1).sum()))
    note("irdai_t66", "Ageing totals = paid / repudiated / closing O/S lines", sum(m) == 0 or "warn",
         f"paid {m[0]}, repudiated {m[1]}, outstanding {m[2]} cells differ by >1")

    frac = d[(d.measure == "Number") & (d.value % 1 != 0)]
    note("irdai_t66", "Claim counts are whole numbers", "warn" if len(frac) else True,
         f"{len(frac)} fractional count cells (years: {', '.join(sorted(frac.fiscal_year.unique()))}) - treat bucket counts as estimates")

    pi = d[(d.line_item == "Penal Interest Paid") & (d.handling == "Grand Total")].pivot(index="fiscal_year", columns="measure", values="value")
    paid_amt = g_amt = d[(d.line_item == P) & (d.handling == "Grand Total") & (d.measure == "Amount")].set_index("fiscal_year").value
    flags = []
    for y, r in pi.iterrows():
        share = r["Amount"] / paid_amt[y] * 100
        if share > 1:
            flags.append(f"{y}: Rs {r['Amount']/100:,.0f} cr on {r['Number']:,.0f} claims = {share:.1f}% of amount paid")
            issue("irdai_t66", f"{y}|Penal Interest", "plausibility: penal interest <= 1% of paid", None, r["Amount"])
    note("irdai_t66", "Plausibility: penal interest small relative to claims paid", "warn" if flags else True,
         "; ".join(flags) or "ok")


# --------------------------------------------------------------- T53
def check_t53(d):
    t = "irdai_t53"
    ph = d[d.value.isna()]
    note(t, "Placeholders ('-', '--')", "warn" if len(ph) else True,
         f"{len(ph)} cells for {ph.insurer.nunique()} insurers (new or merged companies); kept as NULL")
    w = d[d.block == "Number of Claims"].pivot_table(index=["insurer", "fiscal_year"], columns="metric", values="value")
    need = ["Claims O/S at start of the period", "Claims intimated/ booked during the period", "Claims paid during the period",
            "Claims repudiated during the period", "Claims closed during the period", "Claims O/S at the end of period"]
    w = w.dropna(subset=need)
    exp = w[need[0]] + w[need[1]] - w[need[2]] - w[need[3]] - w[need[4]]
    gap = (exp - w[need[5]])
    bad = gap[gap.abs() > 1]
    for k, v in bad.items():
        issue(t, "|".join(k), "roll-forward", exp[k], w.loc[k, need[5]])
    note(t, "Roll-forward per insurer-year", "warn" if len(bad) else True, f"{len(bad)} of {len(gap)} insurer-years differ by >1 claim")
    a = d[d.block.str.startswith("Age")].groupby(["insurer", "fiscal_year"]).value.sum()
    a = a[a > 0]
    off = a[(a - 100).abs() > 0.5]
    note(t, "Ageing % sums to 100", "warn" if len(off) else True, f"{len(off)} of {len(a)} insurer-years off by >0.5 pp")
    note(t, "Scope", "warn", "Multi-line general insurers report all lines; only Stand-alone Health Insurer rows are health-only")


# --------------------------------------------------------------- T62
def check_t62(d):
    t = "irdai_t62"
    w = d.pivot_table(index=["insurer", "fiscal_year", "segment"], columns="metric", values="value").dropna()
    w = w[w["Net Earned Premium"] > 0]
    calc = w["Claims Incurred (Net)"] / w["Net Earned Premium"]
    off = (calc - w["Incurred Claims Ratio"]).abs() > 0.005
    note(t, "ICR = claims incurred / net earned premium", off.sum() == 0 or "warn", f"{off.sum()} of {len(off)} cells differ by >0.5 pp")
    neg = d[(d.metric == "Net Earned Premium") & (d.value < 0)]
    note(t, "Negative net earned premium", "warn" if len(neg) else True,
         f"{len(neg)} cells (possible after reinsurance cessions / run-off); ICR not meaningful there")
    gt = d[(d.insurer == "Grand Total") & (d.segment == "Total") & (d.metric == "Incurred Claims Ratio")].set_index("fiscal_year").value
    note(t, "Industry ICR 2024-25 (handbook basis)", True,
         f"{gt.get('2024-25', np.nan)*100:.2f}% - IRDAI Annual Report quotes 85.34% (different basis); cite the source used")


# --------------------------------------------------------------- T72
def check_t72(d):
    t = "irdai_t72"
    s = d[~d.is_total_row].groupby(["fiscal_year", "business", "basis", "settlement_mode", "metric"]).value.sum()
    tot = d[d.is_total_row].set_index(["fiscal_year", "business", "basis", "settlement_mode", "metric"]).value
    j = pd.concat([s.rename("states"), tot.rename("total")], axis=1).dropna()
    rel = ((j.states - j.total).abs() / j.total.replace(0, np.nan)).fillna(0)
    note(t, "States sum to published Total", (rel <= 0.001).all() or "warn", f"{(rel > 0.001).sum()} of {len(rel)} cells differ by >0.1%")
    note(t, "Coverage", "warn", "Individual and Group business only; Government schemes are excluded from this table")


def write_report(root: Path):
    df = pd.DataFrame(RESULTS, columns=["table", "check", "outcome", "detail"])
    pd.DataFrame(ISSUES).to_csv(root / "data/processed/dq_issues.csv", index=False)
    lines = ["# Data Quality Report - IRDAI tables (REAL data)", "",
             "Generated by `src/data_quality.py`. Row-level exceptions are in `data/processed/dq_issues.csv`.", "",
             "| Table | Check | Result | Detail |", "|---|---|---|---|"]
    for r in df.itertuples():
        lines.append(f"| {r.table} | {r.check} | {r.outcome} | {r.detail} |")
    (root / "docs/data_quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(df.to_string(index=False, max_colwidth=110))
    print(f"\n{len(ISSUES)} row-level issues")


def main(root: Path):
    p = root / "data/processed"
    check_t66(pd.read_csv(p / "irdai_t66_claims_development_ageing.csv"))
    check_t53(pd.read_csv(p / "irdai_t53_insurer_claims_status.csv"))
    check_t62(pd.read_csv(p / "irdai_t62_insurer_segment_icr.csv"))
    check_t72(pd.read_csv(p / "irdai_t72_state_claim_settlement.csv"))
    write_report(root)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
