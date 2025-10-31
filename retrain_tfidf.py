import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
import pickle
import os

# --- Paths ---
RECIPES_PATH = "./input/df_recipes.csv"
PARSED_PATH = "./input/df_parsed.csv"
MODEL_DIR = "./models"

# make sure the models folder exists
os.makedirs(MODEL_DIR, exist_ok=True)

# --- Load parsed ingredients ---
print("Loading dataset...")
df = pd.read_csv(PARSED_PATH)

# ensure ingredients column is string type
df['ingredients'] = df['ingredients'].astype(str)

# --- Train TF-IDF model ---
print("Training TF-IDF vectorizer...")
tfidf = TfidfVectorizer(stop_words='english', max_features=2000)
tfidf_encodings = tfidf.fit_transform(df['ingredients'])

# --- Save model and encodings ---
print("Saving model and encodings...")
with open(os.path.join(MODEL_DIR, "tfidf.pkl"), "wb") as f:
    pickle.dump(tfidf, f)

with open(os.path.join(MODEL_DIR, "tfidf_encodings.pkl"), "wb") as f:
    pickle.dump(tfidf_encodings, f)

print("✅ TF-IDF model retrained and saved successfully!")
