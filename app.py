from datetime import date, datetime, timedelta
import streamlit as st
import requests
from bs4 import BeautifulSoup
from google import genai
from google.transit import gtfs_realtime_pb2

st.set_page_config(page_title="Malmö Deal Hunter", page_icon="🥩", layout="centered")

GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "")
TRAFIKLAB_API_KEY = st.secrets.get("TRAFIKLAB_API_KEY", "")
REJSEPLANEN_ACCESS_ID = st.secrets.get("REJSEPLANEN_ACCESS_ID", "")
TRAFIKLAB_GTFS_RT_URL = st.secrets.get(
    "TRAFIKLAB_GTFS_RT_URL",
    "https://opendata.samtrafiken.se/gtfs-rt/skane/TripUpdates.pb",
)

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
    "Dagens riktpris & nyheter (Google News RSS)": "https://news.google.com/rss/search?q=dieselpris+OR+OKQ8+OR+%22Circle+K%22+diesel+when:2d&hl=sv&gl=SE&ceid=SE:sv",
    "Bensinpriser.nu Malmö Diesel": "https://bensinpriser.nu/stationer/diesel/skane-lan/malmo",
    "Bensinpriser.nu Skåne Diesel": "https://bensinpriser.nu/stationer/diesel/skane-lan",
    "Drivmedelspriser.nu Diesel": "https://www.drivmedelspriser.nu/diesel/",
    "IG London Gas Oil (Spec & Pris)": "https://www.ig.com/en/commodities/markets-commodities/london-gas-oil",
}

TAX_EVENTS_2027 = """
KÄNDA SVENSKA DRIVMEDELSSKATTEDATUM (2027):
- 2027-01-01 (Beslutad indexuppräkning): Dieselskatten höjs med ca 11 öre/liter (inkl. moms).
- 2027-01-01 till 2027-06-30 (Under budgetbehandling i dec 2026): Förslag från M, KD och L om tillfälligt sänkt dieselskatt till EU:s miniminivå (ca -38 öre/liter inkl. moms) under första halvåret 2027. Kontrollera nyhets-RSS om riksdagen röstat igenom detta.
- 2027-07-01 (Bevakningsdatum): Eventuell tillfällig skattesänkning för H1 2027 löper ut (risk för prishöjning vid månadsskiftet juni/juli om den införts).
- 2028-01-01 (Årlig indexuppräkning): Nästa ordinarie skattejustering vid årsskiftet.
"""


def scrape_url(url: str, max_lines: int = 800) -> str:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "sv-SE,sv;q=0.9,en;q=0.8",
    }
    try:
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")
        lines = [line.strip() for line in soup.get_text("\n").split("\n") if len(line.strip()) > 2]
        return "\n".join(lines[:max_lines])
    except Exception as e:
        return f"Error fetching data: {e}"


def get_market_indicators() -> str:
    # IG London Gas Oil följer ICE Low Sulphur Gasoil (LGO=F) / ULSD Gasoil-motsvarighet (HO=F)
    tickers = {
        "London Gasoil / ICE Gasoil (IG-motsvarighet)": ["LGO=F", "HO=F"],
        "Brent Råolja": ["BZ=F"],
        "USD/SEK Växelkurs": ["SEK=X"],
    }
    headers = {"User-Agent": "Mozilla/5.0"}
    results = []
    for label, symbols in tickers.items():
        fetched = False
        for symbol in symbols:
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

                if price is not None:
                    parts = [f"Senast ({symbol}): {price:.2f}"]
                    if prev_close:
                        pct_1d = ((price - prev_close) / prev_close) * 100
                        parts.append(f"1-dag: {pct_1d:+.2f}%")
                    if len(closes) >= 4 and closes[-4]:
                        ref_3d = closes[-4]
                        pct_3d = ((price - ref_3d) / ref_3d) * 100
                        parts.append(f"3-dagars trend: {pct_3d:+.2f}% (från {ref_3d:.2f})")
                    results.append(f"- {label}: " + " | ".join(parts))
                    fetched = True
                    break
            except Exception:
                continue
        if not fetched:
            results.append(f"- {label}: Kunde inte hämtas via Yahoo ({', '.join(symbols)})")
    return "\n".join(results)


