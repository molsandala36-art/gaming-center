import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import hashlib
import plotly.express as px
from fpdf import FPDF
from streamlit_autorefresh import st_autorefresh

DB="gaming_center.db"
PASSWORD_HASH=hashlib.sha256("199233".encode()).hexdigest()


# -----------------
# Login
# -----------------

def login():

    if "auth" not in st.session_state:

        st.title("🔐 Gaming Center Login")

        pwd=st.text_input("Password",type="password")

        if st.button("Login"):

            if hashlib.sha256(pwd.encode()).hexdigest()==PASSWORD_HASH:

                st.session_state.auth=True
                st.rerun()

            else:

                st.error("Wrong password")

        return False

    return True


# -----------------
# Database
# -----------------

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


# -----------------
# Invoice
# -----------------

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


# -----------------
# Main App
# -----------------

def app():

    init_db()

    st_autorefresh(interval=5000,key="refresh")

    st.title("🎮 Gaming Center Manager Pro")

    with db() as conn:

        members=[m[0] for m in conn.execute("SELECT name FROM members")]

        products=conn.execute("SELECT name,price,stock FROM products").fetchall()

    # -------- sidebar --------

    st.sidebar.title("Control Panel")

    with st.sidebar.expander("Add Member"):

        n=st.text_input("Member name")

        if st.button("Add"):

            with db() as conn:

                conn.execute("INSERT INTO members(name) VALUES(?)",(n,))
                conn.commit()

            st.rerun()

    with st.sidebar.expander("Add Product"):

        pn=st.text_input("Product name")
        pp=st.number_input("Price",0.0)
        ps=st.number_input("Stock",0)

        if st.button("Save product"):

            with db() as conn:

                conn.execute(
                "INSERT INTO products(name,price,stock) VALUES(?,?,?)",
                (pn,pp,ps))

                conn.commit()

            st.rerun()

    device_count=st.sidebar.number_input("Devices",1,50,6)

    # -------- devices --------

    if "devices" not in st.session_state:

        st.session_state.devices={}

    for i in range(1,device_count+1):

        if f"d{i}" not in st.session_state.devices:

            st.session_state.devices[f"d{i}"]={
                "active":False,
                "user":"",
                "start":None,
                "rate":20,
                "buffet":0
            }

    cols=st.columns(3)

    for idx,(dev,data) in enumerate(st.session_state.devices.items()):

        with cols[idx%3]:

            if not data["active"]:

                st.subheader(f"🟢 Device {dev}")

                user=st.selectbox("Customer",["Guest"]+members,key=dev)

                rate=st.number_input("Hour price",20,key=f"r{dev}")

                if st.button("Start",key=f"s{dev}"):

                    data["active"]=True
                    data["user"]=user
                    data["start"]=datetime.now()
                    data["rate"]=rate

                    st.rerun()

            else:

                st.subheader(f"🔵 Device {dev}")

                now=datetime.now()

                dur=(now-data["start"]).total_seconds()

                minutes=int(dur/60)

                cost=round((dur/3600)*data["rate"]+data["buffet"],2)

                st.info(f"{minutes} minutes | {cost} DH")

                with st.expander("Buffet orders"):
                    for p_index, (pn, pp, ps) in enumerate(products):
                        if st.button(f"{pn} {pp}DH", key=f"buffet_{dev}_{p_index}"):
                            data["buffet"] += pp
                            with db() as conn:
                                conn.execute(
                                    "UPDATE products SET stock=stock-1 WHERE name=?",
                                    (pn,)
                                )
                                conn.commit()
                            st.rerun()

                if st.button("End Session",key=f"e{dev}"):

                    with db() as conn:

                        conn.execute(
                        "INSERT INTO sessions(device,customer,start,end,total) VALUES(?,?,?,?,?)",
                        (dev,data["user"],data["start"],now,cost))

                        conn.commit()

                    file=create_invoice(dev,data["user"],cost)

                    st.success("Session saved")

                    st.download_button(
                    "Download invoice",
                    open(file,"rb"),
                    file_name=file)

                    data["active"]=False

                    st.rerun()

    # -------- dashboard --------

    st.divider()

    st.subheader("📊 Revenue Dashboard")

    with db() as conn:

        df=pd.read_sql("SELECT * FROM sessions",conn)

    if not df.empty:

        fig=px.bar(
        df.groupby("device")["total"].sum().reset_index(),
        x="device",
        y="total",
        title="Revenue per device")

        st.plotly_chart(fig,use_container_width=True)

        st.metric("Total revenue",round(df["total"].sum(),2))


# -----------------
# Run
# -----------------

if __name__=="__main__":

    if login():

        app()