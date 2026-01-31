import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text

st.title("Test App")
st.write("If you see this, Streamlit is working!")

# Database connection settings
DB_USER = "root"
DB_PASS = "root"
DB_NAME = "supply_chain"
DB_HOST = "127.0.0.1"
DB_PORT = 3306

engine = create_engine(
    f"mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

def remove_duplicates(df, table, date_col):
    with engine.connect() as conn:
        result = conn.execute(text(f"SELECT MAX({date_col}) FROM {table}"))
        max_date = result.scalar()
    if max_date:
        # Convert DataFrame column to datetime (timezone-naive)
        df[date_col] = pd.to_datetime(df[date_col], errors='coerce').dt.tz_localize(None)
        # Make max_date timezone-naive
        if hasattr(max_date, 'tzinfo') and max_date.tzinfo is not None:
            max_date = max_date.replace(tzinfo=None)
        df = df[df[date_col] > max_date]
    return df


def remove_true_duplicates(df, table, columns):
    with engine.connect() as conn:
        existing = pd.read_sql(f"SELECT {', '.join(columns)} FROM {table}", conn)
    # Ensure all datetime columns are strings in the same format
    datetime_cols = ["order_date", "appointment_date", "expiry_date"]
    for col in datetime_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce').dt.strftime('%Y-%m-%d %H:%M:%S')
        if col in existing.columns:
            existing[col] = pd.to_datetime(existing[col], errors='coerce').dt.strftime('%Y-%m-%d %H:%M:%S')
    # Ensure all id/code columns are string
    id_cols = ["po_number", "item_id", "upc"]
    for col in id_cols:
        if col in df.columns:
            df[col] = df[col].astype(str)
        if col in existing.columns:
            existing[col] = existing[col].astype(str)
    # Merge to find new rows (anti-join)
    merged = df.merge(existing, on=columns, how='left', indicator=True)
    new_rows = merged[merged['_merge'] == 'left_only'].drop('_merge', axis=1)
    return new_rows




def stock_on_hand_date_exists(date_val):
    with engine.connect() as conn:
        result = conn.execute(
            text("SELECT COUNT(*) FROM stock_on_hand WHERE AN = :date"),
            {"date": date_val}
        )
        return result.scalar() > 0

st.title("Supply Chain Data Uploader")

# ...existing code...

# --- Bulk PO Section ---
bulk_po_columns = [
    "po_number", "facility_name", "manufacturer_name", "entity_vendor_legal_name", "vendor_name",
    "order_date", "appointment_date", "expiry_date", "po_state", "item_id", "name", "uom_text", "upc",
    "units_ordered", "remaining_quantity", "landing_rate", "cost_price", "margin_percentage", "cess_value",
    "sgst_value", "igst_value", "cgst_value", "tax_value", "total_amount", "mrp"
]
st.header("Bulk PO Upload")
bulk_po_file = st.file_uploader("Upload Bulk PO CSV", type=["csv"], key="bulk_po")  # <-- Add this line

if bulk_po_file:
    df = pd.read_csv(bulk_po_file, header=None)
    df.columns = bulk_po_columns
    # Convert po_number to string to match DB type
    df["po_number"] = df["po_number"].astype(str)
    for col in ["order_date", "appointment_date", "expiry_date"]:
        df[col] = pd.to_datetime(df[col], errors='coerce').dt.strftime('%Y-%m-%d %H:%M:%S')
    df = remove_true_duplicates(df, "bulk_po", bulk_po_columns)
    if not df.empty:
        df.to_sql("bulk_po", engine, if_exists="append", index=False)
        st.success("Bulk PO data uploaded successfully!")
    else:
        st.info("No new data to upload (all rows are duplicates).")

# --- SR Data Section ---
sr_data_columns = [
    "Brand_Description", "Bill_To", "REGION", "ASM_SSE", "ASM_TERR_CODE", "NAME_OF_THE_EMPLOYEE",
    "SO_TERR_CODE", "CATEGORY", "Billing_Number", "Document_Type", "Document_Type_Description",
    "Billing_Date", "GST_Invoice_No", "Customer_Reference", "Customer_PO_Date", "Bill_To_Code",
    "Bill_To_Name", "Bill_To_Street", "Bill_To_City", "Bill_To_State", "GST_No", "Payer", "Payer_Name",
    "Shipment_No", "Truck_Type", "Truck_No", "Lorry_Receipt_No", "Transporter", "Delivery_No",
    "Sales_Order_No", "Plant", "Plant_Name", "Plant_City", "Plant_GST", "Plant_State", "Item",
    "Material", "Material_Description", "HSN", "Quantity", "UoM", "Quantity_in_CAR", "Quantity_in_MAT",
    "Net_Amount", "IGST_Amount", "CGST_Amount", "SGST_Amount", "CESS_Amount", "Discount",
    "GST_Discount", "Gross_Amount", "Distribution_Channel_Code", "Distribution_Channel_Name",
    "Total_Invoice_Value", "Customer_Group", "Customer_Group_Description", "Customer_Group_1",
    "Customer_Group_1_Description", "TCS_Rate", "TCS_Value", "Sales_Group", "Sales_Group_Description",
    "Sales_Office", "Sales_Office_Description", "Product_Hierarchy", "Prod_Hierarchy_Description",
    "Brand", "Brand_Desc", "Material_Group", "Material_Group_Description", "Material_Group_1_Description",
    "Material_Group_2_Description", "Material_Group_3_Description", "Material_Group_4_Description",
    "Material_Group_5_Description", "Batch_No", "MFG_Date", "Expiry_Date", "Internal_Doc_No",
    "Item_Serial_No", "Invoice_No", "Original_Inv_Date", "Risk_Category", "Risk_Category_Desc",
    "IRN_Number", "IRN_Timestamp"
]
st.header("SR Data Upload")
sr_data_file = st.file_uploader("Upload SR Data CSV", type=["csv"], key="sr_data")
if sr_data_file:
    df = pd.read_csv(sr_data_file, header=None)
    df.columns = sr_data_columns
    df = remove_duplicates(df, "sr_data", "Billing_Date")  # Use the correct date column for duplicate logic
    if not df.empty:
        df.to_sql("sr_data", engine, if_exists="append", index=False)
        st.success("SR Data uploaded successfully!")
    else:
        st.info("No new data to upload (all rows are duplicates).")

# --- Stock On Hand Section ---
stock_on_hand_columns = [
    "material_code", "material_description", "brand", "sku", "flavor", "plant", "plant_name",
    "material_type", "material_group", "storage_location", "storage_description", "batch",
    "date_of_manufacture", "sled_bbd", "last_goods_receipt", "sit", "stock_quantity", "unit",
    "alt_unit_qty", "alt_unit_of_measure", "expiry_stock", "expiry_stock_auom", "stock_value",
    "currency", "commodity", "division", "sub_vertical", "old_material_no", "qty_0_30", "value_0_30",
    "qty_31_60", "value_31_60", "qty_61_180", "value_61_180", "qty_181_365", "value_181_365",
    "qty_365_plus", "value_365_plus", "time_of_soh"
]
st.header("Stock On Hand Upload")
stock_file = st.file_uploader("Upload Stock On Hand CSV", type=["csv"], key="stock_on_hand")
if stock_file:
    df = pd.read_csv(stock_file, header=None)
    df.columns = stock_on_hand_columns
    date_val = df["time_of_soh"].iloc[0]
    if stock_on_hand_date_exists(date_val):
        st.error(f"Data for date {date_val} already exists. Upload rejected.")
    else:
        df.to_sql("stock_on_hand", engine, if_exists="append", index=False)
        st.success("Stock On Hand data uploaded successfully!")