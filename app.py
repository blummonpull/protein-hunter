from datetime import date
import streamlit as st
import requests
from bs4 import BeautifulSoup
from google import genai

st.set_page_config(page_title="Malmö Deal Hunter", page_icon="🥩", layout="centered")

GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "")

STORES = {
    "Willys Malmö Mobilia (Main bulk shopping)": "https://matpriskollen.se/butiker/willys-malmo-mobilia--e4f9c9e9-21d9-43ce-9a50-20923675283d",
    "ÖoB Mobilia (Opposite Willys - diapers, coffee, pantry/household)": "https://matpriskollen.se/butiker/oob-mobilia--61b45346-f5cd-4a6e-b6c3-90841c21eea8",
    "Lidl Erikslust (Primary store)": "https://matpriskollen.se/butiker/lidl-erikslust--668f22a3-9d7d-416f-9ee6-f8502cf6f4e6",
    "Hemköp Malmö Kronprinsen (Primary store)": "https://matpriskollen.se/butiker/hemkop-malmo-kronprinsen--aa867172-e5a6-4029-b598-51e6b21feddd",
    "ICA Kvantum Erikslust (Close to home)": "https://matpriskollen.se/butiker/ica-kvantum-erikslust--b55972eb-3b3b-4bfa-8118-79e79686fe23",
    "ICA Supermarket Rönneholm (Close to home)": "https://matpriskollen.se/butiker/ica-supermarket-ronneholm--c360ecdf-1dfe-4024-8926-38bb435e0c37",
    "ICA Nära Ribersborg (Close to home)": "https://matpriskollen.se/butiker/ica-nara-ribersborg--f794c766-87b4-4acc-98fd-dda749815630",
    "ICA Supermarket Värnhem (Detour only - exceptional deals)": "https://matpriskollen.se/butiker/ica-supermarket-varnhem--c8402276-7e1d-459a-9920-b92c7c2f1c4a",
}

DEFAULT_WATCHLIST = """TIER 1 - LCHF / CARNIVORE STAPLES (Rank by SEK/kg pure protein + animal fat):
- Butter (smör) & beef tallow / talg (e.g., Jureskogs talg at Lidl)
- All meat in general: fläskfärs, blandfärs, nötfärs, beef, pork, lamb
- Chicken: frozen innerfilé or bröstfilé, plus whole chicken (hel kyckling)
- Fish: frozen salmon fillets (laxfilé) or whole salmon (NOT smoked/rökt)
- Dairy & Eggs: eggs (ägg), aged/hard cheese (ost), heavy cream (vispgrädde), Greek/Turkish yogurt, quark (kvarg), leverpastej

TIER 2 - FAMILY & KIDS DAILY STAPLES (Flag any solid weekly discount):
- Diapers (blöjor) size 3 (and size 4 for stocking up)
- Milk (mjölk) & oat drink (havredryck / Oatly)
- Produce: cucumber (gurka), bananas (bananer), fruit in general, broccoli (fresh or frozen), potatoes (potatis)
- Pantry & Drinks: coffee (bryggkaffe), crushed tomatoes (krossade tomater), white beans in tomato sauce (vita bönor i tomatsås), black beans (svarta bönor)

TIER 3 - OCCASIONAL / ONLY IF SUPER CHEAP:
- Fun Light (ONLY when exceptionally cheap)
- Bread (for oldest kid - occasional good deals)
- Oatmeal (havregryn), pasta & bulgur (rarely bought - only standout stock-up prices)
- Spices: skip unless cheaper than Willys Eldorado's everyday plastic-bag spices"""

POWDER_SOURCES = {
    "BioSalma på Wheyjakt": "https://wheyjakt.se/varumarke/biosalma",
    "Vassleprotein på Wheyjakt": "https://wheyjakt.se/vassleprotein",
    "Apohem": "https://www.apohem.se/",
    "DOZ Apotek": "https://www.dozapotek.se/",
    "Bulk (Vassleprotein)": "https://www.bulk.com/se/protein/proteinpulver-whey",
    "Gymgrossisten (Vassleprotein)": "https://www.gymgrossisten.com/kosttillskott/proteinpulver/vassleprotein",
    "Bodylab": "https://www.bodylab.se/",
    "Proteinbolaget": "https://proteinbolaget.se/collections/proteinpulver",
    "Proteinbars (Proteinbolaget)": "https://proteinbolaget.se/collections/proteinbars",
    "Kreatin (Bulk)": "https://www.bulk.com/se/sportnutrition/kreatin",
    "Matsmart": "https://www.matsmart.se/",
}

