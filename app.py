import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from sklearn.metrics import r2_score
import datetime
import os

# --- SAYFA AYARLARI ---
st.set_page_config(page_title="Enerji Arz Güvenliği Analiz Sistemi", layout="wide")

st.title("⚡ Elektrik Arz Güvenliği ve Termal Hassasiyet Analizi")
st.markdown("---")

# --- YAN PANEL (SIDEBAR) ---
st.sidebar.header("⚙️ Veri Yönetimi")
uploaded_file = st.sidebar.file_uploader("Excel Dosyasını Yükleyin", type=["xlsx"])
history_file = "analiz_gecmisi.csv"

# Metodoloji Açıklaması (Sidebar alt kısım)
st.sidebar.markdown("---")
st.sidebar.subheader("📖 Metodoloji Notu")
st.sidebar.info("""
**Yöntem:** 2. Derece Polinomiyal Regresyon.
**Neden:** Enerji talebi, sıcaklığın karesiyle orantılı (U-Eğrisi) hareket eder. Bu model, hem kış (ısıtma) hem yaz (soğutma) yüklerini eşzamanlı ölçer.
""")

if uploaded_file:
    # Veri Yükleme
    @st.cache_data # Hızlandırmak için önbellekleme
    def load_data(file):
        df_t = pd.read_excel(file, sheet_name='İl_Bazlı_Tüketim')
        df_s = pd.read_excel(file, sheet_name='Ortalama_Sıcaklıklar')
        df_t['Tarih'] = pd.to_datetime(df_t['Tarih'], dayfirst=True)
        df_s['Tarih'] = pd.to_datetime(df_s['Tarih'], dayfirst=True)
        return pd.merge(df_t, df_s, on='Tarih', suffixes=('_Tuk', '_Sic'))

    merged = load_data(uploaded_file)
    top_10 = ['İSTANBUL', 'ANKARA', 'İZMİR', 'BURSA', 'ANTALYA', 'KONYA', 'ADANA', 'ŞANLIURFA', 'GAZİANTEP', 'KOCAELİ']
    secilen_il = st.selectbox("Analiz Edilecek İli Seçin", top_10)

    # --- ANALİZ HESAPLAMALARI ---
    x = merged[f"{secilen_il}_Sic"].values
    y = merged[f"{secilen_il}_Tuk"].values
    coeffs = np.polyfit(x, y, 2)
    model = np.poly1d(coeffs)
    r2 = r2_score(y, model(x))
    konfor_sicakligi = -coeffs[1] / (2 * coeffs[0])

    # --- GÖRSELLEŞTİRME VE ANALİZ ---
    col1, col2 = st.columns([3, 2])

    with col1:
        st.subheader(f"📊 {secilen_il} İli Tüketim Modeli")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=x, y=y, mode='markers', name='Günlük Veri', marker=dict(color='rgba(100, 100, 100, 0.3)', size=6)))
        
        line_x = np.linspace(x.min(), x.max(), 100)
        fig.add_trace(go.Scatter(x=line_x, y=model(line_x), name='Regresyon Modeli (Trend)', line=dict(color='#e74c3c', width=4)))
        
        fig.update_layout(xaxis_title="Sıcaklık (°C)", yaxis_title="Günlük Tüketim (MWh)", template="plotly_white")
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("📝 Teknik Değerlendirme")
        
        # Metrikler
        m1, m2 = st.columns(2)
        m1.metric("Model Güvenilirliği (R²)", f"{r2:.2%}")
        m2.metric("İdeal Sıcaklık Eşiği", f"{konfor_sicakligi:.1f} °C")

        # --- OTOMATİK YORUMLAMA MOTORU ---
        st.markdown("### 🔍 Stratejik Yorum")
        
        # 1. Hassasiyet Analizi
        if r2 > 0.60:
            st.error(f"**YÜKSEK RİSK:** {secilen_il} ilinde tüketim büyük oranda hava durumuna bağlıdır. Sıcaklık dalgalanmaları şebeke üzerinde ani yükler oluşturabilir.")
        elif r2 > 0.30:
            st.warning(f"**ORTA RİSK:** {secilen_il} ilinde hem iklimsel hem de yapısal (ticari/sanayi) yükler dengededir.")
        else:
            st.info(f"**DÜŞÜK İKLİM HASSASİYETİ:** {secilen_il} ilinde tüketim sıcaklıktan ziyade baz yük (sanayi üretimi vb.) odaklıdır. Arz planlaması ekonomik verilere göre yapılmalıdır.")

        # 2. Konfor Bölgesi Yorumu
        st.write(f"**Sistem Kararlılığı:** Bu il için en düşük enerji maliyeti ve en yüksek arz güvenliği **{konfor_sicakligi-2:.1f}°C ile {konfor_sicakligi+2:.1f}°C** aralığında gerçekleşmektedir.")

        # 3. Kıyaslama Bölümü
        if os.path.exists(history_file):
            history_df = pd.read_csv(history_file)
            prev_data = history_df[history_df['İl'] == secilen_il]
            if not prev_data.empty:
                last_r2 = prev_data['R2'].iloc[-1]
                fark = r2 - last_r2
                st.write(f"**Trend Analizi:** Son verilerle birlikte sıcaklık hassasiyeti %{fark*100:.2f} {'arttı' if fark > 0 else 'azaldı'}.")

    # Veri Kaydetme Butonu
    if st.button("💾 Analizi Kaydet ve Veri Setini Güncelle"):
        new_entry = pd.DataFrame([{
            'Tarih': datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            'İl': secilen_il,
            'R2': r2,
            'Konfor': konfor_sicakligi
        }])
        if os.path.exists(history_file):
            pd.concat([pd.read_csv(history_file), new_entry]).to_csv(history_file, index=False)
        else:
            new_entry.to_csv(history_file, index=False)
        st.success("Analiz geçmişe kaydedildi. Bir sonraki yüklemede kıyaslama otomatik yapılacaktır.")

else:
    st.info("💡 Analize başlamak için sol taraftaki panelden güncel Excel dosyasını seçiniz.")

# --- TERİMLER SÖZLÜĞÜ (Alt Bölüm) ---
with st.expander("📚 Analiz Parametreleri Ne Anlama Geliyor?"):
    st.write("""
    * **R² (Belirleyicilik Katsayısı):** Tüketimdeki değişimin yüzde kaçının hava sıcaklığıyla açıklanabileceğini gösterir. Bilimsel sunumlarda 'Modelin Başarısı' olarak ifade edilir.
    * **İdeal Sıcaklık Eşiği (Parabol Tepe Noktası):** Isıtma ve soğutma cihazlarının kapalı olduğu, şebekenin en verimli çalıştığı sıcaklık değeridir.
    * **Polinomiyal Eğilim:** Doğrusal olmayan ilişkileri ölçer. Elektrik verilerinde doğrusal model (lineer) kullanmak hataya sebep olur çünkü hava soğuduğunda da ısındığında da elektrik talebi artar.
    """)