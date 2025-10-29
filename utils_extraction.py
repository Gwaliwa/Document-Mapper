# -*- coding: utf-8 -*-
import re, string
from typing import List, Dict, Tuple, Optional
from collections import Counter
from difflib import get_close_matches
import pandas as pd

# Canonical UNICEF country names (modern)
UNICEF_OFFICIAL_COUNTRY = [
    # ESAR
    "Angola","Botswana","Burundi","Comoros","Eritrea","Eswatini","Ethiopia","Kenya",
    "Lesotho","Madagascar","Malawi","Mauritius","Mozambique","Namibia","Rwanda",
    "Somalia","South Africa","South Sudan","Uganda","United Republic of Tanzania",
    "Zambia","Zimbabwe",
    # WCAR
    "Benin","Burkina Faso","Cabo Verde","Cameroon","Central African Republic","Chad",
    "Congo","Côte d’Ivoire","Democratic Republic of the Congo","Equatorial Guinea",
    "Gabon","Gambia","Ghana","Guinea","Guinea-Bissau","Liberia","Mali","Mauritania",
    "Niger","Nigeria","Sao Tome and Principe","Senegal","Sierra Leone","Togo",
    # MENAR
    "Algeria","Bahrain","Djibouti","Egypt","Iran","Iraq","Jordan","Kuwait","Lebanon",
    "Libya","Morocco","Oman","Qatar","Saudi Arabia","State of Palestine","Sudan",
    "Syria","Tunisia","United Arab Emirates","Yemen",
    # ROSA
    "Afghanistan","Bangladesh","Bhutan","India","Maldives","Nepal","Pakistan","Sri Lanka",
    # EAPRO
    "Cambodia","China","DPR Korea","Indonesia","Lao PDR","Malaysia","Mongolia","Myanmar",
    "Papua New Guinea","Philippines","Thailand","Timor-Leste","Viet Nam","Pacific Islands","Micronesia",
    # ECARO
    "Albania","Armenia","Azerbaijan","Belarus","Bosnia and Herzegovina","Bulgaria","Croatia",
    "Georgia","Kazakhstan","Kyrgyzstan","Moldova","Montenegro","North Macedonia","Romania",
    "Serbia","Tajikistan","Türkiye","Turkmenistan","Ukraine","Uzbekistan","Russian Federation",
    # LACRO
    "Argentina","Bolivia","Brazil","Chile","Colombia","Costa Rica","Cuba","Dominican Republic",
    "Ecuador","El Salvador","Guatemala","Guyana","Haiti","Honduras","Jamaica","Mexico",
    "Nicaragua","Panama","Paraguay","Peru","Uruguay","Venezuela","Eastern Caribbean Area",
    # Global
    "Global"
]

# Aliases → canonical (legacy/common spellings → UNICEF modern names)
ALIASES: Dict[str, str] = {
    "swaziland": "Eswatini",
    "lao peoples democratic republic": "Lao PDR",
    "laos": "Lao PDR",
    "cote divoire": "Côte d’Ivoire",
    "cote d ivoire": "Côte d’Ivoire",
    "ivory coast": "Côte d’Ivoire",
    "viet nam": "Viet Nam",
    "vietnam": "Viet Nam",
    "myanmar": "Myanmar",
    "burma": "Myanmar",
    "timor leste": "Timor-Leste",
    "cape verde": "Cabo Verde",
    "tanzania": "United Republic of Tanzania",
    "united republic of tanzania": "United Republic of Tanzania",
    "russia": "Russian Federation",
    "micronesia": "Micronesia",
    "drc": "Democratic Republic of the Congo",
    "dr congo": "Democratic Republic of the Congo",
    "congo kinshasa": "Democratic Republic of the Congo",
    "congo brazzaville": "Congo",
    "state of palestine": "State of Palestine",
    "syrian arab republic": "Syria",
}

