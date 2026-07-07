"""
data_tools.py — Shared data-loading and query-execution helpers
for the QBR Copilot ADK project.

Functions
---------
load_data(filepath)   Load a CSV into a cleaned DataFrame.
run_query(df, query)  Execute a controlled pandas query/aggregation.
"""

from __future__ import annotations

import re
import logging
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

def infer_schema(df: pd.DataFrame) -> dict:
    """Infer schema from a pandas DataFrame dynamically."""
    schema = {
        "date_col": None,
        "numeric_metrics": [],
        "categorical_dims": [],
        "excluded_high_cardinality": []
    }
    
    # 1. Detect date_col
    date_cols = df.select_dtypes(include=['datetime', 'datetimetz']).columns.tolist()
    if date_cols:
        schema["date_col"] = date_cols[0]
    else:
        # Fall back to name matching
        date_candidates = ['date', 'quarter', 'period', 'month', 'timestamp', 'time', 'year']
        for col in df.columns:
            if any(candidate in col.lower() for candidate in date_candidates):
                schema["date_col"] = col
                break
                
    # 2. Detect numeric_metrics
    # Exclude anything that looks like an ID
    num_cols = df.select_dtypes(include=['number']).columns.tolist()
    for col in num_cols:
        if 'id' in col.lower():
            continue
        # Check if monotonically unique (like an index)
        if df[col].is_unique:
            continue
        schema["numeric_metrics"].append(col)
        
    # 3. Detect categorical_dims
    # We will look at all columns that aren't the date_col and aren't in numeric_metrics
    obj_cols = [c for c in df.columns if c != schema["date_col"] and c not in schema["numeric_metrics"]]
    for col in obj_cols:
        nunique = df[col].nunique()
        if 2 <= nunique <= 50:
            schema["categorical_dims"].append(col)
        elif nunique > 50:
            schema["excluded_high_cardinality"].append(col)
            
    return schema

# Global schema cache
SCHEMA: dict = {}

# ---------------------------------------------------------------------------
# Allowlists for safe query execution
# ---------------------------------------------------------------------------
_ALLOWED_AGG_FUNCS = frozenset({
    "sum", "mean", "median", "min", "max", "count", "std", "var",
    "first", "last", "nunique", "size",
})

_ALLOWED_QUERY_COLUMNS: set[str] | None = None  # populated lazily from df


