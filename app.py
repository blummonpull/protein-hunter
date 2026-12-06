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


def scrape_url(url: str, max_lines: int = 800) -> str:
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")
        lines = [line.strip() for line in soup.get_text("\n").split("\n") if len(line.strip()) > 2]
        return "\n".join(lines[:max_lines])
    except Exception as e:
        return f"Error fetching data: {e}"


st.title("🥩 Malmö Deal Hunter")
st.caption("Malmö LCHF & family grocery scanner + on-demand protein powder, bar & creatine radar.")

tab1, tab2 = st.tabs(["🛒 Malmö Groceries", "💪 Protein Powder Radar"])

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
    st.caption("Only scans when tapped—built around a ~6-week cycle for animal protein powder (like BioSalma), occasional high-protein/low-carb bars, and yearly creatine bargains.")

    selected_powder_sites = st.multiselect(
        "Vilka sidor ska