# Deterministic mapping: Country → UNICEF Region
UNICEF_REGION_MAP: Dict[str, str] = {
    # ESAR
    "Angola":"Eastern and Southern Africa","Botswana":"Eastern and Southern Africa",
    "Burundi":"Eastern and Southern Africa","Comoros":"Eastern and Southern Africa",
    "Eritrea":"Eastern and Southern Africa","Eswatini":"Eastern and Southern Africa",
    "Ethiopia":"Eastern and Southern Africa","Kenya":"Eastern and Southern Africa",
    "Lesotho":"Eastern and Southern Africa","Madagascar":"Eastern and Southern Africa",
    "Malawi":"Eastern and Southern Africa","Mauritius":"Eastern and Southern Africa",
    "Mozambique":"Eastern and Southern Africa","Namibia":"Eastern and Southern Africa",
    "Rwanda":"Eastern and Southern Africa","Somalia":"Eastern and Southern Africa",
    "South Africa":"Eastern and Southern Africa","South Sudan":"Eastern and Southern Africa",
    "Uganda":"Eastern and Southern Africa","United Republic of Tanzania":"Eastern and Southern Africa",
    "Zambia":"Eastern and Southern Africa","Zimbabwe":"Eastern and Southern Africa",
    # WCAR
    "Benin":"West and Central Africa","Burkina Faso":"West and Central Africa",
    "Cabo Verde":"West and Central Africa","Cameroon":"West and Central Africa",
    "Central African Republic":"West and Central Africa","Chad":"West and Central Africa",
    "Congo":"West and Central Africa","Côte d’Ivoire":"West and Central Africa",
    "Democratic Republic of the Congo":"West and Central Africa","Equatorial Guinea":"West and Central Africa",
    "Gabon":"West and Central Africa","Gambia":"West and Central Africa",
    "Ghana":"West and Central Africa","Guinea":"West and Central Africa",
    "Guinea-Bissau":"West and Central Africa","Liberia":"West and Central Africa",
    "Mali":"West and Central Africa","Mauritania":"West and Central Africa",
    "Niger":"West and Central Africa","Nigeria":"West and Central Africa",
    "Sao Tome and Principe":"West and Central Africa","Senegal":"West and Central Africa",
    "Sierra Leone":"West and Central Africa","Togo":"West and Central Africa",
    # MENAR
    "Algeria":"Middle East and North Africa","Bahrain":"Middle East and North Africa",
    "Djibouti":"Middle East and North Africa","Egypt":"Middle East and North Africa",
    "Iran":"Middle East and North Africa","Iraq":"Middle East and North Africa",
    "Jordan":"Middle East and North Africa","Kuwait":"Middle East and North Africa",
    "Lebanon":"Middle East and North Africa","Libya":"Middle East and North Africa",
    "Morocco":"Middle East and North Africa","Oman":"Middle East and North Africa",
    "Qatar":"Middle East and North Africa","Saudi Arabia":"Middle East and North Africa",
    "State of Palestine":"Middle East and North Africa","Sudan":"Middle East and North Africa",
    "Syria":"Middle East and North Africa","Tunisia":"Middle East and North Africa",
    "United Arab Emirates":"Middle East and North Africa","Yemen":"Middle East and North Africa",
    # ROSA
    "Afghanistan":"South Asia","Bangladesh":"South Asia",
    "Bhutan":"South Asia","India":"South Asia",
    "Maldives":"South Asia","Nepal":"South Asia",
    "Pakistan":"South Asia","Sri Lanka":"South Asia",
    # EAPRO
    "Cambodia":"East Asia and the Pacific","China":"East Asia and the Pacific",
    "DPR Korea":"East Asia and the Pacific","Indonesia":"East Asia and the Pacific",
    "Lao PDR":"East Asia and the Pacific","Malaysia":"East Asia and the Pacific",
    "Mongolia":"East Asia and the Pacific","Myanmar":"East Asia and the Pacific",
    "Papua New Guinea":"East Asia and the Pacific","Philippines":"East Asia and the Pacific",
    "Thailand":"East Asia and the Pacific","Timor-Leste":"East Asia and the Pacific",
    "Viet Nam":"East Asia and the Pacific","Pacific Islands":"East Asia and the Pacific",
    "Micronesia":"East Asia and the Pacific",
    # ECARO
    "Albania":"Europe and Central Asia","Armenia":"Europe and Central Asia",
    "Azerbaijan":"Europe and Central Asia","Belarus":"Europe and Central Asia",
    "Bosnia and Herzegovina":"Europe and Central Asia","Bulgaria":"Europe and Central Asia",
    "Croatia":"Europe and Central Asia","Georgia":"Europe and Central Asia",
    "Kazakhstan":"Europe and Central Asia","Kyrgyzstan":"Europe and Central Asia",
    "Moldova":"Europe and Central Asia","Montenegro":"Europe and Central Asia",
    "North Macedonia":"Europe and Central Asia","Romania":"Europe and Central Asia",
    "Serbia":"Europe and Central Asia","Tajikistan":"Europe and Central Asia",
    "Türkiye":"Europe and Central Asia","Turkmenistan":"Europe and Central Asia",
    "Ukraine":"Europe and Central Asia","Uzbekistan":"Europe and Central Asia",
    "Russian Federation":"Europe and Central Asia",
    # LACRO
    "Argentina":"Latin America and the Caribbean","Bolivia":"Latin America and the Caribbean",
    "Brazil":"Latin America and the Caribbean","Chile":"Latin America and the Caribbean",
    "Colombia":"Latin America and the Caribbean","Costa Rica":"Latin America and the Caribbean",
    "Cuba":"Latin America and the Caribbean","Dominican Republic":"Latin America and the Caribbean",
    "Ecuador":"Latin America and the Caribbean","El Salvador":"Latin America and the Caribbean",
    "Guatemala":"Latin America and the Caribbean","Guyana":"Latin America and the Caribbean",
    "Haiti":"Latin America and the Caribbean","Honduras":"Latin America and the Caribbean",
    "Jamaica":"Latin America and the Caribbean","Mexico":"Latin America and the Caribbean",
    "Nicaragua":"Latin America and the Caribbean","Panama":"Latin America and the Caribbean",
    "Paraguay":"Latin America and the Caribbean","Peru":"Latin America and the Caribbean",
    "Uruguay":"Latin America and the Caribbean","Venezuela":"Latin America and the Caribbean",
    "Eastern Caribbean Area":"Latin America and the Caribbean",
    # Global
    "Global":"Global/HQ",
}

