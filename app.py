# -*- coding: utf-8 -*-
import os
from typing import Optional, Tuple, Dict, List

import streamlit as st
import pandas as pd

from utils_extraction import (
    detect_country_from_filename,
    extract_country_from_text,
    build_country_vocab_from_files,
    extract_year_from_texts,
    map_country_to_unicef_region,
    safe_sentence_split,
)

st.set_page_config(page_title="UNICEF Country → Region Mapper (Filename-First)", layout="wide")
st.title("UNICEF Country → Region Mapper")
st.caption("Country detection order: filename → cover (first N sentences) → full text. Region mapping is deterministic (UNICEF map).")

# ------------- Helpers -------------
def pick_default(cols: List[str], key_sub: str) -> Optional[str]:
    key_sub = key_sub.lower()
    for c in cols:
        if key_sub in c.lower():
            return c
    return cols[0] if cols else None

def safe_read_csv(upload) -> Optional[pd.DataFrame]:
    """Read CSV robustly; never hard-crash the UI."""
    try_order = [
        dict(encoding="utf-8"),
        dict(encoding="utf-8-sig"),
        dict(encoding="latin-1"),
        dict(encoding_errors="replace"),
    ]
    for kw in try_order:
        try:
            return pd.read_csv(upload, **kw)
        except Exception:
            upload.seek(0)
            continue
    return None

# ------------- Sidebar I/O -------------
st.sidebar.header("1) Data Source")
use_demo = st.sidebar.checkbox("Use demo sample (no upload needed)", value=True)

df: Optional[pd.DataFrame] = None
if use_demo:
    df = pd.DataFrame({
        "filename": [
            "Algeria_MENAR.pdf",
            "Afghanistan_SAR.pdf",
            "Eswatini_ESAR.pdf",
            "Cabo_Verde_WCAR.pdf",
            "State_of_Palestine-2023-COAR.pdf",
            "Viet_Nam_EAPR.pdf",
            "United-Republic-of-Tanzania-2021-COAR.pdf",
        ],
        "full_text": [
            "This report covers UNICEF Algeria country programme. The Government of Algeria...",
            "UNICEF Afghanistan report for 2025. Kabul and provinces...",
            "Kingdom of Eswatini annual report...",
            "Government of Cabo Verde programme overview...",
            "The State of Palestine COAR 2023 presents...",
            "The Socialist Republic of Viet Nam annual report...",
            "The United Republic of Tanzania COAR 2021 focuses on...",
        ],
    })
else:
    upload = st.sidebar.file_uploader(
        "Upload a CSV (comma-separated).",
        type=["csv"],
        accept_multiple_files=False
    )
    if upload is not None:
        df = safe_read_csv(upload)
        if df is None:
            st.error("Could not read the CSV (tried multiple encodings). Please export as standard comma-separated UTF-8.")
    else:
        st.info("☝️ Upload a CSV or switch on Demo mode.")
        df = None

if df is None or df.empty:
    st.stop()

st.write("### Preview of input")
st.dataframe(df.head(12), use_container_width=True)

# ------------- Column mapping -------------
st.sidebar.header("2) Column Mapping")

all_cols = list(df.columns)
default_file = pick_default(all_cols, "file")
default_text = pick_default(all_cols, "text")

col_filename = st.sidebar.selectbox(
    "Filename column",
    options=all_cols,
    index=all_cols.index(default_file) if default_file in all_cols else 0,
)

col_text = st.sidebar.selectbox(
    "Full text column (or any text column)",
    options=all_cols,
    index=all_cols.index(default_text) if default_text in all_cols else 0,
)

optional_cols = ["<None>"] + all_cols
col_country_existing = st.sidebar.selectbox("Existing country col (optional)", optional_cols, index=0)
col_region_existing  = st.sidebar.selectbox("Existing region col (optional)",  optional_cols, index=0)
col_year_existing    = st.sidebar.selectbox("Existing year col (optional)",    optional_cols, index=0)

# ------------- Options -------------
st.sidebar.header("3) Extraction Options")
cover_sentences = st.sidebar.number_input("Cover scope: first N sentences", min_value=1, max_value=200, value=20)
allow_fuzzy     = st.sidebar.checkbox("Allow fuzzy country match in cover/full (not filename)", value=True)
min_fuzzy_score = st.sidebar.slider("Fuzzy threshold (0–100)", min_value=0, max_value=100, value=88)

# ------------- Diagnostics -------------
with st.expander("Diagnostics"):
    st.write("**Selected columns**")
    st.json({
        "filename_column": col_filename,
        "text_column": col_text,
        "existing_country_column": None if col_country_existing == "<None>" else col_country_existing,
        "existing_region_column": None if col_region_existing == "<None>" else col_region_existing,
        "existing_year_column": None if col_year_existing == "<None>" else col_year_existing,
    })
    st.write("**Options**")
    st.json({
        "cover_sentences": int(cover_sentences),
        "allow_fuzzy": bool(allow_fuzzy),
        "min_fuzzy_score": int(min_fuzzy_score),
    })

