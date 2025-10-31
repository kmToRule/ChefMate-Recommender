# app.py — ChefMate UI (full)
import os, sys, json, hashlib
from pathlib import Path
from html import escape
from collections import defaultdict # Import for the new recommender

# ensure src is importable
HERE = Path(__file__).parent.resolve()
SRC = os.path.join(HERE, "src")
if SRC not in sys.path:
    sys.path.append(SRC)

import streamlit as st
from PIL import Image

# import backend
import rec_sys
import config

# ---------------------------
# Small CSS for card look
# ---------------------------
CARD_CSS = """
<style>
.card {
  background: linear-gradient(135deg, rgba(255,255,255,0.02), rgba(255,255,255,0.01));
  border-radius: 12px;
  padding: 12px;
  box-shadow: 0 6px 18px rgba(2,6,23,0.45);
  margin-bottom: 12px;
}
a.recipe-link { color: #FFD580; text-decoration: none; font-weight:600; }
a.recipe-link:hover { text-decoration: underline; }
.fav-card { background: rgba(255,255,255,0.02); padding:8px; border-radius:8px; margin-bottom:8px; }

/* --- "Good UI" CSS --- */
/* A. Hide the ugly checkbox square */
div[data-testid="stCheckbox"] input {
    display: none;
}
/* B. Style the checkbox label (our heart) to be a big, clickable icon */
div[data-testid="stCheckbox"] label {
    font-size: 1.5rem; /* Make heart bigger */
    padding: 0;
    margin: 0;
    line-height: 1;   /* Remove extra spacing */
    cursor: pointer;
}
/* C. Hide the "Rating" label for the radio button */
div[data-st-key*="rate_"] > label {
    display: none;
}
/* D. Style the radio buttons */
div[data-testid="stRadio"] {
    padding-top: 5px;
}
div[data-testid="stRadio"] > div {
    flex-direction: row; /* Make it horizontal */
    gap: 10px; /* Add space between numbers */
}
/* E. Style each radio button as a small box */
div[data-testid="stRadio"] label {
    padding: 5px 10px;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.02);
    cursor: pointer;
    transition: all 0.2s;
}
/* F. Hide the little radio dot */
div[data-testid="stRadio"] input {
    display: none;
}
/* G. Style for the *selected* radio button */
div[data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {
    background: #FFD580; /* Highlight color */
    color: #111;
    border-color: #FFD580;
}
</style>
"""
# ---------------------------

st.set_page_config(page_title="ChefMate • Smart Recipe Recommender", page_icon="🍳", layout="wide")
st.markdown(CARD_CSS, unsafe_allow_html=True)

# Try Lottie (optional)
try:
    from streamlit_lottie import st_lottie
    import requests
    def load_lottie_url(url):
        r = requests.get(url)
        return r.json() if r.status_code == 200 else None
    lottie_available = True
except Exception:
    st_lottie = lambda *a, **k: None
    def load_lottie_url(url): return None
    lottie_available = False

# Favorites file
FAV_FILE = HERE / "favorites.json"
FAV_FILE.touch(exist_ok=True)

# ---------------------------
# Helpers: favorites, ratings, OCR, personalization
# ---------------------------

def recipe_key_to_id(recipe_name, url):
    return hashlib.md5(f"{recipe_name}|{url}".encode("utf8")).hexdigest()