MECENAT_SOURCES = {
    "Mecenat Gymgrossisten": "https://mecenat.com/se/gymgrossisten",
    "Mecenat Bodylab": "https://mecenat.com/se/bodylab",
    "Mecenat Proteinbolaget": "https://mecenat.com/se/proteinbolagetse",
    "Mecenat Bulk": "https://mecenat.com/se/bulk",
    "Mecenat Kosttillskott (översikt)": "https://mecenat.com/se/studentrabatt/halsa/kosttillskott",
}

DIESEL_SOURCES = {
    "Nyheter idag (Google News RSS - Omni/SVT/TT)": "https://news.google.com/rss/search?q=dieselpris+when:1d&hl=sv&gl=SE&ceid=SE:sv",
    "Bensinpriser.nu Diesel Malmö (Live-rapporter)": "https://bensinpriser.nu/stationer/diesel/skane-lan/malmo",
    "OKQ8 Drivmedelspriser (Officiellt listpris)": "https://www.okq8.se/pa-stationen/drivmedel/drivmedelspriser/",
    "Circle K Drivmedelspriser (Officiellt listpris)": "https://www.circlek.se/drivmedel/drivmedelspriser",
    "St1 Drivmedelspriser (Officiellt listpris)": "https://www.st1.se/drivmedelspriser",
}

TAX_EVENTS_2027 = """
KÄNDA SVENSKA DRIVMEDELSSKATTEDATUM (2027):
- 2027-01-01 (Beslutad indexuppräkning): Dieselskatten höjs med ca 11 öre/liter (inkl. moms).
- 2027-01-01 till 2027-06-30 (Under budgetbehandling i dec 2026): Förslag från M, KD och L om tillfälligt sänkt dieselskatt till EU:s miniminivå (ca -38 öre/liter inkl. moms) under första halvåret 2027. Kontrollera nyhets-RSS om riksdagen röstat igenom detta.
- 2027-07-01 (Bevakningsdatum): Eventuell tillfällig skattesänkning för H1 2027 löper ut (risk för prishöjning vid månadsskiftet juni/juli om den införts).
- 2028-01-01 (Årlig indexuppräkning): Nästa ordinarie skattejustering vid årsskiftet.
"""


def scrape_url(url: str, max_lines: int = 800) -> str:
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")
        lines = [line.strip() for line in soup.get_text("\n").split("\n") if len(line.strip()) > 2]
        return "\n".join(lines[:max_lines])
    except Exception as e:
        return f"Error fetching data: {e}"


def get_market_indicators() -> str:
    tickers = {
        "London Gasoil (ICE Futures)": "LGO=F",
        "Brent Råolja": "BZ=F",
        "USD/SEK Växelkurs": "SEK=X",
    }
    headers = {"User-Agent": "Mozilla/5.0"}
    results = []
    for label, symbol in tickers.items():
        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1d&range=5d"
            r = requests.get(url, headers=headers, timeout=8).json()
            result_obj = r["chart"]["result"][0]
            meta = result_obj.get("meta", {})
            closes = [
                c for c in result_obj.get("indicators", {}).get("quote", [{}])[0].get("close", [])
                if c is not None
            ]

            price = meta.get("regularMarketPrice") or (closes[-1] if closes else None)
            prev_close = meta.get("chartPreviousClose") or (closes[-2] if len(closes) >= 2 else None)

            parts = []
            if price is not None:
                parts.append(f"Senast: {price:.2f}")
            if price is not None and prev_close:
                pct_1d = ((price - prev_close) / prev_close) * 100
                parts.append(f"1-dag: {pct_1d:+.2f}%")
            if price is not None and len(closes) >= 4 and closes[-4]:
                ref_3d = closes[-4]
                pct_3d = ((price - ref_3d) / ref_3d) * 100
                parts.append(f"3-dagars trend: {pct_3d:+.2f}% (från {ref_3d:.2f})")

            if parts:
                results.append(f"- {label} ({symbol}): " + " | ".join(parts))
            else:
                results.append(f"- {label} ({symbol}): Ingen prisdata tillgänglig")
        except Exception as e:
            results.append(f"- {label} ({symbol}): Kunde inte hämtas ({e})")
    return "\n".join(results)


st.title("🥩 Malmö Deal Hunter")
st.caption("Malmö LCHF & family grocery scanner + protein/Mecenat radar + Malmö diesel tracker.")

