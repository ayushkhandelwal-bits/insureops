"""Turn the IRDAI Handbook tables (extracted as-published to data/raw/irdai/*.csv)
into tidy, long-format CSVs in data/processed/.

Data origin: REAL (IRDAI Handbook on Indian Insurance Statistics 2023-24 and 2024-25).
Nothing here edits a published value. Labels are cleaned (whitespace, footnote marks)
and the original label is kept where it matters.

Usage:  python -I src/data_ingestion.py <project_root>
"""
import csv
import re
import sys
from pathlib import Path

import pandas as pd


def _clean(s: str) -> str:
    s = (s or "").replace("\xa0", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _num(v: str):
    """Published numeric cell -> float. Placeholders like '--' or 'NA' -> None (kept, flagged)."""
    try:
        return float(v.replace(",", ""))
    except ValueError:
        return None


GROUP_RE = re.compile(r"^(Public Sector|Private Sector|Stand-alone Health|Specialized) Insurers$")


def _segment(seg: str) -> str:
    """Table 62 renames segments over the years; map them to four stable names."""
    s = seg.lower()
    if s.startswith("government"):
        return "Government schemes"
    if s.startswith("group"):
        return "Group (excl. government)"
    if "family" in s and ("floater" in s) and not s.startswith("individual other") and not s.startswith("individual insurance"):
        return "Individual family floater"
    if s.startswith("individual"):
        return "Individual (non-floater)"
    if s == "total":
        return "Total"
    return seg


def _read(path: Path):
    rows = list(csv.reader(open(path, encoding="utf-8")))
    width = max(len(r) for r in rows)
    return [r + [""] * (width - len(r)) for r in rows], width


def _header_paths(rows, header_idx, width, year_row, ignore=("(Amount",)):
    """Forward-fill a multi-row header. A new value at a higher level resets lower levels."""
    paths = []
    current = [""] * len(header_idx)
    for c in range(width):
        for lvl, ri in enumerate(header_idx):
            v = _clean(rows[ri][c])
            if v and not v.startswith(ignore):
                current[lvl] = v
                for lower in range(lvl + 1, len(header_idx)):
                    current[lower] = ""
        paths.append(list(current))
    return paths


# ---------------------------------------------------------------- Table 66
def parse_t66(path: Path) -> pd.DataFrame:
    rows, width = _read(path)
    hdr = _header_paths(rows, [2, 3, 4, 5], width, 2)
    recs, section = [], ""
    for r in rows[6:]:
        label = _clean(r[0])
        if not label or label.startswith(("Note", "*")):
            continue
        if not any(_clean(x) for x in r[1:]) or label == "Details of Claims Development":
            section = re.sub(r"\*+", "", label).strip()
            continue
        for c in range(1, width):
            v = _clean(r[c])
            if v == "":
                continue
            year, handling, sub, measure = hdr[c]
            if not measure and c > 0 and hdr[c - 1][3] == "Number":
                measure = "Amount"
            if handling == "Grand Total" or not handling:
                handling, sub = "Grand Total", "Total"
            recs.append(dict(fiscal_year=year, section=section, line_item=label,
                             handling=handling.replace("For ", "").replace("Claims ", "").strip(),
                             claim_type=sub, measure=measure, value=_num(v), raw_value=v))
    df = pd.DataFrame(recs)
    df["handling"] = df["handling"].replace({"Handled through TPAs": "TPA", "handled directly": "Direct"})
    df["line_item"] = df["line_item"].str.replace(r"^claims ", "Claims ", regex=True)
    return df


def build_t66(raw: Path) -> pd.DataFrame:
    new = parse_t66(raw / "hb2425_table66_claims_development_ageing.csv")
    new["source_edition"] = "Handbook 2024-25"
    old = parse_t66(raw / "hb2324_table66_claims_development_ageing.csv")
    old = old[old.fiscal_year == "2014-15"].copy()     # only the year not in the newer edition
    old["source_edition"] = "Handbook 2023-24"
    df = pd.concat([old, new], ignore_index=True)
    df["unit"] = df["measure"].map({"Number": "claims", "Amount": "INR lakh"})
    df["data_origin"] = "REAL"
    return df


# ---------------------------------------------------------------- Table 53
def parse_t53(path: Path) -> pd.DataFrame:
    rows, width = _read(path)
    hdr = _header_paths(rows, [1, 2, 3], width, 1)
    recs, group = [], ""
    for r in rows[4:]:
        name = _clean(r[1])
        if not name:
            continue
        if not any(_clean(x) for x in r[2:]):
            group = name
            continue
        if name.startswith(("*", "#", "~", "$", '"Note')):
            continue
        is_total = "Total" in name
        for c in range(2, width):
            v = _clean(r[c])
            if v == "":
                continue
            year, block, metric = hdr[c]
            recs.append(dict(fiscal_year=year, insurer_group=group, insurer=re.sub(r"[~#$^*@]+", "", name).strip(),
                             is_total_row=is_total, block=block, metric=metric, value=_num(v), raw_value=v))
    df = pd.DataFrame(recs)
    df["unit"] = df["block"].map(lambda b: "% of claims paid" if b.startswith("Age") else "claims")
    df["scope"] = df["insurer_group"].map(lambda g: "Health only" if g.startswith("Stand-alone") else "All general lines (not health-only)")
    df["data_origin"] = "REAL"
    return df


# ---------------------------------------------------------------- Table 62
def parse_t62(path: Path) -> pd.DataFrame:
    rows, width = _read(path)
    hdr = _header_paths(rows, [2, 3, 4], width, 2)
    recs, group = [], ""
    for r in rows[5:]:
        name = _clean(r[1])
        if not name or name.startswith(("^", "#", "*", "@", "$")):
            continue
        if GROUP_RE.match(name) or not any(_clean(x) for x in r[2:]):
            group = name
            continue
        for c in range(2, width):
            v = _clean(r[c])
            if v == "":
                continue
            year, segment, metric = hdr[c]
            metric = metric.replace("Permium", "Premium")
            recs.append(dict(fiscal_year=year, insurer_group=group, insurer=re.sub(r"[~#$^*@]+", "", name).strip(),
                             is_total_row=("Total" in name), segment=_segment(segment), segment_as_published=segment, metric=metric, value=_num(v), raw_value=v))
    df = pd.DataFrame(recs)
    df["unit"] = df["metric"].map(lambda m: "ratio (1.0 = 100%)" if "Ratio" in m else "INR lakh")
    df["data_origin"] = "REAL"
    return df


# ---------------------------------------------------------------- Table 72
def parse_t72(path: Path) -> pd.DataFrame:
    rows, width = _read(path)
    hdr = _header_paths(rows, [2, 3, 4, 5, 6], width, 2)
    recs = []
    for r in rows[7:]:
        state = _clean(r[1])
        if not state or state.startswith("*"):
            continue
        for c in range(2, width):
            v = _clean(r[c])
            if v == "":
                continue
            year, business, basis, mode, metric = hdr[c]
            recs.append(dict(fiscal_year=year, state=state, is_total_row=(state == "Total"),
                             business=business, basis=basis, settlement_mode=(mode or basis).rstrip("*"),
                             metric="claims_paid_count" if metric.startswith("No.") else "claims_paid_amount",
                             value=_num(v), raw_value=v))
    df = pd.DataFrame(recs)
    df["unit"] = df["metric"].map({"claims_paid_count": "claims", "claims_paid_amount": "INR lakh"})
    df["data_origin"] = "REAL"
    return df


def main(root: Path):
    raw = root / "data/raw/irdai"
    out = root / "data/processed"
    out.mkdir(parents=True, exist_ok=True)
    tables = {
        "irdai_t66_claims_development_ageing.csv": build_t66(raw),
        "irdai_t53_insurer_claims_status.csv": parse_t53(raw / "hb2425_table53_status_of_claims_general_health_insurers.csv"),
        "irdai_t62_insurer_segment_icr.csv": parse_t62(raw / "hb2425_table62_health_nep_incurred_claims_icr.csv"),
        "irdai_t72_state_claim_settlement.csv": parse_t72(raw / "hb2425_table72_statewise_health_claim_settlement.csv"),
    }
    for name, df in tables.items():
        df.to_csv(out / name, index=False)
        print(f"{name}: {df.shape[0]:,} rows x {df.shape[1]} cols")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