def load_favorites():
    try:
        with open(FAV_FILE, "r", encoding="utf8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []

def save_favorites(favs):
    with open(FAV_FILE, "w", encoding="utf8") as f:
        json.dump(favs, f, indent=2)

if "ratings" not in st.session_state:
    st.session_state["ratings"] = {}
if "favorites" not in st.session_state:
    st.session_state["favorites"] = load_favorites()

if "profile_recipes" not in st.session_state:
    # This will store all recipes a user has interacted with (rated or faved)
    # We pre-load it with the favorites from the file
    profile_data = {}
    for fav in st.session_state["favorites"]:
         rid = recipe_key_to_id(fav.get('recipe', ''), fav.get('url', ''))
         profile_data[rid] = fav
    st.session_state["profile_recipes"] = profile_data

if "last_query" not in st.session_state:
    st.session_state["last_query"] = ""
if "last_recommendations" not in st.session_state:
    st.session_state["last_recommendations"] = None

# --- BUG FIX 2: Update toggle_favorite logic ---
def toggle_favorite(recipe_name, url, ingredients):
    """Called by the on_change of the favorite checkbox."""
    favs = st.session_state.get("favorites", [])
    rid = recipe_key_to_id(recipe_name, url)
    entry = {"recipe": recipe_name, "url": url, "ingredients": ingredients} 
    
    entry_index = -1
    for i, f in enumerate(favs):
        if recipe_key_to_id(f['recipe'], f['url']) == rid:
            entry_index = i
            break
    
    if entry_index != -1: # Recipe is being UN-FAVORITED
        removed_recipe = favs.pop(entry_index)
        st.toast(f"Removed '{removed_recipe['recipe']}' from favorites.", icon="🗑️")
        
        # Check if it also has a rating
        current_rating = st.session_state.get("ratings", {}).get(rid, 0)
        if current_rating == 0:
            # No rating, so we can safely remove it from the profile
            st.session_state["profile_recipes"].pop(rid, None) # Use .pop for safety
            
    else: # Recipe is being FAVORITED
        favs.append(entry)
        st.toast(f"❤️ Saved '{recipe_name}' to favorites!", icon="❤️")
        # Also add to the master profile list
        st.session_state["profile_recipes"][rid] = entry

    st.session_state["favorites"] = favs
    save_favorites(favs) # This saves the sidebar list
# --- END BUG FIX 2 ---

# --- BUG FIX 2: Update remove_favorite_by_index logic ---
def remove_favorite_by_index(idx):
    favs = st.session_state.get("favorites", [])
    if 0 <= idx < len(favs):
        removed_recipe = favs.pop(idx)
        st.session_state["favorites"] = favs
        save_favorites(favs)
        st.toast(f"Removed '{removed_recipe['recipe']}' from favorites.", icon="🗑️")
        
        # Check rating and remove from profile if un-rated
        rid = recipe_key_to_id(removed_recipe.get('recipe', ''), removed_recipe.get('url', ''))
        current_rating = st.session_state.get("ratings", {}).get(rid, 0)
        if current_rating == 0:
            st.session_state["profile_recipes"].pop(rid, None)
            
        st.rerun() 
# --- END BUG FIX 2 ---

def set_rating(recipe_name, url, ingredients, feedback_key): # Added 'ingredients'
    """Callback for st.radio"""
    
    new_rating_str = st.session_state.get(feedback_key) 
    
    if new_rating_str:
        new_rating = int(new_rating_str)
        rid = recipe_key_to_id(recipe_name, url)
        
        if st.session_state["ratings"].get(rid) != new_rating:
            st.session_state["ratings"][rid] = new_rating
            st.toast(f"You rated '{recipe_name}' {new_rating} star(s).", icon="⭐")

            # Also add this recipe to the master profile so we can learn from it
            if rid not in st.session_state["profile_recipes"]:
                entry = {"recipe": recipe_name, "url": url, "ingredients": ingredients}
                st.session_state["profile_recipes"][rid] = entry


def run_ocr_on_image(pil_img):
    try:
        import pytesseract
        text = pytesseract.image_to_string(pil_img)
        if text and text.strip():
            return text
    except Exception:
        pass
    try:
        import easyocr, numpy as np
        reader = easyocr.Reader(['en'])
        arr = np.array(pil_img.convert("RGB"))
        results = reader.readtext(arr, detail=0)
        return " ".join(results)
    except Exception:
        return ""

# --- BUG FIX 1: Fix personalized_scores logic ---
def personalize_scores(rec_df, profile_recipes_dict, ratings_dict):
    """
    Boosts/penalizes recipe scores based on a weighted user profile
    built from ALL interacted recipes (favorited OR rated).
    """
    if not profile_recipes_dict or rec_df.empty:
        rec_df = rec_df.copy()
        rec_df["score_personalized"] = rec_df["score"].astype(float)
        return rec_df

    RATING_WEIGHTS = {
        5: 2.0,  # Love it
        4: 1.5,  # Like it
        3: 0.5,  # It's okay
        2: -1.0, # Dislike it
        1: -1.5, # Hate it
        0: 1.0   # Default for favorited but unrated
    }

    ingredient_profile = defaultdict(float)
    for rid, recipe_data in profile_recipes_dict.items():
        rating = ratings_dict.get(rid, 0)
        weight = RATING_WEIGHTS.get(rating, 1.0)
        
        ingredients_text = recipe_data.get("ingredients", "")
        ingredients = [ing.strip().lower() for ing in str(ingredients_text).split(",") if ing.strip()]
        for ing in set(ingredients): 
            ingredient_profile[ing] += weight

    if not ingredient_profile:
        rec_df = rec_df.copy()
        rec_df["score_personalized"] = rec_df["score"].astype(float)
        return rec_df

    personalization_boosts = []
    for i, row in rec_df.iterrows():
        current_recipe_ingredients = [
            ing.strip().lower() for ing in str(row.get("ingredients", "")).split(",") if ing.strip()
        ]
        
        boost = 0.0
        count = 0
        for ing in set(current_recipe_ingredients):
            if ing in ingredient_profile:
                boost += ingredient_profile[ing]
                count += 1
        
        # Calculate AVERAGE boost, not SUM
        # This normalizes the score and prevents >100% or negative scores
        avg_boost = (boost / count) if count > 0 else 0.0
        personalization_boosts.append(avg_boost)

    # Adjust the scale factor. Since the boost is now an average (e.g., -1.5 to 2.0),
    # a larger factor is needed to make it impactful.
    boost_scale_factor = 0.2
    
    rec_df = rec_df.copy()
    rec_df["personalization_boost"] = personalization_boosts
    
    # Add the scaled *average* boost to the original score
    rec_df["score_personalized"] = rec_df["score"].astype(float) + (rec_df["personalization_boost"] * boost_scale_factor)
    
    # Clip scores to be between 0 and 1 (0% and 100%)
    rec_df["score_personalized"] = rec_df["score_personalized"].clip(0, 1)

    rec_df = rec_df.sort_values("score_personalized", ascending=False).reset_index(drop=True)
    return rec_df
# --- END BUG FIX 1 ---

def restart_session():
    """
    Clears all session state variables and the favorites.json file.
    """
    st.session_state["ratings"] = {}
    st.session_state["favorites"] = []
    st.session_state["last_query"] = ""
    st.session_state["last_recommendations"] = None
    st.session_state["profile_recipes"] = {} # Also clear the master profile
    
    save_favorites([]) 
    
    st.toast("Session cleared!")

# ---------------------------
# Cached wrapper for rec_sys.RecSys
# ---------------------------
@st.cache_data(show_spinner=False)
def get_recommendations_cached(ingredients_text, N=5):
    return rec_sys.RecSys(ingredients_text, N=N)

# ---------------------------
# Layout: header + sidebar
# ---------------------------
with st.container():
    c1, c2 = st.columns([2,3])
    with c1:
        lottie = load_lottie_url("https://assets6.lottiefiles.com/packages/lf20_kyu7xb1v.json")
        if lottie:
            st_lottie(lottie, height=140)
        else:
            logo_path = HERE / "input" / "streamlit-app.png"
            if logo_path.exists():
                st.image(str(logo_path), width=200)
            else:
                st.markdown("# ChefMate 🍳")
    with c2:
        st.markdown("<h1 style='font-size:34px;margin-bottom:0'>ChefMate — AI Recommender</h1>", unsafe_allow_html=True)
        st.markdown("<p style='color:gray;margin-top:2px'>Enter ingredients and get personalized recipe matches (TF-IDF + semantic hybrid).</p>", unsafe_allow_html=True)
st.markdown("---")

with st.sidebar:
    st.header("Controls")
    st.write("Enter ingredients (comma separated) or upload a photo to extract them.")
    st.markdown("**Saved recipes:** " + str(len(st.session_state["favorites"])))
    if st.button("Export favorites (.json)"):
        st.download_button("Download favorites", json.dumps(st.session_state["favorites"], indent=2), "favorites.json", "application/json")

    if st.button("Clear Favorites & Restart Session"):
        restart_session()
        st.rerun() 

    st.markdown("---")
    st.header("About")
    st.markdown("**Author:** Kunal Manhas  \n**Project:** ChefMate — redesigned and improved.")
    st.markdown("Tech: TF-IDF + Word2Vec / SBERT, Streamlit. Improvements: personalization, OCR, interactive UI.")

# ---------------------------
# Main area
# ---------------------------
left, right = st.columns([3,1])

with left:
    st.subheader("Find recipes with what you already have")
    ingredients_input = st.text_input("Ingredients (comma separated)", placeholder="e.g. chicken, onion, garlic")
    col_a, col_b = st.columns([3,1])
    with col_a:
        num_results = st.selectbox("Number of results", [3,5,10,20], index=1)
    with col_b:
        run_search = st.button("🍽️ Give me recommendations!")

    st.markdown("**Or upload an image of ingredients (optional)**")
    uploaded = st.file_uploader("Upload image (jpg/png)", type=["png","jpg","jpeg"])
    ocr_text = ""
    if uploaded:
        img = Image.open(uploaded)
        st.image(img, width=300)
        if st.button("Attempt OCR"):
            ocr_text = run_ocr_on_image(img)
            if o_text := ocr_text.strip():
                st.success("OCR extracted text (edit if needed):")
                st.text_area("OCR result", value=o_text, height=120, key="ocr_text")
                st.session_state["ocr_text"] = o_text
            else:
                st.warning("No text found or OCR tools not installed.")

    cuisine_options = ["All"]
    try:
        import pandas as pd
        path_try = Path(config.PARSED_PATH) if hasattr(config, "PARSED_PATH") else None
        if path_try and path_try.exists():
            df_tmp = pd.read_csv(path_try)
            candidate_cols = [c for c in df_tmp.columns if "cuisine" in c.lower() or "region" in c.lower()]
            if candidate_cols:
                cuisines = sorted(df_tmp[candidate_cols[0]].dropna().unique().tolist())
                cuisine_options += cuisines[:50]
    except Exception as e:
        print(f"Could not load cuisines: {e}")
    selected_cuisine = st.selectbox("Filter by cuisine (optional)", cuisine_options)


    ingredients_to_use = ""
    if uploaded and st.session_state.get("ocr_text"):
        ingredients_to_use = st.session_state.get("ocr_text")
    else:
        ingredients_to_use = ingredients_input.strip()

    if run_search:
        if not ingredients_to_use:
            st.warning("Please enter ingredients or upload an image + OCR.")
            st.session_state["last_recommendations"] = None
        else:
            with st.spinner("Computing recommendations..."):
                try:
                    # We use the NON-cached version so personalization is real-time
                    rec_df = rec_sys.RecSys(ingredients_to_use, N=num_results)
                    st.session_state["last_query"] = ingredients_to_use
                    st.session_state["last_recommendations"] = rec_df
                except Exception as e:
                    st.error("Recommendation failed. See console for details.")
                    st.exception(e)
                    st.session_state["last_recommendations"] = None

    display_results_df = st.session_state.get("last_recommendations")

    if display_results_df is not None:
        st.success(f"Top {len(display_results_df)} recommendations for: {st.session_state.get('last_query', 'your ingredients')}")
        
        rec_df = display_results_df.copy()
        
        if "score" in rec_df.columns:
            rec_df["score"] = rec_df["score"].astype(float)
        elif "score_personalized" in rec_df.columns:
            rec_df["score"] = rec_df["score_personalized"].astype(float)
        else:
            rec_df["score"] = 0.0

        if selected_cuisine != "All" and "cuisine" in rec_df.columns:
            rec_df = rec_df[rec_df["cuisine"] == selected_cuisine]

        rec_df = personalize_scores(
            rec_df, 
            st.session_state.get("profile_recipes", {}), # Pass the new master profile
            st.session_state.get("ratings", {})
        )
        
        # We now MUST use score_personalized, as it's our final score
        # The new logic clips this between 0 and 1, so * 100 is safe
        rec_df["match_pct"] = rec_df["score_personalized"] * 100

        col_count = 2
        rows = (len(rec_df) + col_count - 1) // col_count
        for r in range(rows):
            cols = st.columns(col_count)
            for c in range(col_count):
                idx = r * col_count + c
                if idx >= len(rec_df):
                    break
                
                row = rec_df.iloc[idx]
                recipe_name = str(row.get("recipe", row.get("recipe_name", "Unnamed")))
                recipe_url = str(row.get("url", row.get("recipe_urls", "")))
                ingredients_text = str(row.get("ingredients", ""))
                match_pct = float(row.get("match_pct", 0.0))
                rid = recipe_key_to_id(recipe_name, recipe_url)

                with cols[c]:
                    st.markdown("<div class='card'>", unsafe_allow_html=True)
                    st.markdown(f"### {escape(recipe_name)} <span style='float:right;color:#FFD580;font-weight:800'>{match_pct:.0f}%</span>", unsafe_allow_html=True)

                    img_shown = False
                    if "image" in rec_df.columns and row.get("image"):
                        try: st.image(row.get("image"), width=260); img_shown = True
                        except Exception: pass
                    if not img_shown:
                        placeholder = HERE / "input" / "placeholder_recipe.png"
                        if placeholder.exists():
                            st.image(str(placeholder), width=260)

                    st.write("<b>Key ingredients:</b>", unsafe_allow_html=True)
                    st.write(ingredients_text)

                    if recipe_url:
                        st.markdown(f"[Open recipe →]({recipe_url})", unsafe_allow_html=True)

                    st.markdown("<br>", unsafe_allow_html=True)
                    
                    cols_act = st.columns([1, 4, 3]) 
                    
                    with cols_act[0]:
                        favs_list = st.session_state.get("favorites", [])
                        is_in_favs = any(recipe_key_to_id(f['recipe'], f['url']) == rid for f in favs_list)
                        
                        st.checkbox(
                            "❤️", 
                            value=is_in_favs, 
                            key=f"fav_cb_{rid}", 
                            on_change=toggle_favorite,
                            args=(recipe_name, recipe_url, ingredients_text)
                        )
                    
                    with cols_act[1]:
                        feedback_key = f"rate_{rid}"
                        saved_rating = st.session_state.get("ratings", {}).get(rid, 0)
                        current_index = (saved_rating - 1) if saved_rating > 0 else None

                        st.radio(
                            "Rating", # Label is hidden by CSS
                            options=["1", "2", "3", "4", "5"],
                            key=feedback_key,
                            index=current_index,
                            horizontal=True,
                            on_change=set_rating,
                            args=(recipe_name, recipe_url, ingredients_text, feedback_key), 
                        )
                                
                    with cols_act[2]:
                        st.markdown(f"<div style='padding-top: 10px;'>**Match: {match_pct:.0f}%**</div>", unsafe_allow_html=True)
                    
                    st.markdown("</div>", unsafe_allow_html=True)

        if st.checkbox("Show raw table of results"):
            st.write(rec_df.head(50))
    else:
        st.info("Enter ingredients and click 'Give me recommendations!' to start.")


# ---------------------------
# Right column: favorites + dev tools
# ---------------------------
with right:
    st.subheader("Your Favorites ❤️")
    favs = st.session_state.get("favorites", [])
    
    if not favs:
        st.info("No favorites yet. Save recipes from results.")
    else:
        for idx, f in enumerate(list(favs)):
            st.markdown(f"<div class='fav-card'><b>{escape(f.get('recipe','Unnamed'))}</b><br>", unsafe_allow_html=True)
            if f.get("url"):
                st.markdown(f"[Open recipe]({f.get('url')})")
            
            st.markdown(f"<small>{escape(str(f.get('ingredients',''))[:140])}...</small>", unsafe_allow_html=True)
            
            f_rid = recipe_key_to_id(f.get('recipe',''), f.get('url',''))
            if st.button(f"Remove", key=f"remove_fav_{f_rid}"):
                remove_favorite_by_index(idx)
            
            st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("Advanced / Dev Tools")
    if st.checkbox("Show last query"):
        st.write(st.session_state.get("last_query",""))

    if st.checkbox("Show ratings (session)"):
        st.write(st.session_state.get("ratings", {}))
    
    if st.checkbox("Show user profile (session)"):
        st.write(st.session_state.get("profile_recipes", {}))

    st.markdown("### How it works")
    st.write("Backend: TF-IDF + SBERT hybrid. UI: Streamlit. Personalization: Weighted boost from all user ratings and favorites.")

    st.markdown("---")
    st.markdown("Made with ❤️ by **Kunal Manhas** — ChefMate.")