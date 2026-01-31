import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text

# -------------------------------
# Database Connection
# -------------------------------
DB_USER = "root"
DB_PASS = "root"
DB_NAME = "supply_chain"
DB_HOST = "127.0.0.1"
DB_PORT = 3306

engine = create_engine(
    f"mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

st.title("Supply Chain Data Uploader")
st.write("Uploads CSV directly to Cloud SQL without duplicate checking.")

# -------------------------------
# DATETIME FIX
# -------------------------------
def fix_datetime_columns(df, datetime_cols):
    for col in datetime_cols:
        if col in df.columns:
            df[col] = df[col].astype(str)

            df[col] = df[col].replace(
                ["nan", "NaN", "None", "none", "NULL", "null", "", " "],
                None
            )

            def convert(x):
                if x is None:
                    return None
                if "T" in x:
                    x = x.replace("T", " ").replace("Z", "")
                if len(x) >= 19:
                    return x[:19]
                return None

            df[col] = df[col].apply(convert)
    return df

# -------------------------------
# Column Lists
# -------------------------------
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

# -------------------------------
# Bulk PO Upload (NO DEDUPE)
# -------------------------------
st.header("Bulk PO Upload")
file = st.file_uploader("Upload Bulk PO CSV", type=["csv"])

if file:
    df = pd.read_csv(file, header=None, dtype=str)
    df.columns = bulk_po_columns

    df = fix_datetime_columns(df, ["order_date", "appointment_date", "expiry_date"])

    df.to_sql("bulk_po", engine, if_exists="append", index=False, method="multi")
    st.success(f"Inserted {len(df)} rows into bulk_po successfully!")

# -------------------------------
# SR Data Upload (NO DEDUPE)
# -------------------------------
st.header("SR Data Upload")
file = st.file_uploader("Upload SR Data CSV", type=["csv"], key="sr")

if file:
    df = pd.read_csv(file, header=None, dtype=str)
    df.columns = sr_data_columns

    df.to_sql("sr_data", engine, if_exists="append", index=False, method="multi")
    st.success(f"Inserted {len(df)} rows into sr_data successfully!")

# -------------------------------
# 📤 STOCK ON HAND UPLOAD (with date check)
# -------------------------------


st.header("Stock On Hand Upload")
stock_file = st.file_uploader("Upload Stock On Hand CSV", type=["csv"], key="stock_on_hand")

def fix_stock_dates(df):
    date_cols = ["date_of_manufacture", "sled_bbd", "last_goods_receipt", "time_of_soh"]

    for col in date_cols:
        if col in df.columns:
            df[col] = df[col].astype(str)

            # Convert blanks / invalid → None
            df[col] = df[col].replace(
                ["nan", "NaN", "None", "none", "NULL", "null", "", " "],
                None
            )

            # Convert valid strings → yyyy-mm-dd
            def convert(x):
                if x is None:
                    return None
                try:
                    return pd.to_datetime(x).strftime("%Y-%m-%d")
                except:
                    return None

            df[col] = df[col].apply(convert)

    return df

if stock_file:
    df = pd.read_csv(stock_file, header=None, dtype=str)

    # Drop uploaded_at column (index 38)
    df = df.drop(columns=[38])

    # Now assign correct 39 names
    df.columns = stock_on_hand_columns

    df = fix_stock_dates(df)

    upload_date = df["time_of_soh"].iloc[0]

    with engine.connect() as conn:
        result = conn.execute(
            text("SELECT COUNT(*) FROM stock_on_hand WHERE time_of_soh = :d"),
            {"d": upload_date}
        )
        exists = result.scalar()

    if exists > 0:
        st.error(f"❌ Stock for date **{upload_date}** already exists.")
    else:
        df.to_sql("stock_on_hand", engine, if_exists="append", index=False, method="multi")
        st.success(f"✅ Uploaded {len(df)} rows for date {upload_date} successfully!")
