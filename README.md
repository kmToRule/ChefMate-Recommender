# 1. Project Overview

**Project Title:** ChefMate: A Hybrid, Real-Time Personalized Recipe Recommender

**Objective:** To design and deploy a web application that recommends recipes to users based on a list of ingredients they have. The system solves two key challenges:
1.  **The Relevance Problem:** A user's query ("chicken, tomato") must match recipes that are semantically similar, not just those with the exact keywords.
2.  **The Personalization Problem:** The recommendations must adapt in real-time to a user's unique, in-session preferences (likes and dislikes).

**Solution:** We built a **hybrid content-based recommendation system** that blends classic keyword matching (TF-IDF) with modern semantic understanding (SentenceBERT/SBERT). This core model is then wrapped in a **real-time personalization layer** that learns from user ratings and favorites during their session, re-ranking results to match their profile. The entire application is built and served with **Streamlit**.

---

## 2. Dataset & Pre-processing

This is the foundation of the entire system, managed by `ingredient_parser.py` and `tfidf_encoder.py`.

### 2a. Dataset
* **Source:** The primary dataset is `df_parsed.csv`, which was derived from a CSV of recipes (e.g., `JamieOliver_full.csv`).
* **Key Columns:**
    * `recipe_name`: The title of the recipe (e.g., "Home-Style Chicken Piccata").
    * `ingredients`: The raw, unprocessed list of ingredients (e.g., "['1 cup chicken broth', '1 egg', '1 pound skinless, boneless chicken breast halves...']").
    * `recipe_urls`: The source URL for the recipe.

### 2b. Pre-processing (`ingredient_parser.py`)
The raw `ingredients` column is too "noisy" to be used for machine learning. A query like "chicken" would fail to match "1 pound skinless, boneless chicken breast."

The `ingredient_parser` function cleans this data with the following steps:
1.  **Parse String to List:** The string representation of a list (e.g., "['...']") is converted into a real Python list using `ast.literal_eval`.
2.  **Clean & Normalize:** For each ingredient string:
    * Punctuation is removed.
    * Text is converted to lowercase.
    * Accents are removed (e.g., "jalapeño" -> "jalapeno").
3.  **Tokenize & Lemmatize:** Each string is split into individual words. Words are reduced to their root form (e.g., "tomatoes" -> "tomato") using `nltk.WordNetLemmatizer`.
4.  **Remove Stop Words:** We remove two types of "stop words":
    * **Measuring Words:** A large custom list (`measures`) removes all units like "kg", "teaspoon", "cup", "g", "pound", etc.
    * **Common Words:** A second list (`words_to_remove`) removes common food adjectives and kitchen terms like "fresh", "oil", "chopped", "sliced", "large", "small", etc.
5.  **Final Output:** The cleaned-up words for each recipe are joined into a single string, which is saved in a new column: `ingredients_parsed`.
    * **Example:** "1 pound skinless chicken breast" -> "chicken breast"

---

## 3. Core Recommendation Engine: The Hybrid Model

This is the main logic in `src/rec_sys.py`. It combines two different models to get the best results.

### 3a. Model 1: TF-IDF (The "Keyword" Model)
* **What it is:** TF-IDF (Term Frequency-Inverse Document Frequency) is a classic Information Retrieval technique. It finds ingredients that are *uniquely important* to a recipe by weighing them. Ingredients that appear in *every* recipe (like "salt") get a low score, while ingredients that appear in *few* recipes (like "jicama") get a high score.
* **Implementation:**
    1.  **Training (`tfidf_encoder.py`):** We fit a `TfidfVectorizer` (from scikit-learn) on the entire `ingredients_parsed` corpus. This trained vectorizer is saved as `models/tfidf.pkl`.
    2.  **Encoding:** We use this vectorizer to `transform` all recipes into a large sparse matrix (recipes x ingredients) of their TF-IDF scores. This matrix is saved as `models/tfidf_encodings.pkl`.
    3.  **At Runtime (`RecSys()`):** The user's query is also transformed by the *same* loaded vectorizer. We then compute the **`cosine_similarity`** between the query vector and the entire recipe matrix. This gives us our `tfidf_sim` score.