tab1, tab2, tab3 = st.tabs(["🛒 Malmö Groceries", "💪 Protein Radar", "⛽ Diesel Malmö"])

with tab1:
    st.caption("Scans your 8 Malmö stores for animal protein/fat value + your exact family watchlist.")

    with st.expander("⚙️ Stores & Family Watchlist", expanded=True):
        selected_stores = st.multiselect(
            "Which stores should be scanned?",
            options=list(STORES.keys()),
            default=[
                "Willys Malmö Mobilia (Main bulk shopping)",
                "ÖoB Mobilia (Opposite Willys - diapers, coffee, pantry/household)",
                "Lidl Erikslust (Primary store)",
                "Hemköp Malmö Kronprinsen (Primary store)",
                "ICA Kvantum Erikslust (Close to home)",
                "ICA Supermarket Rönneholm (Close to home)",
                "ICA Nära Ribersborg (Close to home)",
            ],
        )
        watchlist = st.text_area(
            "Your Master Watchlist (pre-loaded — edit anytime on your phone):",
            value=DEFAULT_WATCHLIST,
            height=240,
        )
        preferences = st.text_input(
            "Extra requests this week (optional):",
            placeholder="e.g., 4 LCHF dinners, need diapers this week, skip chicken...",
        )

    if st.button("🔍 Scan this week's Malmö deals", type="primary", use_container_width=True):
        if not GEMINI_API_KEY:
            st.error("API key missing! Add GEMINI_API_KEY under Settings -> Secrets in Streamlit.")
        elif not selected_stores:
            st.warning("Please select at least one store from the list above.")
        else:
            with st.spinner("Scanning Malmö flyers against your family & LCHF watchlist..."):
                all_items = []
                for name in selected_stores:
                    text = scrape_url(STORES[name], max_lines=800)
                    all_items.append(f"=== {name} ===\n{text}")
                store_data = "\n\n".join(all_items)

                client = genai.Client(api_key=GEMINI_API_KEY)
                prompt = f"""
                You are a smart grocery deal-hunter in Malmö, Sweden (217 71 Erikslust) helping a family where the user eats an LCHF/carnivore animal-based diet and shops for kids/household staples too.

                Here is this week's scraped flyer text (in Swedish) from their selected stores:
                {store_data}

                STORE PRIORITIES:
                - Willys Malmö Mobilia: Main weekly bulk shopping.
                - ÖoB Mobilia: Directly opposite Willys Mobilia—super convenient to pop into during the Willys trip for diapers, coffee, Fun Light, canned goods, or household bargains.
                - Lidl Erikslust & Hemköp Malmö Kronprinsen: Primary go-to stores.
                - ICA Kvantum Erikslust, ICA Rönneholm & ICA Nära Ribersborg: Close to home (convenient top-ups).
                - ICA Supermarket Värnhem: ONLY recommend if a price is exceptionally low compared to the other stores—explicitly note whether it is worth the detour.

                USER'S HOUSEHOLD WATCHLIST:
                {watchlist}

                EXTRA REQUESTS THIS WEEK: "{preferences}"

                TASK:
                1. **Top 10 Animal Protein & Fat Deals (Tier 1):** Create a clean Markdown table with columns: Item | Store | Price | Est. SEK/kg (Protein + Fat). Only include animal-based meat, fish (not smoked salmon), eggs, butter/tallow, and full-fat dairy/quark/leverpastej.
                2. **Family & Kids Watchlist Hits (Tier 2 & Tier 3):** Bullet list of matching deals found this week (diapers size 3/4, milk, Oatly, fruit/veg, beans/tomatoes, coffee, or rock-bottom Tier 3 deals), grouped clearly so they can spot what to buy where (e.g., combining Willys + ÖoB Mobilia).
                3. **3–4 LCHF / Carnivore Dinner Ideas:** Concrete meals built around this week's best meat/fish/egg/dairy deals (easy to adapt with potatoes/pasta/beans on the side for the kids), plus a store-by-store shopping list.

                Write the entire response in clear, mobile-friendly English.
                """

                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=prompt,
                )
                st.session_state["result"] = response.text

    if "result" in st.session_state:
        st.markdown("---")
        st.markdown(st.session_state["result"])

