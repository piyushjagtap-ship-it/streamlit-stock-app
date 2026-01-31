import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text

# ---------------------------------------------------------------------
# 🔗 DATABASE CONNECTION
# ---------------------------------------------------------------------
DB_USER = "root"
DB_PASS = "root"
DB_NAME = "supply_chain"
DB_HOST = "127.0.0.1"
DB_PORT = 3306

engine = create_engine(
    f"mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}",
    pool_pre_ping=True
)

st.title("Supply Chain Data Uploader")
st.write("Upload CSV files → Clean → Remove Duplicates → Insert into MySQL safely.")

# ---------------------------------------------------------------------
# 🔧 DATETIME CLEANING
# ---------------------------------------------------------------------

def fix_datetime_columns(df, datetime_cols):
    for col in datetime_cols:
        if col in df.columns:

            df[col] = df[col].astype(str)

            df[col] = df[col].replace(
                ["nan", "NaN", "None", "none", "", " ", "NULL", "null"],
                None
            )

            def convert(x):
                if x is None:
                    return None
                x = x.strip()
                if x == "":
                    return None
                if "T" in x:
                    x = x.replace("T", " ").replace("Z", "")
                if len(x) >= 19:
                    return x[:19]
                return None

            df[col] = df[col].apply(convert)

    return df


# ---------------------------------------------------------------------
# 🔁 DUPLICATE REMOVAL (Option A — Full Row Match except ignored columns)
# ---------------------------------------------------------------------

IGNORED_COLUMNS = [
    "manufacturer_name",
    "entity_vendor_legal_name",
    "vendor_name"
]

DATETIME_COLS = [
    "order_date",
    "appointment_date",
    "expiry_date"
]

def normalize_for_compare(df):
    """Convert all important columns to comparable string versions."""
    df_norm = df.copy()

    for col in df_norm.columns:
        if col in DATETIME_COLS:
            df_norm[col] = df_norm[col].fillna("").astype(str)
        elif col not in IGNORED_COLUMNS:
            df_norm[col] = df_norm[col].fillna("").astype(str)

    return df_norm


def remove_bulk_po_duplicates(df):
    """Strict full-row duplicate detection but ignoring few columns."""

    comparison_columns = [
        c for c in df.columns if c not in IGNORED_COLUMNS
    ]

    with engine.connect() as conn:
        existing = pd.read_sql(
            f"SELECT {', '.join(comparison_columns)} FROM bulk_po",
            conn,
            dtype=str
        )

    existing_norm = normalize_for_compare(existing)
    df_norm = normalize_for_compare(df[comparison_columns])

    merged = df_norm.merge(
        existing_norm,
        on=comparison_columns,
        how="left",
        indicator=True
    )

    df["_merge"] = merged["_merge"]

    new_rows = df[df["_merge"] == "left_only"].drop(columns=["_merge"])

    return new_rows


# ---------------------------------------------------------------------
# 📦 COLUMN LISTS
# ---------------------------------------------------------------------

bulk_po_columns = [
    "po_number", "facility_name", "manufacturer_name",
    "entity_vendor_legal_name", "vendor_name",
    "order_date", "appointment_date", "expiry_date",
    "po_state", "item_id", "name", "uom_text", "upc",
    "units_ordered", "remaining_quantity", "landing_rate",
    "cost_price", "margin_percentage", "cess_value",
    "sgst_value", "igst_value", "cgst_value", "tax_value",
    "total_amount", "mrp"
]

# (SR & STOCK will be fixed later)
sr_data_columns = []
stock_on_hand_columns = []


# ---------------------------------------------------------------------
# 📤 BULK PO UPLOAD
# ---------------------------------------------------------------------

st.header("Bulk PO Upload")
bulk_po_file = st.file_uploader("Upload Bulk PO CSV", type=["csv"], key="bulk_po")

if bulk_po_file:
    df = pd.read_csv(bulk_po_file, header=None, dtype=str)
    df.columns = bulk_po_columns

    df = fix_datetime_columns(df, DATETIME_COLS)

    df_new = remove_bulk_po_duplicates(df)

    if not df_new.empty:
        df_new.to_sql("bulk_po", engine, if_exists="append", index=False, method="multi")
        st.success(f"Inserted {len(df_new)} new rows into bulk_po.")
    else:
        st.info("No new rows — all data already exists.")


# Done
