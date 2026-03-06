import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import hashlib
from fpdf import FPDF
import plotly.express as px
from streamlit_autorefresh import st_autorefresh

DB="gaming_ultimate.db"
PASSWORD_HASH=hashlib.sha256("199233".encode()).hexdigest()

# ----------------------
# DATABASE
# ----------------------

def db():
    return sqlite3.connect(DB,check_same_thread=False)

def init_db():

    with db() as conn:

        conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions(
        id INTEGER PRIMARY KEY,
        device TEXT,
        customer TEXT,
        start TEXT,
        end TEXT,
        total REAL
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY,
        name TEXT,
        price REAL,
        stock INTEGER
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS members(
        id INTEGER PRIMARY KEY,
        name TEXT
        )
        """)

        conn.commit()

# ----------------------
# LOGIN
# ----------------------

def login():

    if "auth" not in st.session_state:

        st.title("🎮 Gaming Center Login")

        pwd=st.text_input("Password",type="password")

        if st.button("Login"):

            if hashlib.sha256(pwd.encode()).hexdigest()==PASSWORD_HASH:

                st.session_state.auth=True
                st.rerun()

            else:

                st.error("Wrong password")

        return False

    return True

# ----------------------
# INVOICE
# ----------------------

def create_invoice(device,user,total):

    pdf=FPDF()

    pdf.add_page()

    pdf.set_font("Arial","B",16)
    pdf.cell(0,10,"Gaming Center Invoice",0,1)

    pdf.set_font("Arial","",12)

    pdf.cell(0,10,f"Device: {device}",0,1)
    pdf.cell(0,10,f"Customer: {user}",0,1)
    pdf.cell(0,10,f"Total: {total} DH",0,1)

    name=f"invoice_{datetime.now().timestamp()}.pdf"

    pdf.output(name)

    return name

# ----------------------
# DEVICES
# ----------------------

def device_system(device_count):

    if "devices" not in st.session_state:

        st.session_state.devices={}

    for i in range(1,device_count+1):

        if f"PS{i}" not in st.session_state.devices:

            st.session_state.devices[f"PS{i}"]={
            "active":False,
            "start":None,
            "rate":20,
            "buffet":0,
            "user":"Guest"
            }

    cols=st.columns(3)

    for idx,(dev,data) in enumerate(st.session_state.devices.items()):

        with cols[idx%3]:

            if not data["active"]:

                st.subheader(f"🟢 {dev}")

                user=st.text_input("Customer",key=f"u{dev}")

                rate=st.number_input("Hour price",0,100,20,key=f"r{dev}")

                if st.button("Start",key=f"s{dev}"):

                    data["active"]=True
                    data["start"]=datetime.now()
                    data["rate"]=rate
                    data["user"]=user

                    st.rerun()

            else:

                st.subheader(f"🔵 {dev}")

                now=datetime.now()

                dur=(now-data["start"]).total_seconds()

                minutes=int(dur/60)

                cost=round((dur/3600)*data["rate"]+data["buffet"],2)

                st.info(f"{minutes} min | {cost} DH")

                if st.button("Snack +10DH",key=f"b{dev}"):

                    data["buffet"]+=10

                    st.rerun()

                if st.button("End Session",key=f"e{dev}"):

                    with db() as conn:

                        conn.execute(
                        "INSERT INTO sessions(device,customer,start,end,total) VALUES(?,?,?,?,?)",
                        (dev,data["user"],data["start"],now,cost)
                        )

                        conn.commit()

                    file=create_invoice(dev,data["user"],cost)

                    st.success("Session saved")

                    st.download_button(
                    "Download Invoice",
                    open(file,"rb"),
                    file_name=file
                    )

                    data["active"]=False
                    data["buffet"]=0

                    st.rerun()

# ----------------------
# PRODUCTS
# ----------------------

def buffet():

    st.subheader("🥤 Buffet Products")

    with db() as conn:

        df=pd.read_sql("SELECT * FROM products",conn)

    st.dataframe(df,use_container_width=True)

    with st.expander("Add product"):

        name=st.text_input("Product")

        price=st.number_input("Price")

        stock=st.number_input("Stock")

        if st.button("Save product"):

            with db() as conn:

                conn.execute(
                "INSERT INTO products(name,price,stock) VALUES(?,?,?)",
                (name,price,stock)
                )

                conn.commit()

            st.rerun()

# ----------------------
# DASHBOARD
# ----------------------

def dashboard():

    st.subheader("📊 Revenue Dashboard")

    with db() as conn:

        df=pd.read_sql("SELECT * FROM sessions",conn)

    if df.empty:

        st.info("No sessions yet")

        return

    total=df["total"].sum()

    col1,col2=st.columns(2)

    col1.metric("Total Revenue",round(total,2))
    col2.metric("Sessions",len(df))

    fig=px.bar(
        df.groupby("device")["total"].sum().reset_index(),
        x="device",
        y="total",
        title="Revenue per device"
    )

    st.plotly_chart(fig,use_container_width=True)

# ----------------------
# MAIN
# ----------------------

def app():

    st.set_page_config(page_title="Gaming Center Ultimate",layout="wide")

    init_db()

    st_autorefresh(interval=5000,key="refresh")

    st.title("🎮 Gaming Center Manager ULTIMATE")

    menu=st.sidebar.radio(
        "Navigation",
        ["Dashboard","Devices","Buffet"]
    )

    device_count=st.sidebar.slider("Devices",1,30,6)

    if menu=="Dashboard":

        dashboard()

    if menu=="Devices":

        device_system(device_count)

    if menu=="Buffet":

        buffet()

# ----------------------

if __name__=="__main__":

    if login():

        app()