with tab2:
    st.subheader("Protein Powder, Bars & Creatine Radar")
    st.caption("Inkluderar Mecenat-kalkyl (ordinarie vs. kampanjpris), ~6-veckors vassle/BioSalma-koll, lågkolhydrat-bars & kreatin.")

    use_mecenat = st.checkbox("🎓 Räkna in Mecenat-studentrabatt (jämför ordinarie vs. rea)", value=True)

    selected_powder_sites = st.multiselect(
        "Vilka sidor ska kollas?",
        options=list(POWDER_SOURCES.keys()),
        default=list(POWDER_SOURCES.keys()),
    )
    powder_prefs = st.text_input(
        "Extra önskemål för denna koll (valfritt):",
        value="Primärt animaliskt proteinpulver (vassle/whey, isolat, kasein, ägg/kollagen) med fokus på BioSalma, Apohem, DOZ Apotek, Bulk, Gymgrossisten, Bodylab, Proteinbolaget, Wheyjakt och Matsmart. Bars endast om hög proteinhalt och lågt kolhydratinnehåll. Kreatin endast vid tydligt fyndpris.",
    )

    if st.button("💪 Scan protein powder, bars & creatine", type="primary", use_container_width=True):
        if not GEMINI_API_KEY:
            st.error("API key missing! Add GEMINI_API_KEY under Settings -> Secrets in Streamlit.")
        elif not selected_powder_sites:
            st.warning("Välj minst en sida i listan ovan.")
        else:
            with st.spinner("Skannar butiker & Mecenat-villkor..."):
                powder_chunks = []
                for site_name in selected_powder_sites:
                    url = POWDER_SOURCES[site_name]
                    text = scrape_url(url, max_lines=500)
                    powder_chunks.append(f"=== {site_name} ({url}) ===\n{text}")

                mecenat_chunks = []
                if use_mecenat:
                    for m_name, m_url in MECENAT_SOURCES.items():
                        m_text = scrape_url(m_url, max_lines=250)
                        mecenat_chunks.append(f"=== {m_name} ===\n{m_text}")

                mecenat_instruction = ""
                if use_mecenat:
                    mecenat_instruction = f"""
                    MECENAT-STUDENTRABATT (VIKTIGT - RÄKNA UT NETTOPRIS):
                    Användaren har Mecenat-studentrabatt. Läs av aktuella rabattprocent och villkor från Mecenat-sidorna nedan (samt kända standardvillkor om något saknas):
                    {chr(10).join(mecenat_chunks)}

                    Gör följande matematiska jämförelse för varje relevant produkt/kedja:
                    1. Kontrollera om Mecenat-rabatten hos kedjan gäller **enbart på ordinarie pris** eller **även på redan nedsatta priser / rea** (samt ev. minimiköp t.ex. 499 kr eller undantag för storpack/Big Buy).
                    2. Om rabatten bara gäller **ordinarie pris**: räkna ut `Ordinarie pris * (1 - rabatt)` och jämför mot butikens nuvarande kampanjpris — välj det **lägsta** av de två!
                    3. Om rabatten gäller **även på rea**: räkna ut `Kampanjpris * (1 - rabatt)` (om villkoren uppfylls).
                    4. Redovisa tydligt i tabellen både listat pris och **Netto kr/kg efter Mecenat** samt vilken rabattregel som användes.
                    """

                client = genai.Client(api_key=GEMINI_API_KEY)
                powder_prompt = f"""
                Du hjälper en köpare i Sverige att hitta de bästa erbjudandena på kosttillskott med fokus på:
                1. **Proteinpulver (huvudfokus, köps ca var 6:e vecka):** Primärt animaliskt protein (vassle/whey, isolat, kasein, ägg-/kollagenprotein). Lyft särskilt BioSalma samt priser/kampanjer hos Apohem, DOZ Apotek, Bulk, Gymgrossisten, Bodylab, Proteinbolaget, Wheyjakt och Matsmart.
                2. **Proteinbars (köps mer sällan):** Visa bara bars med hög proteinhalt och lågt kolhydratinnehåll som sticker ut prismässigt (räkna in ev. Mecenat här också).
                3. **Kreatin (köps bara ca 1 gång/år):** Visa endast om det syns ett riktigt bra kampanj- eller storköpspris.

                {mecenat_instruction}

                Användarens extra önskemål:
                {powder_prefs}

                Skrapad butiksdata:
                {chr(10).join(powder_chunks)}

                Svara på tydlig svenska med följande delar:
                1. **Aktuella Mecenat-villkor som hittades:** Kort punktlista över vilka rabatter som gäller på ordinarie pris vs. ovanpå rea just nu.
                2. **Bästa animaliska proteinpulver (och ev. kreatinfynd):** Tabell med kolumnerna: Produkt / Typ | Kedja | Listat pris (Ord./Rea) | Netto kr/kg (inkl. Mecenat) | Kommentar & Villkor.
                3. **Bästa lågkolhydrat-proteinbars (om något bra syns):** Kort lista/tabell med pris per bar/kg (inkl. ev. Mecenat) och protein/kolhydrat-profil.
                4. **Köp nu eller vänta till nästa vecka?** Praktisk rekommendation för 6-veckorspåfyllningen.
                """

                powder_response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=powder_prompt,
                )
                st.session_state["powder_result"] = powder_response.text

    if "powder_result" in st.session_state:
        st.markdown("---")
        st.markdown(st.session_state["powder_result"])