* **Limitation:** It's "dumb." It has no "world knowledge." It does not know that "beef" and "steak" are related. It's a pure keyword-matching system.

### 3b. Model 2: SentenceBERT (The "Semantic" Model)
* **What it is:** We use a pre-trained Sentence Transformer model (`all-MiniLM-L6-v2`). This is a deep learning model that reads a string of text and outputs a vector (a list of 384 numbers) that represents its *meaning*.
* **Implementation:**
    1.  **Encoding (Pre-computed):** We load the SBERT model and run the `encode()` function on every recipe in `ingredients_parsed`. This is computationally expensive, so we do it once and save the resulting embeddings as `models/sbert_embeddings.npy`.
    2.  **At Runtime (`RecSys()`):** The user's query is encoded *in real-time* by the same SBERT model. We then compute the **`cosine_similarity`** between the query's "meaning vector" and the "meaning vectors" of all recipes. This gives us our `sbert_sim` score.
* **Advantage:** It's "smart." It understands that a query for "beef, potato, carrot" is semantically very similar to a recipe for "hearty beef stew," even if the words don't match perfectly.

### 3c. The Hybrid Score Calculation
The `RecSys` function calculates both scores and combines them with a weighted average, controlled by an `alpha` parameter.

`hybrid_score = (alpha * sbert_sim) + ((1 - alpha) * tfidf_sim)`

We set `alpha = 0.6`. This means our final score is a blend: **60% Semantic Meaning (SBERT) + 40% Keyword Match (TF-IDF)**. This gives us the best of both worlds: the contextual understanding of SBERT, grounded by the keyword precision of TF-IDF.

---

## 4. Real-Time Personalization Layer

This is the logic in `app.py` that makes your app truly smart. It takes the `hybrid_score` and re-ranks it based on the user's immediate feedback.

### 4a. The User Profile (How it's built)
We decided that the system should learn from **any interaction**, not just favorites. We use three `st.session_state` variables:
* `st.session_state["favorites"]`: A list of recipes the user has clicked "❤️" on. This is *only* for showing in the sidebar.
* `st.session_state["ratings"]`: A dictionary mapping `recipe_id` to its 1-5 star rating (e.g., `{'abc-123': 5, 'xyz-789': 1}`).
* `st.session_state["profile_recipes"]`: A master dictionary mapping `recipe_id` to its full data (name, ingredients, etc.). This is our **learning profile**.

**How the profile is built:**
1.  **On Rating:** When a user rates *any* recipe (even 1-star), the `set_rating` callback fires. It saves the rating to `["ratings"]` and also saves the recipe's full data (name, ingredients) to `["profile_recipes"]`.
2.  **On Favoriting:** When a user clicks "❤️", the `toggle_favorite` callback fires. It adds the recipe to `["favorites"]` (for the sidebar) and *also* adds it to `["profile_recipes"]` (for learning).

### 4b. Personalization Logic (`personalize_scores`)
This is the core of your "in-session recommender." It runs *every time* you search.
1.  **Load Weights:** It defines a `RATING_WEIGHTS` dictionary. This is the "brain" of our user model:
    ```python
    {5: 2.0, 4: 1.5, 3: 0.5, 2: -1.0, 1: -1.5, 0: 1.0}
    ```
    (A `0` is the default for a recipe that was favorited but never rated).
2.  **Build Ingredient Profile:** The function loops through your *entire* `profile_recipes` dict. For each recipe, it finds its rating, gets the corresponding weight, and adds that weight to every ingredient from that recipe. This creates a master `ingredient_profile` dict, like:
    * `{'chicken': 3.5, 'lemon': -1.5, 'garlic': 2.0, ...}`
