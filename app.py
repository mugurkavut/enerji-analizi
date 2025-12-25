import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from sklearn.metrics import r2_score
from sklearn.linear_model import LinearRegression
import datetime
import io

# --- SAYFA AYARLARI ---
st.set_page_config(page_title="Enerji Strateji ve Analiz Platformu", layout="wide")

# --- TATİL KONTROLÜ ---
def tatil_kontrol(tarih):
    resmi_tatiller = ["-01-01", "-04-23", "-05-01", "-05-19", "-07-15", "-08-30", "-10-29"]
    return "🚩 Tatil Günü" if tarih.strftime("-%m-%d") in resmi_tatiller else "Normal Gün"

# --- SIDEBAR ---
st.sidebar.header("📂 Veri Yönetimi")
uploaded_file = st.sidebar.file_uploader("Excel Analiz Dosyası", type=["xlsx"])

modul = st.sidebar.radio("Analiz Katmanı Seçin:", 
                         ("Makro Analiz (TR & İller)", 
                          "Mikro Analiz (Termal Hassasiyet)",
                          "Bilimsel Tahmin (Derece-Gün Analizi)"))

if uploaded_file:
    @st.cache_data
    def load_data(file):
        df_t = pd.read_excel(file, sheet_name='İl_Bazlı_Tüketim')
        df_s = pd.read_excel(file, sheet_name='Ortalama_Sıcaklıklar')
        df_t['Tarih'] = pd.to_datetime(df_t['Tarih'], dayfirst=True)
        df_s['Tarih'] = pd.to_datetime(df_s['Tarih'], dayfirst=True)
        df_t['Yıl'] = df_t['Tarih'].dt.year
        df_t['Gün_Tipi'] = df_t['Tarih'].dt.dayofweek.apply(lambda x: 'Hafta Sonu' if x >= 5 else 'Hafta İçi')
        df_t['Tatil_Durumu'] = df_t['Tarih'].apply(tatil_kontrol)
        return df_t, df_s

    df_t, df_s = load_data(uploaded_file)
    iller = [c for c in df_t.columns if c not in ['Tarih', 'TOPLAM (MW)', 'Yıl', 'Gün_Tipi', 'Tatil_Durumu']]

    # --- MODÜL 1: MAKRO ANALİZ ---
    if modul == "Makro Analiz (TR & İller)":
        st.header("📈 Ulusal ve Bölgesel Enerji Büyüme Paneli")
        
        with st.expander("📘 BU MODÜL HAKKINDA: Veri Seti Nasıl Okunmalı?", expanded=True):
            st.markdown("""
            **Analiz Amacı:** Bu sayfa, Türkiye'nin ve seçilen bölgelerin enerji profilini 'zaman serisi' ve 'büyüme trendi' açısından masaya yatırır. Enerji politikalarının oluşturulmasında 'Yıllık Bileşik Büyüme' oranlarını anlamak, arz güvenliğini sağlamak için en temel adımdır.
            
            **Gerçekleştirilen İşlemler:**
            1. **Trend Analizi:** Toplam tüketim verileri günlük bazdan yıllık ortalamalara indirgenerek gürültüden arındırılır.
            2. **Yıllık Değişim (YoY):** Bir önceki yıla göre gerçekleşen % değişim hesaplanır.
            3. **Uç Değer (Extreme Value) Tespiti:** Şebekenin en çok zorlandığı (Peak) ve en düşük yükte çalıştığı (Dip) anlar kronolojik olarak işaretlenir.
            
            **Sonuçların Stratejik Önemi:**
            * Eğer büyüme hızı %5'in üzerindeyse, bölgede yeni trafo merkezi veya santral yatırımı aciliyet kazanır.
            * Peak değerlerin tatil günlerine gelmesi, enerji yükünün sanayiden ziyade konut ve soğutma/ısıtma kaynaklı olduğunu kanıtlar.
            """)

        # 1. TÜRKİYE GENELİ
        st.subheader("🇹🇷 Türkiye Toplam Tüketim Seyri")
        fig_tr = px.line(df_t, x='Tarih', y='TOPLAM (MW)', color_discrete_sequence=['#1f77b4'])
        st.plotly_chart(fig_tr, use_container_width=True)
        
        tr_yillik = df_t.groupby('Yıl')['TOPLAM (MW)'].mean().to_frame(name="Ortalama Tüketim (MW)")
        tr_yillik['Artış Oranı (%)'] = tr_yillik['Ortalama Tüketim (MW)'].pct_change() * 100
        
        c1, c2 = st.columns([1.5, 2])
        with c1:
            st.markdown("**📊 Ulusal Büyüme ve Değişim Tablosu**")
            st.dataframe(tr_yillik.style.format({"Ortalama Tüketim (MW)": "{:,.2f}", "Artış Oranı (%)": "%{:.2f}"}))
        with c2:
            fig_bar_tr = px.bar(tr_yillik.dropna(), y='Artış Oranı (%)', title="Yıllara Göre Ulusal Büyüme Hızı (%)", color_discrete_sequence=['#3498db'])
            st.plotly_chart(fig_bar_tr, use_container_width=True)

        st.markdown("### 🔝 Türkiye Geneli Uç Değer Kayıtları (Peak & Dip Analizi)")
        peak_dip_data = []
        for yr in sorted(df_t['Yıl'].unique()):
            y_data = df_t[df_t['Yıl'] == yr]
            p = y_data.loc[y_data['TOPLAM (MW)'].idxmax()]
            d = y_data.loc[y_data['TOPLAM (MW)'].idxmin()]
            peak_dip_data.append({'Yıl': yr, 'Peak MW': p['TOPLAM (MW)'], 'Peak Tarihi': p['Tarih'].date(), 'Dip MW': d['TOPLAM (MW)'], 'Dip Tarihi': d['Tarih'].date()})
            with st.expander(f"🔍 {yr} Yılı Teknik Detaylar"):
                st.write(f"**⚡ Maksimum Yük (Peak):** {p['TOPLAM (MW)']:,.0f} MW | Tarih: {p['Tarih'].date()} | Gün: {p['Gün_Tipi']} | Durum: {p['Tatil_Durumu']}")
                st.write(f"**📉 Minimum Yük (Dip):** {d['TOPLAM (MW)']:,.0f} MW | Tarih: {d['Tarih'].date()} | Gün: {d['Gün_Tipi']} | Durum: {d['Tatil_Durumu']}")

        st.markdown("---")
        secilen_iller = st.multiselect("Bölgesel bazda analiz ve grafik için illeri seçin:", iller)
        il_tablolari = {}
        for il in secilen_iller:
            st.subheader(f"📍 {il} İli Karşılaştırmalı Analizi")
            il_yillik = df_t.groupby('Yıl')[il].mean().to_frame(name=f"{il} Ortalama (MW)")
            il_yillik['Artış Oranı (%)'] = il_yillik[f"{il} Ortalama (MW)"].pct_change() * 100
            il_tablolari[il] = il_yillik
            
            ca, cb = st.columns([1.5, 2.5])
            with ca:
                st.write(f"**{il} Büyüme Özeti**")
                st.dataframe(il_yillik.style.format({f"{il} Ortalama (MW)": "{:,.2f}", "Artış Oranı (%)": "%{:.2f}"}))
            with cb:
                fig_il = px.line(df_t, x='Tarih', y=il, title=f"{il} Tüketim Dalgalanması", color_discrete_sequence=['#2ecc71'])
                st.plotly_chart(fig_il, use_container_width=True)

        if st.button("📊 Excel Raporu Oluştur ve Verileri Dışa Aktar"):
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                tr_yillik.to_excel(writer, sheet_name='Turkiye_Geneli_Analizi')
                pd.DataFrame(peak_dip_data).to_excel(writer, sheet_name='Peak_Dip_Kayitlari', index=False)
                for il, tablo in il_tablolari.items():
                    tablo.to_excel(writer, sheet_name=f'{il}_Yillik_Analiz')
            st.download_button("📥 Excel Dosyasını Bilgisayara İndir", output.getvalue(), f"Enerji_Raporu_{datetime.date.today()}.xlsx")

    # --- MODÜL 2: MİKRO ANALİZ ---
    elif modul == "Mikro Analiz (Termal Hassasiyet)":
        st.header("🌡️ Termal Hassasiyet ve U-Eğrisi Karakteristiği")
        
        with st.expander("📘 BU MODÜL HAKKINDA: Termal Tepki Nasıl Ölçülür?", expanded=True):
            st.markdown("""
            **Analiz Amacı:** Bu analiz, tüketicilerin hava sıcaklığına karşı verdiği 'ısıl tepkiyi' matematiksel olarak modeller. Her bölgenin konfor eşiği ve hassasiyeti farklıdır.
            
            **Gerçekleştirilen İşlemler:**
            1. **Regresyon Analizi:** Tüketim ile Sıcaklık verileri 2. dereceden bir polinom (`y = ax² + bx + c`) ile eşleştirilir.
            2. **Konfor Noktası Hesabı:** Eğrinin minimum noktası (tüketimin en az olduğu an) 'İdeal Konfor Sıcaklığı' olarak belirlenir.
            3. **R-Kare ($R^2$) Hesaplaması:** Modelin güvenilirliği test edilir.
            
            **Sonuçların Analizi:**
            * **Düşük Sıcaklıklar (Sol Kol):** Isıtma ihtiyacının (doğal gaz/elektrikli ısıtıcı) sisteme bindiği yükü gösterir.
            * **Yüksek Sıcaklıklar (Sağ Kol):** Soğutma yükünün (klima) sisteme bindiği yükü gösterir.
            * **Konfor Bölgesi (Dip Noktası):** İnsanların ne ısıtma ne soğutma talep ettiği, enerji yükünün 'baz yük' seviyesine indiği sıcaklık aralığıdır.
            """)

        secilen_il = st.selectbox("Analiz edilecek ili seçin:", iller)
        merged_data = pd.merge(df_t[['Tarih', secilen_il]], df_s[['Tarih', secilen_il]], on='Tarih', suffixes=('_Tuk', '_Sic')).dropna()
        x, y = merged_data[f'{secilen_il}_Sic'].values, merged_data[f'{secilen_il}_Tuk'].values
        
        if len(x) > 0:
            coeffs = np.polyfit(x, y, 2)
            model = np.poly1d(coeffs)
            r2 = r2_score(y, model(x))
            konfor = -coeffs[1] / (2 * coeffs[0])
            
            st.plotly_chart(px.scatter(x=x, y=y, labels={'x': 'Hava Sıcaklığı (°C)', 'y': 'Enerji Tüketimi (MW)'}, opacity=0.4, title=f"{secilen_il} İli Termal Tepki Grafiği (U-Eğrisi)").add_traces(go.Scatter(x=np.sort(x), y=model(np.sort(x)), name="U-Model Tahmini", line=dict(color='red', width=3))), use_container_width=True)
            
            c_r1, c_r2 = st.columns(2)
            with c_r1:
                st.success(f"**📈 Belirleyicilik Katsayısı (R-Kare):** %{r2*100:.2f}")
                st.write(f"**Yorum:** Bu ilde enerji talebindeki değişimin %{r2*100:.1f}'i tamamen hava sıcaklığına bağlıdır.")
            with c_r2:
                st.info(f"**🏠 İdeal Konfor Sıcaklığı:** {konfor:.1f} °C")
                st.write("Bu sıcaklıkta bölge halkı minimum düzeyde ek enerji (ısıtma/soğutma) tüketmektedir.")
            
            if r2 < 0.5:
                st.warning("⚠️ **Düşük R-Kare Uyarısı:** Bu bölgede tüketim sıcaklıktan ziyade sanayi üretimi veya başka bir faktöre daha bağımlı olabilir.")

    # --- MODÜL 3: BİLİMSEL TAHMİN ---
    elif modul == "Bilimsel Tahmin (Derece-Gün Analizi)":
        st.header("🧬 Bilimsel Isıl Yük ve Derece-Gün (HDD/CDD) Analizi")
        
        with st.expander("📘 BU MODÜL HAKKINDA: Derece-Gün Metodu Nedir?", expanded=True):
            st.markdown("""
            **Analiz Amacı:** Hava sıcaklığındaki her 1 derecelik değişimin, sisteme kaç MW ek yük getirdiğini (veya eksilttiğini) kurumsal ve bilimsel bir yöntemle ölçer.
            
            **Kritik Kavramlar:**
            * **Baz Yük:** Sıcaklığın 'etkisiz' olduğu noktadaki temel enerji tüketimidir (Aydınlatma, fabrikalar, buzdolapları vb.).
            * **HDD (Isıtma Derece Gün):** Sıcaklık referansın altına indiğinde 'soğukluk şiddetini' biriktirir.
            * **CDD (Soğutma Derece Gün):** Sıcaklık referansın üstüne çıktığında 'sıcaklık şiddetini' biriktirir.
            
            **Stratejik Çıkarım:** Bu model sayesinde, hava tahmini verilerini kullanarak yarınki enerji talebinin ne olacağını bilimsel olarak öngörebilirsiniz.
            """)
        
        secilen_il = st.selectbox("İl Seçin:", iller)
        ref_temp = st.slider("Konfor Referans Sıcaklığı (°C) - Isıtma/Soğutma Başlangıç Noktası:", 15.0, 22.0, 18.0)
        
        merged = pd.merge(df_t[['Tarih', secilen_il]], df_s[['Tarih', secilen_il]], on='Tarih', suffixes=('_Tuk', '_Sic')).dropna()
        merged['HDD'] = merged[f'{secilen_il}_Sic'].apply(lambda x: max(0, ref_temp - x))
        merged['CDD'] = merged[f'{secilen_il}_Sic'].apply(lambda x: max(0, x - ref_temp))
        
        X = merged[['HDD', 'CDD']]
        Y = merged[f'{secilen_il}_Tuk']
        model_lr = LinearRegression().fit(X, Y)
        
        st.subheader(f"📊 {secilen_il} İli Duyarlılık ve Tahmin Raporu")
        c1, c2, c3 = st.columns(3)
        c1.metric("Baz Yük (Sabit Tüketim)", f"{model_lr.intercept_:,.0f} MW")
        c2.metric("Isıtma Duyarlılığı (HDD)", f"{model_lr.coef_[0]:,.2f} MW/°C")
        c3.metric("Soğutma Duyarlılığı (CDD)", f"{model_lr.coef_[1]:,.2f} MW/°C")
        
        st.info(f"""
        **🧪 Teknik Yorum:** Hava sıcaklığı referans değerden ({ref_temp}°C) uzaklaştığı her 1 derece için; 
        soğuk günlerde **{model_lr.coef_[0]:.2f} MW**, sıcak günlerde **{model_lr.coef_[1]:.2f} MW** ek yük oluşmaktadır.
        """)
        
        merged['Tahmin'] = model_lr.predict(X)
        fig_comp = go.Figure()
        fig_comp.add_trace(go.Scatter(x=merged['Tarih'], y=merged[f'{secilen_il}_Tuk'], name="Gerçek Tüketim", opacity=0.5))
        fig_comp.add_trace(go.Scatter(x=merged['Tarih'], y=merged['Tahmin'], name="Isıl Model Tahmini", line=dict(dash='dash', color='red')))
        st.plotly_chart(fig_comp, use_container_width=True)

else:
    st.info("👋 Başlamak için lütfen 'İl_Bazlı_Tüketim' ve 'Ortalama_Sıcaklıklar' sayfalarını içeren Excel dosyanızı yükleyin.")