with tab3:
    st.subheader("Dieselpriser i Malmö (Intradag & Trend)")
    st.caption("Kollar dagens nyheter, färska Malmö-rapporter, 1-dag & 3-dagars råvarutrend, skattedatum 2027 samt era medlemsrabatter.")

    okq8_discount = st.number_input("Er OKQ8 medlemsrabatt (öre/liter):", min_value=0, max_value=100, value=15, step=5)
    ck_discount = st.number_input("Er Circle K medlemsrabatt (öre/liter):", min_value=0, max_value=100, value=15, step=5)

    if st.button("⛽ Kolla färskt dieselpris & trend", type="primary", use_container_width=True):
        if not GEMINI_API_KEY:
            st.error("API key missing! Add GEMINI_API_KEY under Settings -> Secrets in Streamlit.")
        else:
            with st.spinner("Hämtar dieselpriser, nyheter, marknadstrend & skattedatum..."):
                diesel_chunks = []
                for name, url in DIESEL_SOURCES.items():
                    text = scrape_url(url, max_lines=500)
                    diesel_chunks.append(f"=== {name} ===\n{text}")

                market_data = get_market_indicators()
                today_str = date.today().strftime("%Y-%m-%d")

                client = genai.Client(api_key=GEMINI_API_KEY)
                diesel_prompt = f"""
                Du hjälper en dieselbilist i Malmö (217 71 Erikslust) att avgöra var och när det är bäst att tanka just nu.
                DAGENS DATUM: {today_str}

                Användarens mackar & rabatter:
                - **OKQ8 vid Lidl Erikslust (Tessins väg):** Huvudmack. Dra av **{okq8_discount} öre/liter** ({okq8_discount/100:.2f} kr/l) från OKQ8:s bemannade pris/listpris.
                - **Circle K (Malmö):** Sekundär mack. Dra av **{ck_discount} öre/liter** ({ck_discount/100:.2f} kr/l) från Circle K:s bemannade pris/listpris.
                - **St1 (samt ev. Ingo):** Obemannade automatstationer med nettopris direkt vid pump (ingen extra öresrabatt).

                {TAX_EVENTS_2027}

                MARKNADSINDIKATORER (London Gasoil + Brent + USD/SEK):
                {market_data}

                Skrapad pris- och nyhetsdata:
                {chr(10).join(diesel_chunks)}

                Svara kort, tydligt och mobilanpassat på svenska med:
                1. **Skatte- & nyhetsvarning:** Jämför {today_str} med skattedatumen och dagens nyhets-RSS (Omni/TT/SVT m.fl.). Varna tydligt om det är 14 dagar eller mindre kvar till en skattehöjning (t.ex. före 2027-01-01) eller 7 dagar eller mindre kvar till en eventuell sänkning, och lyft dagens prishöjningar/sänkningar om de syns i nyheterna.
                2. **Er jämförelse (OKQ8 Erikslust vs. Circle K vs. St1):** Tabell med Kedja/Station | List-/Pumppris | Er rabatt | **Ert nettopris (kr/l)** | Tidsstämpel / Status.
                3. **Färska Malmö-rapporter & topp 3 lägsta priser:** Lista mackar i Malmö som verkar ha uppdaterats idag/senaste dygnet (flagga om data är äldre än 24h).
                4. **Tanka nu eller avvakta? (1-dag + 3-dagars trend):** Väg samman 1-dag och 3-dagars trend för London Gasoil + USD/SEK samt skattedatum och ge en tydlig rekommendation.
                """

                diesel_resp = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=diesel_prompt,
                )
                st.session_state["diesel_result"] = diesel_resp.text

    if "diesel_result" in st.session_state:
        st.markdown("---")
        st.markdown(st.session_state["diesel_result"])