3.  **Score New Recommendations:** The function then looks at the *new* search results (the `rec_df`). For each recipe in the list, it calculates an `avg_boost`:
    * It finds all matching ingredients between the new recipe and your `ingredient_profile`.
    * It calculates the **average** weight of those matching ingredients. (We use the *average* to normalize the score and prevent a 10-ingredient recipe from getting 10x the boost of a 1-ingredient recipe).
    * This results in a single, stable boost score (e.g., `+1.8` or `-1.5`).

### 4c. The Final Score Calculation
This is where everything comes together.
1.  **Base Score:** `hybrid_score` (from `rec_sys.py`, e.g., `0.39`).
2.  **Personalization Boost:** `avg_boost` (e.g., `+1.5` from your 4-star rating).
3.  **Scaling:** We use a `boost_scale_factor = 0.2` to "tune" how strong the personalization is.
    * `boost_amount = avg_boost * boost_scale_factor`
    * `boost_amount = 1.5 * 0.2 = 0.30`
4.  **Final Score:**
    * `final_score = hybrid_score + boost_amount`
    * `final_score = 0.39 + 0.30 = 0.69`
5.  **Clipping:** We use `final_score.clip(0, 1)` to ensure the score never goes above 100% or below 0%. This is what fixes the "wild scores" bug.
6.  The recommendations are re-sorted by this `final_score` and displayed to the user as a "Match %".

---

## 5. System Architecture & UI (The `app.py` logic)

* **Framework:** **Streamlit**. The entire app is one Python script (`app.py`) that runs from top to bottom on every interaction.
* **State Management:** `st.session_state` is the most important concept.
    * We store `st.session_state["last_recommendations"]` to prevent the search results from vanishing when the user clicks a "❤️" or rating button.
    * The app's main logic is an `if display_results_df is not None:` block, which reads from this saved state.
* **UI Components:**
    * `st.text_input` and `st.button` for the search.
    * `st.checkbox` for the "❤️" button. We use CSS to hide the checkbox and just show the "❤️" label.
    * `st.radio` for the 1-5 rating. We use `horizontal=True` and CSS to hide the radio dots and label, making it look like a clean set of clickable boxes.
* **Callbacks:** All interactions (rating, favoriting) are handled by `on_change` callbacks. This is an efficient Streamlit feature that updates the session state without needing a full form submission.

---

## 6. Evaluation

We created `evaluation.py` to prove the system works.

### 6a. Evaluating the Hybrid Model (TF-IDF vs. SBERT)
* **Test Set:** We created `create_test_set()` by sampling 20 recipes from `df_parsed.csv` and creating 20 `(query, expected_recipe_name)` pairs. This is our "ground truth."
* **Metric:** **Mean Reciprocal Rank (MRR)**. This is the best metric for a "search" task. It measures the average rank of the *first* correct item. A score of `1.0` is perfect (the correct item was always #1). A score of `0.5` means the correct item was, on average, at rank #2.
* **Test:** We ran the evaluation three times with different `alpha` values:
    1.  **Pure TF-IDF (alpha=0.0):** Measures only keyword match.
    2.  **Pure SBERT (alpha=1.0):** Measures only semantic match.
    3.  **Our Hybrid (alpha=0.6):** Measures the blend.
* **Conclusion:** The Hybrid model achieved the highest MRR, proving that our central hypothesis (blending keywords and semantics) was correct and provided a more relevant search than either model alone.

### 6b. Evaluating Personalization
* **Metric:** **Responsiveness / Item Turnover**. The test is qualitative: "Does the list change in a logical way after I provide feedback?"
* **Test (`evaluate_personalization.py`):**
    1.  We run a query (e.g., "chicken, onion") with an **empty user profile** and save the Top-5 results.
    2.  We then simulate a **1-star rating** for one of those recipes (e.g., "Home-Style Chicken Piccata").
    3.  We run the *exact same query* again, but this time passing the 1-star profile to `personalize_scores`.
    4.  We compare the two lists.
* **Conclusion:** The 1-star recipe was successfully penalized and pushed down (or off) the list. This demonstrates that the personalization logic is working as designed.
