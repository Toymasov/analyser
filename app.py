import streamlit as st
import pandas as pd
import psycopg2
import plotly.express as px
import io

# 1. SAHIFA SOZLAMALARI
st.set_page_config(page_title="Professional Data Analyzer", page_icon="📊", layout="wide")

if 'df' not in st.session_state:
    st.session_state.df = pd.DataFrame()

# ----------------------------------------------------
# 📌 FUNKSIYALAR
# ----------------------------------------------------
def clean_dataframe(df):
    if df.empty: return df
    for col in df.select_dtypes(include=['object']).columns:
        df[col] = df[col].astype(str).replace(['nan', 'None', 'NaT'], 'Noma\'lum')
    return df

@st.cache_data(ttl=300)
def load_db_data(host, dbname, user, password, query):
    try:
        conn = psycopg2.connect(host=host, database=dbname, user=user, password=password)
        df = pd.read_sql(query, conn)
        conn.close()
        return clean_dataframe(df)
    except Exception as e:
        st.error(f"PostgreSQL xatosi: {e}"); return pd.DataFrame()

def load_file_data(uploaded_file):
    try:
        df = pd.read_csv(uploaded_file) if uploaded_file.name.endswith('.csv') else pd.read_excel(uploaded_file)
        return clean_dataframe(df)
    except Exception as e:
        st.error(f"Fayl xatosi: {e}"); return pd.DataFrame()

# ----------------------------------------------------
# 🛠 SIDEBAR
# ----------------------------------------------------
st.sidebar.header("📂 Ma'lumot Manbasi")
source = st.sidebar.selectbox("Manba:", ["Fayl Yuklash", "PostgreSQL"])

if source == "PostgreSQL":
    h, d, u, p = st.sidebar.text_input("Host", value="localhost"), st.sidebar.text_input("DB Name"), st.sidebar.text_input("User"), st.sidebar.text_input("Password", type="password")
    q = st.sidebar.text_area("SQL So'rov")
    if st.sidebar.button("Yuklash"): st.session_state.df = load_db_data(h, d, u, p, q)
else:
    f = st.sidebar.file_uploader("Fayl yuklang", type=['csv', 'xlsx'])
    if f: st.session_state.df = load_file_data(f)

# ----------------------------------------------------
# 📊 ASOSIY QISM
# ----------------------------------------------------
df = st.session_state.df

if not df.empty:
    st.title("🚀 Dinamik Ma'lumotlar Dashbordi")

    # --- 🔎 1. FILTRLAR ---
    st.header("🔎 Filtrlash")
    cat_cols = df.select_dtypes(include=['object']).columns.tolist()

    if cat_cols:
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            f1_col = st.selectbox("1-Asosiy filtr:", cat_cols)
            f1_opts = sorted([str(x) for x in df[f1_col].unique()])
            f1_sel = st.multiselect(f"{f1_col} qiymatlari:", f1_opts, default=f1_opts)
            df_filtered_mid = df[df[f1_col].isin(f1_sel)]
        with col_f2:
            remaining_cols = ["(Tanlamaslik)"] + [c for c in cat_cols if c != f1_col]
            f2_col = st.selectbox("2-Bog'liq filtr (Ixtiyoriy):", remaining_cols)
            if f2_col != "(Tanlamaslik)":
                f2_opts = sorted([str(x) for x in df_filtered_mid[f2_col].unique()])
                f2_sel = st.multiselect(f"{f2_col} qiymatlari:", f2_opts, default=f2_opts)
                df_final = df_filtered_mid[df_filtered_mid[f2_col].isin(f2_sel)]
            else:
                df_final = df_filtered_mid
    else:
        df_final = df

    # --- 📈 2. VIZUAL TAHLIL ---
    st.divider()
    st.header("📈 Vizual Tahlil")
    viz_col = st.selectbox("Tahlil uchun ustun:", df_final.columns.tolist())

    if viz_col:
        sum_df = df_final[viz_col].value_counts().reset_index()
        sum_df.columns = [viz_col, 'Soni']
        sum_df['Ulushi (%)'] = (sum_df['Soni'] / sum_df['Soni'].sum() * 100).round(2)

        v_c1, v_c2 = st.columns([2, 1])
        with v_c1:
            c_type = st.radio("Grafik:", ["Sutunli", "Doiraviy"], horizontal=True)
            fig = px.bar(sum_df, x=viz_col, y='Soni', text='Soni', color=viz_col) if c_type == "Sutunli" else px.pie(sum_df, names=viz_col, values='Soni', hole=0.4)
            st.plotly_chart(fig, use_container_width=True)
        with v_c2:
            st.write("**Statistika:**")
            st.dataframe(sum_df.astype(str), hide_index=True)
            if not sum_df.empty:
                st.metric("Lider", str(sum_df.iloc[0][viz_col]), f"{sum_df.iloc[0]['Ulushi (%)']}%")

        # --- 🔀 3. PEREKROSTNIY TAHLIL ---
        st.divider()
        st.header("🔀 Perekrostniy Tahlil")
        
        p_idx = [df_final[f1_col], df_final[f2_col]] if (cat_cols and f2_col != "(Tanlamaslik)") else df_final[f1_col]
        tab_mode = st.radio("Ko'rsatkich:", ["Sonda", "Ulushda (faqat son)"], horizontal=True)

        if tab_mode == "Ulushda (faqat son)":
            # normalize='index' qator bo'yicha ulushni hisoblaydi
            # round(1) orqali verguldan keyin 1 ta raqam qoldiramiz
            cross_tab = pd.crosstab(
                index=p_idx, 
                columns=df_final[viz_col], 
                normalize='index'
            ).apply(lambda x: (x * 100).round(1)) 
        else:
            cross_tab = pd.crosstab(
                index=p_idx, 
                columns=df_final[viz_col], 
                margins=True, 
                margins_name="JAMI"
            )

        st.write(f"Jadval: {tab_mode} ko'rinishida")
        
        # Gradient rang berish sonli qiymatlarda yaxshi ishlaydi
        try:
            st.dataframe(cross_tab.style.background_gradient(cmap='Blues'), width='stretch')
        except:
            st.dataframe(cross_tab, width='stretch')

        # EKSPORT (Surilishlar to'g'rilandi)
        ex1, ex2 = st.columns(2)
        with ex1:
            st.download_button("📄 CSV yuklab olish", cross_tab.to_csv().encode('utf-8'), "tahlil.csv", "text/csv")
        with ex2:
            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine='openpyxl') as wr:
                cross_tab.to_excel(wr, sheet_name='Tahlil')
            st.download_button("📁 Excel yuklab olish", buf.getvalue(), "tahlil.xlsx", "application/vnd.ms-excel")

    with st.expander("To'liq jadval"):
        st.dataframe(df_final.astype(str))
else:
    st.info("Ma'lumot yuklang.")