def normalize(s: str) -> str:
    if not isinstance(s, str):
        return ""
    s = s.lower().strip()
    s = s.translate(str.maketrans("", "", string.punctuation))
    s = re.sub(r"\s+", " ", s)
    return s

def safe_sentence_split(text: str) -> List[str]:
    if not isinstance(text, str):
        return []
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]

def extract_year_from_texts(texts: List[str]) -> Optional[int]:
    years: List[int] = []
    for t in texts:
        if not isinstance(t, str):
            continue
        found = re.findall(r"(19[5-9]\d|20[0-4]\d|2050)", t)  # 1950–2050
        years.extend([int(y) for y in found])
    if not years:
        return None
    counts = Counter(years)
    max_count = max(counts.values())
    cand = [y for y, c in counts.items() if c == max_count]
    return max(cand)

def canonicalize_country(name: str) -> Optional[str]:
    n = normalize(name)
    if not n:
        return None
    if n in ALIASES:
        return ALIASES[n]
    for c in UNICEF_OFFICIAL_COUNTRY:
        if normalize(c) == n:
            return c
    return None

def detect_country_from_filename(filename: str) -> Optional[str]:
    """
    Strict filename-first detector:
      1) whole-word search on normalized text
      2) space-insensitive substring (handles 'State_of_Palestine' → 'stateofpalestine')
    """
    if not isinstance(filename, str):
        return None
    low = normalize(filename)
    low_ns = low.replace(" ", "")
    names = sorted(list(UNICEF_OFFICIAL_COUNTRY) + list(ALIASES.keys()), key=lambda x: -len(x))
    for name in names:
        patt = normalize(name)
        if re.search(rf"(^|[^a-z]){re.escape(patt)}([^a-z]|$)", low) or patt.replace(" ", "") in low_ns:
            can = canonicalize_country(name)
            if can:
                return can
    return None

