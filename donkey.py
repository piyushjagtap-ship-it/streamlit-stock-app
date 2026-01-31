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
    f"mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

st.title("Supply Chain Data Uploader")
st.write("Upload cleaned CSV files and insert into Cloud SQL without datatype loss.")

# ---------------------------------------------------------------------
# 🔁 DUPLICATE CHECKING FUNCTIONS
# ---------------------------------------------------------------------

def remove_true_duplicates(df, table, columns):
    """Remove rows that already exist but keep NULL values intact."""
    datetime_cols = ["order_date", "appointment_date", "expiry_date"]

    with engine.connect() as conn:
        existing = pd.read_sql(
            f"SELECT {', '.join(columns)} FROM {table}",
            conn,
            dtype=str
        )

    # Convert NON-datetime columns to string safely
    for col in columns:
        if col not in datetime_cols:
            df[col] = df[col].astype(str)
            existing[col] = existing[col].astype(str)

    # Anti-join
    merged = df.merge(existing, on=columns, how="left", indicator=True)
    new_rows = merged[merged["_merge"] == "left_only"].drop("_merge", axis=1)

    return new_rows


def fix_datetime_columns(df, datetime_cols):
    for col in datetime_cols:
        if col in df.columns:

            # force everything into string for inspection
            df[col] = df[col].astype(str)

            # 1️⃣ replace known invalid values with actual None
            df[col] = df[col].replace(
                ["nan", "NaN", "None", "none", "NULL", "null", "", " "],
                None
            )

            # 2️⃣ convert valid ISO datetime → MySQL format
            def convert(x):
                if x is None:
                    return None
                if "T" in x:   # ISO format
                    x = x.replace("T", " ").replace("Z", "")
                if len(x) >= 19:
                    return x[:19]   # safe format yyyy-mm-dd HH:MM:SS
                return None   # invalid → NULL

            df[col] = df[col].apply(convert)

            # 3️⃣ ensure empty strings never remain
            df[col] = df[col].apply(lambda x: None if x in ["", " "] else x)

    return df

BULK_PO_PRIMARY_KEYS = ["po_number", "item_id", "upc"]

def remove_bulk_po_duplicates(df):
    with engine.connect() as conn:
        existing = pd.read_sql(
            f"SELECT {', '.join(BULK_PO_PRIMARY_KEYS)} FROM bulk_po",
            conn,
            dtype=str
        )

    # Convert both sides to string for safe matching
    df_keys = df[BULK_PO_PRIMARY_KEYS].astype(str)
    existing_keys = existing[BULK_PO_PRIMARY_KEYS].astype(str)

    # Anti-join: only new (unique) rows
    merged = df_keys.merge(
        existing_keys,
        on=BULK_PO_PRIMARY_KEYS,
        how="left",
        indicator=True
    )

    df["_merge"] = merged["_merge"]
    new_rows = df[df["_merge"] == "left_only"].drop(columns=["_merge"])

    return new_rows



    


def stock_on_hand_date_exists(date_val):
    """Check if stock_on_hand already contains a specific date."""
    with engine.connect() as conn:
        result = conn.execute(
            text("SELECT COUNT(*) FROM stock_on_hand WHERE time_of_soh = :date"),
            {"date": date_val}
        )
        return result.scalar() > 0


# ---------------------------------------------------------------------
# 📦 COLUMN LISTS
# ---------------------------------------------------------------------

bulk_po_columns = [
    "po_number", "facility_name", "manufacturer_name", "entity_vendor_legal_name", "vendor_name",
    "order_date", "appointment_date", "expiry_date", "po_state", "item_id", "name", "uom_text", "upc",
    "units_ordered", "remaining_quantity", "landing_rate", "cost_price", "margin_percentage",
    "cess_value", "sgst_value", "igst_value", "cgst_value", "tax_value", "total_amount", "mrp"
]