# ---------------------------------------------------------------------------
# 1. load_data
# ---------------------------------------------------------------------------
def load_data(filepath: str) -> pd.DataFrame:
    """Load a CSV file, parse dates, and apply basic dtype cleanup.

    Parameters
    ----------
    filepath : str
        Path to the CSV file (absolute or relative to cwd).

    Returns
    -------
    pd.DataFrame
        Cleaned DataFrame ready for querying.

    Raises
    ------
    FileNotFoundError
        If *filepath* does not point to an existing file.
    ValueError
        If the file is empty or cannot be parsed.
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path.resolve()}")

    logger.info("Loading dataset from %s", path.resolve())

    # --- Read CSV --------------------------------------------------------
    df = pd.read_csv(path)

    if df.empty:
        raise ValueError(f"Dataset is empty: {path.resolve()}")

    # --- Infer initial schema to find date column ---
    temp_schema = infer_schema(df)
    
    # --- Parse date columns ----------------------------------------------
    if temp_schema["date_col"] and temp_schema["date_col"] in df.columns:
        df[temp_schema["date_col"]] = pd.to_datetime(df[temp_schema["date_col"]], errors="coerce")
        if df[temp_schema["date_col"]].dt.tz is not None:
            df[temp_schema["date_col"]] = df[temp_schema["date_col"]].dt.tz_localize(None)
        nat_count = df[temp_schema["date_col"]].isna().sum()
        if nat_count > 0:
            logger.warning(
                "Column '%s': %d values could not be parsed as dates",
                temp_schema["date_col"],
                nat_count,
            )

    # --- Re-infer schema now that dates are parsed ---
    final_schema = infer_schema(df)

    # --- Coerce numeric columns ------------------------------------------
    for col in final_schema["numeric_metrics"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # --- Normalise categorical columns (strip whitespace, lowercase) -----
    for col in final_schema["categorical_dims"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.title()

    # --- Sort by date for time-series friendliness -----------------------
    if final_schema["date_col"] and final_schema["date_col"] in df.columns:
        df = df.sort_values(final_schema["date_col"]).reset_index(drop=True)

    # Update global schema
    global SCHEMA
    SCHEMA.clear()
    SCHEMA.update(final_schema)

    logger.info("Loaded %d rows × %d columns. Inferred Schema: %s", df.shape[0], df.shape[1], SCHEMA)
    return df


# ---------------------------------------------------------------------------
# 2. run_query — safe, controlled query execution
# ---------------------------------------------------------------------------

# Regex to detect groupby-agg patterns:
#   groupby(<cols>).<agg_func>()  or  groupby(<cols>).agg({...})
_GROUPBY_RE = re.compile(
    r"^groupby\(\s*(\[.*?\]|'[^']*'|\"[^\"]*\")\s*\)"  # groupby(...)
    r"\."                                                  # .
    r"(\w+)"                                               # agg func name
    r"\((.*)\)$",                                          # (args)
    re.DOTALL,
)

# Regex for simple column selection: [col1, col2, ...]
_SELECT_RE = re.compile(
    r"^\[\s*(['\"][^'\"]+['\"]"          # first quoted column
    r"(?:\s*,\s*['\"][^'\"]+['\"])*)"    # optional additional columns
    r"\s*\]$",
)


def _validate_columns(df: pd.DataFrame, cols: list[str]) -> None:
    """Raise ValueError if any column name is not present in the DataFrame."""
    bad = [c for c in cols if c not in df.columns]
    if bad:
        raise ValueError(
            f"Unknown column(s): {bad}. Available: {list(df.columns)}"
        )


def _parse_column_list(raw: str) -> list[str]:
    """Parse a Python-style list literal of strings into a plain list."""
    # e.g.  "['region', 'product_category']" -> ["region", "product_category"]
    raw = raw.strip()
    if raw.startswith("["):
        # Use a safe literal eval restricted to lists of strings
        import ast
        parsed = ast.literal_eval(raw)
        if isinstance(parsed, str):
            return [parsed]
        return list(parsed)
    # Single quoted string
    return [raw.strip("'\"")]


def run_query(df: pd.DataFrame, query: str) -> pd.DataFrame:
    """Execute a controlled pandas operation on *df*.

    Supported patterns
    ------------------
    * **Filter expression** — passed to ``df.query()``.
      Example: ``"region == 'North America' and revenue > 100000"``

    * **Column selection** — bracket notation.
      Example: ``"['region', 'revenue']"``

    * **Group-by aggregation** — safe ``groupby().agg()`` style.
      Example: ``"groupby(['region']).sum()"``
      Example: ``"groupby(['region', 'product_category']).mean()"``

    Parameters
    ----------
    df : pd.DataFrame
        The DataFrame to query.
    query : str
        A query expression string (see above).

    Returns
    -------
    pd.DataFrame
        Result of the query.

    Raises
    ------
    ValueError
        If the query contains disallowed operations or references
        unknown columns.
    """
    query = query.strip()
    if not query:
        raise ValueError("Query string is empty.")

    # --- Quick safety check: block obviously dangerous tokens ------------
    _dangerous = {"import ", "__", "exec(", "eval(", "open(", "os.", "sys.",
                   "subprocess", "shutil", "globals(", "locals(", "compile(",
                   "getattr(", "setattr(", "delattr("}
    query_lower = query.lower()
    for token in _dangerous:
        if token in query_lower:
            raise ValueError(f"Query contains disallowed token: '{token}'")

    # --- 1. Try groupby-agg pattern -------------------------------------
    m = _GROUPBY_RE.match(query)
    if m:
        group_cols_raw, agg_func, agg_args = m.group(1), m.group(2), m.group(3)
        group_cols = _parse_column_list(group_cols_raw)
        _validate_columns(df, group_cols)

        if agg_func not in _ALLOWED_AGG_FUNCS:
            raise ValueError(
                f"Aggregation function '{agg_func}' is not allowed. "
                f"Allowed: {sorted(_ALLOWED_AGG_FUNCS)}"
            )

        # Only aggregate numeric columns to avoid pandas warnings
        numeric_df = df.groupby(group_cols, as_index=False)

        if agg_func == "size":
            result = numeric_df.size()
        else:
            # Select only numeric columns for aggregation
            agg_method = getattr(numeric_df, agg_func)
            if agg_func in {"sum", "mean", "median", "var", "std", "min", "max"}:
                result = agg_method(numeric_only=True)
            else:
                result = agg_method()

        logger.info("Groupby query: groupby(%s).%s() -> %d rows",
                     group_cols, agg_func, len(result))
        return result

    # --- 2. Try column selection -----------------------------------------
    if _SELECT_RE.match(query):
        cols = _parse_column_list(query)
        _validate_columns(df, cols)
        return df[cols].copy()

    # --- 3. Fall back to df.query() filter expression --------------------
    try:
        result = df.query(query)
        logger.info("Filter query: '%s' -> %d rows", query, len(result))
        return result
    except Exception as exc:
        raise ValueError(
            f"Could not execute query: {query!r}. Error: {exc}"
        ) from exc


# ---------------------------------------------------------------------------
# __main__ — quick verification
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(name)s | %(message)s",
    )

    # Resolve the CSV path relative to this file
    _DATA_DIR = Path(__file__).resolve().parent.parent / "data"
    _DEFAULT_CSV = _DATA_DIR / "Myntra-Ecommerce__20231001_20231031_sample.csv"
    csv_path = sys.argv[1] if len(sys.argv) > 1 else str(_DEFAULT_CSV)

    print(f"\n{'='*60}")
    print(f"  QBR Copilot — data_tools verification")
    print(f"{'='*60}")
    print(f"  CSV path: {csv_path}\n")

    data = load_data(csv_path)

    print("— .head() —")
    print(data.head().to_string(index=False))

    print(f"\n— .info() —")
    data.info()

    print(f"\n— .describe() —")
    print(data.describe().to_string())

    # Smoke-test run_query
    print(f"\n{'='*60}")
    print("  Smoke-testing run_query()")
    print(f"{'='*60}")

    print("\n1) Filter: region == 'North America' and revenue > 100000")
    result = run_query(data, "region == 'North America' and revenue > 100000")
    print(result.to_string(index=False))

    print("\n2) Groupby: groupby(['region']).sum()")
    result = run_query(data, "groupby(['region']).sum()")
    print(result.to_string(index=False))

    print("\n3) Select: ['region', 'revenue']")
    result = run_query(data, "['region', 'revenue']")
    print(result.head().to_string(index=False))

    print(f"\n{'='*60}")
    print("  [OK] All checks passed")
    print(f"{'='*60}\n")