@st.cache_data(ttl=25)
def fetch_trafiklab_gtfs_rt(api_key: str, endpoint_url: str) -> str:
    if not api_key:
        return "Trafiklab API-nyckel saknas i Streamlit Secrets (TRAFIKLAB_API_KEY)."

    headers = {
        "User-Agent": "MalmoDealHunter/1.0",
        "Accept": "application/x-protobuf",
    }
    urls_to_try = [
        f"{endpoint_url}?key={api_key}" if "?" not in endpoint_url else f"{endpoint_url}&key={api_key}",
        endpoint_url,
    ]

    last_err = ""
    for candidate in urls_to_try:
        try:
            resp = requests.get(candidate, headers=headers, timeout=8)
            if resp.status_code == 200 and resp.content:
                feed = gtfs_realtime_pb2.FeedMessage()
                feed.ParseFromString(resp.content)

                delayed_entries = []
                total_updates = 0
                for entity in feed.entity:
                    if entity.HasField("trip_update"):
                        total_updates += 1
                        tu = entity.trip_update
                        trip_id = tu.trip.trip_id or "okänd"
                        route_id = tu.trip.route_id or "okänd"
                        for stu in tu.stop_time_update:
                            delay_sec = 0
                            if stu.HasField("departure") and stu.departure.HasField("delay"):
                                delay_sec = stu.departure.delay
                            elif stu.HasField("arrival") and stu.arrival.HasField("delay"):
                                delay_sec = stu.arrival.delay

                            if abs(delay_sec) >= 60:
                                delayed_entries.append({
                                    "trip_id": trip_id,
                                    "route_id": route_id,
                                    "stop_id": stu.stop_id or "okänd",
                                    "delay_min": round(delay_sec / 60.0, 1),
                                })

                ge_20 = [d for d in delayed_entries if d["delay_min"] >= 20]
                lines = [
                    f"Trafiklab GTFS-RT aktivt (totalt {total_updates} trip_updates, {len(delayed_entries)} avvikelser >= 1 min, {len(ge_20)} förseningar >= 20 min).",
                ]
                for item in delayed_entries[:35]:
                    lines.append(
                        f"- Linje/Route: {item['route_id']} | Trip: {item['trip_id']} | Stopp: {item['stop_id']} | Försening: {item['delay_min']:+.1f} min"
                    )
                if not delayed_entries:
                    lines.append("- Inga större förseningar (>= 1 min) rapporterade i det aktuella utdraget.")
                return "\n".join(lines)
            last_err = f"HTTP {resp.status_code}"
        except Exception as e:
            last_err = str(e)

    return f"Kunde inte läsa Trafiklab GTFS-RT ({last_err}). Kontrollera nyckel och endpoint i Secrets."


@st.cache_data(ttl=25)
def fetch_rejseplanen_departures(access_id: str, stop_ext_id: str, label: str) -> str:
    if not access_id:
        return f"{label}: REJSEPLANEN_ACCESS_ID saknas ännu i Secrets (använder estimat/referensspår)."

    now_dt = datetime.now()
    date_str = now_dt.strftime("%Y-%m-%d")
    time_str = now_dt.strftime("%H:%M")

    url = "https://www.rejseplanen.dk/api/departureBoard"
    params = {
        "accessId": access_id,
        "id": stop_ext_id,
        "date": date_str,
        "time": time_str,
        "format": "json",
    }
    try:
        resp = requests.get(url, params=params, timeout=8)
        if resp.status_code != 200:
            return f"{label}: Rejseplanen svarade med HTTP {resp.status_code}."
        data = resp.json()
        dep_list = data.get("Departure", [])
        if not dep_list:
            return f"{label}: Inga avgångar returnerades."

        lines = [f"{label} (nästa avgångar från {time_str}):"]
        for d in dep_list[:10]:
            name = d.get("name", "Tåg/Buss")
            direction = d.get("direction", "")
            sched_time = d.get("time", "")
            rt_time = d.get("rtTime", "")
            track = d.get("rtTrack") or d.get("track") or "spår ej angivet"
            rt_info = f" -> realtid {rt_time}" if rt_time else ""
            lines.append(f"- {name} mot {direction} | Plan: {sched_time}{rt_info} | Spår/Läge: {track}")
        return "\n".join(lines)
    except Exception as e:
        return f"{label}: Fel vid anrop till Rejseplanen ({e})."