sr_data_columns = [
    "Brand_Description", "Bill_To", "REGION", "ASM_SSE", "ASM_TERR_CODE", "NAME_OF_THE_EMPLOYEE",
    "SO_TERR_CODE", "CATEGORY", "Billing_Number", "Document_Type", "Document_Type_Description",
    "Billing_Date", "GST_Invoice_No", "Customer_Reference", "Customer_PO_Date", "Bill_To_Code",
    "Bill_To_Name", "Bill_To_Street", "Bill_To_City", "Bill_To_State", "GST_No", "Payer", "Payer_Name",
    "Shipment_No", "Truck_Type", "Truck_No", "Lorry_Receipt_No", "Transporter", "Delivery_No",
    "Sales_Order_No", "Plant", "Plant_Name", "Plant_City", "Plant_GST", "Plant_State", "Item",
    "Material", "Material_Description", "HSN", "Quantity", "UoM", "Quantity_in_CAR",
    "Quantity_in_MAT", "Net_Amount", "IGST_Amount", "CGST_Amount", "SGST_Amount", "CESS_Amount",
    "Discount", "GST_Discount", "Gross_Amount", "Distribution_Channel_Code",
    "Distribution_Channel_Name", "Total_Invoice_Value", "Customer_Group",
    "Customer_Group_Description", "Customer_Group_1", "Customer_Group_1_Description", "TCS_Rate",
    "TCS_Value", "Sales_Group", "Sales_Group_Description", "Sales_Office",
    "Sales_Office_Description", "Product_Hierarchy", "Prod_Hierarchy_Description", "Brand",
    "Brand_Desc", "Material_Group", "Material_Group_Description", "Material_Group_1_Description",
    "Material_Group_2_Description", "Material_Group_3_Description", "Material_Group_4_Description",
    "Material_Group_5_Description", "Batch_No", "MFG_Date", "Expiry_Date", "Internal_Doc_No",
    "Item_Serial_No", "Invoice_No", "Original_Inv_Date", "Risk_Category", "Risk_Category_Desc",
    "IRN_Number", "IRN_Timestamp"
]

stock_on_hand_columns = [
    "material_code", "material_description", "brand", "sku", "flavor", "plant", "plant_name",
    "material_type", "material_group", "storage_location", "storage_description", "batch",
    "date_of_manufacture", "sled_bbd", "last_goods_receipt", "sit", "stock_quantity", "unit",
    "alt_unit_qty", "alt_unit_of_measure", "expiry_stock", "expiry_stock_auom", "stock_value",
    "currency", "commodity", "division", "sub_vertical", "old_material_no", "qty_0_30",
    "value_0_30", "qty_31_60", "value_31_60", "qty_61_180", "value_61_180", "qty_181_365",
    "value_181_365", "qty_365_plus", "value_365_plus", "time_of_soh"
]


# ---------------------------------------------------------------------
# 📤 BULK PO UPLOAD
# ---------------------------------------------------------------------

st.header("Bulk PO Upload")
bulk_po_file = st.file_uploader("Upload Bulk PO CSV", type=["csv"], key="bulk_po")

if bulk_po_file:
    df = pd.read_csv(bulk_po_file, header=None, dtype=str)
    df.columns = bulk_po_columns

    # ❌ REMOVE df.astype(str)

    df = fix_datetime_columns(df, ["order_date", "appointment_date", "expiry_date"])

    df = remove_bulk_po_duplicates(df)


    if not df.empty:
        df.to_sql("bulk_po", engine, if_exists="append", index=False, method="multi")
        st.success("Bulk PO uploaded successfully!")
    else:
        st.info("All rows already exist — no new data inserted.")




# ---------------------------------------------------------------------
# 📤 SR DATA UPLOAD
# ---------------------------------------------------------------------

st.header("SR Data Upload")
sr_file = st.file_uploader("Upload SR Data CSV", type=["csv"], key="sr_data")

if sr_file:
    df = pd.read_csv(sr_file, header=None, dtype=str)
    df.columns = sr_data_columns

    df = df.astype(str)

    df = remove_true_duplicates(df, "sr_data", sr_data_columns)

    if not df.empty:
        df.to_sql("sr_data", engine, if_exists="append", index=False, method="multi")
        st.success("SR Data uploaded successfully!")
    else:
        st.info("No new SR Data — all rows are duplicates.")


# ---------------------------------------------------------------------
# 📤 STOCK ON HAND UPLOAD
# ---------------------------------------------------------------------

st.header("Stock On Hand Upload")
stock_file = st.file_uploader("Upload Stock On Hand CSV", type=["csv"], key="stock_on_hand")

if stock_file:
    df = pd.read_csv(stock_file, header=None, dtype=str)
    df.columns = stock_on_hand_columns

    df = df.astype(str)

    date_val = df["time_of_soh"].iloc[0]

    if stock_on_hand_date_exists(date_val):
        st.error(f"Stock On Hand with date {date_val} already exists.")
    else:
        df.to_sql("stock_on_hand", engine, if_exists="append", index=False, method="multi")
        st.success("Stock On Hand uploaded successfully!")
