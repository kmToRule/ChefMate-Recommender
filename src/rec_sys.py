import pandas as pd
import numpy as np
import pickle
import os
from sklearn.metrics.pairwise import cosine_similarity
from sentence_transformers import SentenceTransformer
from src.ingredient_parser import ingredient_parser
import src.config as config
import unidecode, ast

# Clean up recipe text
def ingredient_parser_final(ingredient):
    if isinstance(ingredient, list):
        ingredients = ingredient
    else:
        import ast
        ingredients = ast.literal_eval(ingredient)
    return unidecode.unidecode(', '.join(ingredients))

def title_parser(title):
    return unidecode.unidecode(title)

# Load TF-IDF model + encodings
with open(config.TFIDF_MODEL_PATH, 'rb') as f:
    tfidf = pickle.load(f)

with open(config.TFIDF_ENCODING_PATH, 'rb') as f:
    tfidf_encodings = pickle.load(f)

# Load parsed recipes dataset
df_recipes = pd.read_csv(config.PARSED_PATH)

# Initialize SentenceTransformer
sbert_model = SentenceTransformer("all-MiniLM-L6-v2")

# Create/load SBERT embeddings
SBERT_EMBED_PATH = os.path.join("models", "sbert_embeddings.npy")

if not os.path.exists(SBERT_EMBED_PATH):
    print("⚙️ Creating SentenceTransformer embeddings...")
    texts = df_recipes["ingredients"].astype(str).tolist()
    sbert_embeddings = sbert_model.encode(texts, show_progress_bar=True)
    np.save(SBERT_EMBED_PATH, sbert_embeddings)
else:
    sbert_embeddings = np.load(SBERT_EMBED_PATH)

# Combine results & recommend
def RecSys(ingredients, N=5, alpha=0.6):
    """
    Hybrid Recipe Recommendation System
    - Combines TF-IDF lexical similarity + SentenceTransformer semantic similarity
    - alpha controls weight of SBERT (0.6 = 60% semantic, 40% TF-IDF)
    """

    # Parse ingredients
    try:
        ingredients_parsed = ingredient_parser(ingredients)
    except:
        ingredients_parsed = ingredient_parser([ingredients])

    # TF-IDF encoding
    ingredients_tfidf = tfidf.transform([ingredients_parsed])
    tfidf_sim = cosine_similarity(ingredients_tfidf, tfidf_encodings).flatten()

    # SBERT encoding
    sbert_query = sbert_model.encode([ingredients_parsed])
    sbert_sim = cosine_similarity(sbert_query, sbert_embeddings).flatten()

    # Hybrid score
    hybrid_score = alpha * sbert_sim + (1 - alpha) * tfidf_sim

    # Top-N recommendations
    top_idx = hybrid_score.argsort()[-N:][::-1]
    recs = df_recipes.iloc[top_idx].copy()
    recs["score"] = hybrid_score[top_idx]
    recs["recipe"] = recs["recipe_name"].apply(title_parser)
    recs["ingredients"] = recs["ingredients"].apply(ingredient_parser_final)

    return recs[["recipe", "score", "ingredients", "recipe_urls"]].rename(columns={"recipe_urls": "url"})

if __name__ == "__main__":
    test = "pasta, tomato, onion"
    result = RecSys(test)
    print(result)