@st.cache_data(ttl=600)
def get_bike_weather() -> str:
    places = {
        "Malmö (Köpenhamnsvägen -> Triangeln)": (55.59, 13.00),
        "Bagsværd (Station -> Novo Nordisk 6B)": (55.76, 12.45),
    }
    out = []
    for name, (lat, lon) in places.items():
        try:
            url = (
                f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                "¤t=temperature_2m,precipitation,wind_speed_10m,wind_direction_10m"
            )
            r = requests.get(url, timeout=6).json().get("current", {})
            temp = r.get("temperature_2m", "?")
            precip = r.get("precipitation", 0)
            wind = r.get("wind_speed_10m", "?")
            out.append(f"- {name}: {temp}°C | Nederbörd: {precip} mm | Vind: {wind} m/s")
        except Exception as e:
            out.append(f"- {name}: Väder kunde inte hämtas ({e})")
    return "\n".join(out)


st.title("🥩 Malmö Deal Hunter")
st.caption("Malmö LCHF & family grocery scanner + protein/Mecenat radar + Malmö diesel tracker + Malmö–Bagsværd commute.")

tab1, tab2, tab3, tab4 = st.tabs([
    "🛒 Malmö Groceries",
    "💪 Protein Radar",
    "⛽ Diesel Malmö",
    "🚆 Pendling",
])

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
    st.caption("Följer London Gasoil (IG-motsvarighet), Brent, USD/SEK, nyhetslarm samt era mackar i Malmö.")

    col_d1, col_d2 = st.columns(2)
    with col_d1:
        okq8_discount = st.number_input("OKQ8 medlemsrabatt (öre/l):", min_value=0, max_value=100, value=15, step=5)
        ck_discount = st.number_input("Circle K medlemsrabatt (öre/l):", min_value=0, max_value=100, value=15, step=5)
    with col_d2:
        manual_ref_price = st.number_input(
            "Valfritt: Dagens skylt-/listpris (kr/l, 0 = hämta auto):",
            min_value=0.0,
            max_value=40.0,
            value=0.0,
            step=0.05,
        )

    if st.button("⛽ Kolla färskt dieselpris & London Gasoil", type="primary", use_container_width=True):
        if not GEMINI_API_KEY:
            st.error("API key missing! Add GEMINI_API_KEY under Settings -> Secrets in Streamlit.")
        else:
            with st.spinner("Hämtar London Gasoil (IG), dieselpriser & skattedatum..."):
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

                MANUELLT INMATAT SKYLT-/LISTPRIS FRÅN ANVÄNDAREN: {manual_ref_price:.2f} kr/l (om > 0.00, använd detta som baspris om webbskrapningen saknar siffra!).

                ANVÄNDARENS EXAKTA MACKAR I MALMÖ & RABATTER:
                1. **OKQ8 Erikslust (Tessins väg 18, vid Lidl):** Bemannad station (huvudmack). Dra av **{okq8_discount} öre/l** ({okq8_discount/100:.2f} kr/l) från bemannat list-/pumppris.
                2. **Circle K Malmö (bemannade stationer: t.ex. Köpenhamnsvägen/Erikslust, Pildammsvägen, Limhamn):** Bemannad station. Dra av **{ck_discount} öre/l** ({ck_discount/100:.2f} kr/l) från bemannat list-/pumppris. *(Obs: Circle K Automat som Bulltofta/Värnhem har redan nettopris utan extra öresrabatt.)*
                3. **St1 Malmö (obemannade automater: t.ex. Limhamnsvägen/Erikslust, Fågelbacksgatan/Kronprinsen, Nobelvägen):** Obemannad automatstation med nettopris direkt vid pump (0 öre extra rabatt, men ofta lägre listpris än bemannat).

                {TAX_EVENTS_2027}

                MARKNADSINDIKATORER (IG London Gasoil-motsvarighet + Brent + USD/SEK):
                {market_data}

                Skrapad pris- och nyhetsdata:
                {chr(10).join(diesel_chunks)}

                Svara kort, tydligt och mobilanpassat på svenska med:
                1. **Skatte- & nyhetsvarning:** Jämför {today_str} med skattedatumen och nyhets-RSS (Omni/TT/SVT m.fl.).
                2. **Er jämförelse (konkreta Malmö-mackar):** Tabell med Station i Malmö | Typ (Bemannad/Automat) | List-/Pumppris | Er rabatt | **Ert nettopris (kr/l)**. Leta noga i nyhets-RSS och Drivmedelspriser.nu/Bensinpriser.nu efter dagens rekommenderade dieselpris (t.ex. 23,xx kr/l) så att tabellen fylls med riktiga siffror om det finns i texten!
                3. **Färska Malmö-rapporter (Bensinpriser.nu / Drivmedelspriser.nu):** Lista konkreta stationer i Malmö som syns i underlaget.
                4. **Tanka nu eller avvakta? (London Gasoil / IG-motsvarighet + Brent + USD/SEK):** Visa ALLTID **London Gasoil / Gasoil-motsvarighet** först (1-dag + 3-dagars trend), följt av Brent och USD/SEK, och ge en tydlig rekommendation.
                """

                diesel_resp = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=diesel_prompt,
                )
                st.session_state["diesel_result"] = diesel_resp.text

    if "diesel_result" in st.session_state:
        st.markdown("---")
        st.markdown(st.session_state["diesel_result"])

with tab4:
    st.subheader("Pendling: Malmö / Triangeln ↔ Østerport / CPH C ↔ Bagsværd")
    st.caption("Förseningar, spår, Østerport/CPH C-byte, 20+ minuters ersättningskoll, punka-läge (buss 250S) & cykelväder.")

    col_r1, col_r2 = st.columns(2)
    with col_r1:
        direction_mode = st.radio(
            "Riktning just nu:",
            options=[
                "Morgon: Köpenhamnsvägen 42B -> Triangeln -> CPH C/Østerport -> Bagsværd -> Novo Nordisk 6B",
                "Hemresa: Novo Nordisk 6B -> Bagsværd -> Østerport / CPH C -> Triangeln -> Köpenhamnsvägen 42B",
            ],
        )
    with col_r2:
        transfer_min = st.slider(
            "Minsta bytestid på perrong (min):",
            min_value=1,
            max_value=8,
            value=1,
            help="1 min när du springer upp för rulltrappan på Østerport (B-tåg spår 9-10, Øresundståg spår 5-8).",
        )
        bagsvaerd_flat_tire = st.checkbox(
            "🚲 Punka på Bagsværd-cykeln -> Använd buss 250S i stället för 7-min cykel",
            value=False,
        )

    include_bike_weather = st.checkbox("🌤️ Ta med cykelväder (Malmö & Bagsværd)", value=True)
    extra_commute_note = st.text_input(
        "Extra notering (valfritt):",
        placeholder="t.ex. ska med ett visst tåg eller vill ha bra sittplats i Øresundståget...",
    )

    if st.button("🚆 Kolla tåg, spår & 20-minutersförseningar", type="primary", use_container_width=True):
        if not GEMINI_API_KEY:
            st.error("API key missing! Add GEMINI_API_KEY under Settings -> Secrets in Streamlit.")
        else:
            with st.spinner("Hämtar realtidsdata för tåg, spår & ersättningslarm..."):
                tl_data = fetch_trafiklab_gtfs_rt(TRAFIKLAB_API_KEY, TRAFIKLAB_GTFS_RT_URL)
                rp_oesterport = fetch_rejseplanen_departures(
                    REJSEPLANEN_ACCESS_ID, "8600807", "Østerport st."
                )
                rp_cph = fetch_rejseplanen_departures(
                    REJSEPLANEN_ACCESS_ID, "8600626", "København H (CPH C)"
                )
                rp_bagsvaerd = fetch_rejseplanen_departures(
                    REJSEPLANEN_ACCESS_ID, "8600612", "Bagsværd st."
                )
                weather_data = get_bike_weather() if include_bike_weather else "Väderkoll avstängd."

                now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                bike_to_triangeln_start = (datetime.now() - timedelta(minutes=10)).strftime("%H:%M")

                client = genai.Client(api_key=GEMINI_API_KEY)
                commute_prompt = f"""
                Du är en skarp pendlingsassistent för en pendlare som åker mellan Malmö och Bagsværd.
                Aktuell tid: {now_str}.

                PENDLINGSPROFIL:
                - Bor i Malmö på Köpenhamnsvägen 42B -> cyklar ca 10 min till Triangeln (om man cyklar nu för ett tåg som går om ~10 min, motsvarar det cykelstart ca {bike_to_triangeln_start}).
                - Tar tåg från Triangeln och byter i CPH C (København H) eller Østerport.
                - Från Østerport tas normalt S-tåg linje B till Bagsværd, och därifrån cyklar man ca 7 min till Novo Nordisk byggnad 6B (om man inte har punka och tar buss 250S).
                - På hemvägen tas B-tåg till Østerport (ofta spår 9-10) där man vill veta om man hinner tajma Öresundståget (ofta spår 6-8, ibland 5; vid ankomst från Sverige/CPH C ofta spår 1-3) för att få en bra plats, alternativt tar spår i CPH C om bytet blir för snävt.
                - Användarens angivna minsta bytestid på perrong (vid spurt/rulltrappa): {transfer_min} minut(er).
                - Bagsværd-cykel punka-läge aktivt: {"JA - prioritera buss 250S mellan Bagsværd st. och Novo Nordisk 6B" if bagsvaerd_flat_tire else "NEJ - normal 7-min cykel mellan Bagsværd st. och Novo Nordisk 6B"}.
                - Vald riktning: {direction_mode}
                - Extra notering: "{extra_commute_note}"

                REALTIDSDATA FRÅN TRAFIKLAB (GTFS-RT):
                {tl_data}

                REALTIDSDATA FRÅN REJSEPLANEN:
                {rp_oesterport}
                {rp_cph}
                {rp_bagsvaerd}

                CYKELVÄDER:
                {weather_data}

                Svara kort, tydligt och mobilanpassat på svenska med exakt dessa 4 delar:
                1. **Nästa tåg, försening & spår (din rutt):** Visa aktuell status för vald riktning, cykelstart/bytestid ({transfer_min} min) och tydligt råd på hemvägen om man hinner kliva på Øresundståget på Østerport för bra plats eller om det är bättre att ta spår i CPH C. Markera tydligt om någon del bygger på fallback/referensspår eftersom API-nyckel saknas eller inte returnerade live-spår.
                2. **20+ minuters ersättningsbevakare (Malmö C ↔ Østerport):** Lista alla tåg i båda riktningarna mellan Malmö C och Østerport som har **≥ 20 minuters försening** (eller är inställda) utifrån live-datan. Om inga syns i live-flödet just nu, skriv det tydligt och förklara hur användaren ser underlag för ersättning.
                3. **Bagsværd ↔ Novo Nordisk 6B (Cykel vs. Buss 250S):** Ge besked om 7-minuterscykeln eller buss 250S utifrån punka-läget ({'PÅ' if bagsvaerd_flat_tire else 'AV'}) och aktuella buss-/väderuppgifter.
                4. **Cykelväder:** Kort lägesbild för Malmö och Bagsværd om aktiverat.
                """

                commute_resp = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=commute_prompt,
                )
                st.session_state["commute_result"] = commute_resp.text

    if "commute_result" in st.session_state:
        st.markdown("---")
        st.markdown(st.session_state["commute_result"])