# sanity checks (no hard stop; we surface warnings instead)
if col_filename == col_text:
    st.warning("Filename and Text columns are the same. That’s okay if the text is inside the filename column, but double-check this.")

# ------------- Build vocab for cover/full -------------
country_vocab, alias_map = build_country_vocab_from_files(
    df=df,
    col_filename=col_filename,
    extra_files=None
)

def detect_country(filename: str, full_text: str) -> Tuple[Optional[str], str, int]:
    # 1) Filename (strict, canonical; space-insensitive)
    c1 = detect_country_from_filename(filename or "")
    if c1:
        return c1, "filename", 100

    # 2) Cover (first N sentences)
    sents = safe_sentence_split(full_text or "")
    cover_text = " ".join(sents[:int(cover_sentences)]) if sents else ""
    c2, sc2 = extract_country_from_text(
        cover_text,
        vocab=country_vocab,
        alias_map=alias_map,
        allow_fuzzy=bool(allow_fuzzy),
        min_score=int(min_fuzzy_score),
    )
    if c2:
        return c2, "cover", sc2

    # 3) Whole document
    c3, sc3 = extract_country_from_text(
        full_text or "",
        vocab=country_vocab,
        alias_map=alias_map,
        allow_fuzzy=bool(allow_fuzzy),
        min_score=int(min_fuzzy_score),
    )
    if c3:
        return c3, "full_text", sc3

    return None, "none", 0

# ------------- Action -------------
run = st.button("▶️ Run mapping", type="primary")
if not run:
    st.stop()

# ------------- Normalize -------------
progress = st.empty()
errors: List[str] = []

work = df.copy()
try:
    work[col_filename] = work[col_filename].astype(str)
except Exception as e:
    errors.append(f"Filename column '{col_filename}' cannot be converted to str: {e}")

try:
    work[col_text] = work[col_text].astype(str)
except Exception as e:
    errors.append(f"Text column '{col_text}' cannot be converted to str: {e}")

detected_rows: List[Dict] = []

if not errors:
    for i, row in work.iterrows():
        if i % 50 == 0:
            progress.info(f"Processing row {i+1}/{len(work)} …")

        fname = row.get(col_filename, "") or ""
        ftxt  = row.get(col_text, "") or ""

        # Country detection (filename → cover → full)
        try:
            country, source, score = detect_country(fname, ftxt)
        except Exception as e:
            errors.append(f"Row {i}: country detect error: {e}")
            country, source, score = None, "error", 0

        # Year (prefer existing if non-empty)
        existing_year = row.get(col_year_existing) if col_year_existing != "<None>" else None
        year = existing_year
        try:
            if year is None or str(year).strip() in ("", "nan", "NaN"):
                year = extract_year_from_texts([fname, ftxt])
        except Exception as e:
            errors.append(f"Row {i}: year extract error: {e}")
            year = None

        # Existing country preference if present
        existing_country = row.get(col_country_existing) if col_country_existing != "<None>" else None
        final_country = existing_country if (isinstance(existing_country, str) and existing_country.strip()) else country

        # Deterministic UNICEF region mapping (no HQ unless truly global)
        existing_region = row.get(col_region_existing) if col_region_existing != "<None>" else None
        try:
            region, region_source = map_country_to_unicef_region(
                final_country,
                lookup={},                    # deterministic mapping inside the function
                existing_region=existing_region
            )
        except Exception as e:
            errors.append(f"Row {i}: region map error: {e}")
            region, region_source = None, "error"

        detected_rows.append({
            "filename": fname,
            "detected_country": final_country if isinstance(final_country, str) else None,
            "country_source": "existing" if (isinstance(existing_country, str) and existing_country.strip()) else source,
            "country_confidence": (100 if source == "filename" else score),
            "detected_year": year,
            "region_mapped": region,
            "region_source": region_source
        })

progress.empty()

out = pd.DataFrame(detected_rows)

st.write("### Detected Country / Year / Region (normalized block)")
st.dataframe(out.head(50), use_container_width=True)

# ✅ Avoid duplicate column names by prefixing overlaps from the normalized block
overlaps = set(work.columns) & set(out.columns)
out_renamed = out.rename(columns={c: f"norm_{c}" for c in overlaps})

st.write("### Normalized block (prefixed overlaps)")
st.dataframe(out_renamed.head(50), use_container_width=True)

# Safe horizontal concat: original df + normalized block (prefixed overlaps)
merged = pd.concat([work.reset_index(drop=True), out_renamed.reset_index(drop=True)], axis=1)

st.write("### Merged Output (no duplicate columns)")
st.dataframe(merged.head(50), use_container_width=True)

# Download
csv_bytes = merged.to_csv(index=False).encode("utf-8")
st.download_button(
    "⬇️ Download normalized CSV",
    data=csv_bytes,
    file_name="normalized_country_region_year.csv",
    mime="text/csv",
)

if errors:
    with st.expander("Warnings / Errors"):
        st.write("Some rows raised warnings during processing; review below.")
        st.code("\n".join(errors))

st.success(
    "Done. Country is filename-first; region is deterministic from UNICEF mapping. "
    "Duplicate columns avoided by prefixing overlaps with 'norm_'."
)