def build_country_vocab_from_files(df: pd.DataFrame, col_filename: str, extra_files: List[Optional[str]] = None):
    """Lightweight canonical vocab for cover/full detection (not used for filename)."""
    countries: set = set()
    for col in df.columns:
        if col.lower() in ("country","countries","nation"):
            for v in df[col].dropna().astype(str):
                can = canonicalize_country(v) or v
                countries.add(can)
    for path in (extra_files or []):
        try:
            if path and path.endswith(".csv"):
                vdf = pd.read_csv(path)
            elif path:
                vdf = pd.read_excel(path)
            else:
                vdf = None
            if vdf is not None:
                for col in vdf.columns:
                    if col.lower() in ("country","countries","nation"):
                        for v in vdf[col].dropna().astype(str):
                            can = canonicalize_country(v) or v
                            countries.add(can)
        except Exception:
            continue
    vocab = sorted([c for c in countries if isinstance(c, str)])
    alias_map: Dict[str, str] = {}
    return vocab, alias_map

def extract_country_from_text(
    text: str,
    vocab: List[str],
    alias_map: Dict[str, str],
    allow_fuzzy: bool = True,
    min_score: int = 88
) -> Tuple[Optional[str], int]:
    """Cover/full detection: scan canonical + aliases first; then optional fuzzy to canonical names."""
    if not isinstance(text, str) or not text:
        return None, 0
    low = normalize(text)

    # Exact scan first (canonical + aliases)
    names = sorted(list(UNICEF_OFFICIAL_COUNTRY) + list(ALIASES.keys()), key=lambda x: -len(x))
    for name in names:
        patt = normalize(name)
        if re.search(rf"(^|[^a-z]){re.escape(patt)}([^a-z]|$)", low):
            can = canonicalize_country(name)
            if can:
                return can, 100

    if not allow_fuzzy:
        return None, 0

    # Fuzzy on canonical names only
    tokens = [t for t in re.split(r"\W+", low) if len(t) >= 4]
    grams = set(tokens + [" ".join(tokens[i:i+2]) for i in range(len(tokens)-1)])
    canon_names = UNICEF_OFFICIAL_COUNTRY + list(set(ALIASES.values()))
    for cand in grams:
        hits = get_close_matches(cand, canon_names, n=1, cutoff=min_score/100.0)
        if hits:
            return hits[0], 95
    return None, 0

def build_region_lookup_from_verified(paths: List[Optional[str]]) -> Dict[str, str]:
    """Optional: learn extra country→region pairs from verified files (not required with deterministic mapping)."""
    lookup: Dict[str, str] = {}
    for p in (paths or []):
        try:
            if p and p.endswith(".csv"):
                vdf = pd.read_csv(p)
            elif p:
                vdf = pd.read_excel(p)
            else:
                vdf = None
            if vdf is None:
                continue
            country_col, region_col = None, None
            for c in vdf.columns:
                cl = c.lower()
                if cl in ("country","countries","nation") and country_col is None:
                    country_col = c
                if cl in ("region","unicef region","unicef_region") and region_col is None:
                    region_col = c
            if country_col and region_col:
                for cc, rr in zip(vdf[country_col], vdf[region_col]):
                    if isinstance(cc, str) and isinstance(rr, str):
                        can = canonicalize_country(cc) or cc
                        lookup[can] = rr.strip()
        except Exception:
            continue
    return lookup

def map_country_to_unicef_region(
    country: Optional[str],
    lookup: Dict[str, str],
    existing_region: Optional[str] = None
) -> Tuple[Optional[str], str]:
    """
    Deterministic mapping:
      - If existing_region is provided AND non-empty, keep it.
      - Else, canonicalize country and map via UNICEF_REGION_MAP (authoritative).
      - Else, fallback to learned lookup.
      - No HQ fallback unless the country is literally "Global".
    """
    if isinstance(existing_region, str):
        er = existing_region.strip()
        if er:
            return er, "existing"

    if isinstance(country, str) and country.strip():
        can = canonicalize_country(country) or country
        if can in UNICEF_REGION_MAP:
            return UNICEF_REGION_MAP[can], "deterministic"
        if can in lookup:
            return lookup[can], "lookup"

    return None, "none"
