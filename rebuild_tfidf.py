# rebuild_tfidf.py
import pickle
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

# 1. Load dataset (adjust the path if needed)
df = pd.read_csv("input/df_recipes.csv")

# 2. Create corpus from ingredients column
corpus = df["ingredients"].astype(str).tolist()

# 3. Rebuild TF-IDF vectorizer
vectorizer = TfidfVectorizer(stop_words="english", max_features=2000)

tfidf_matrix = vectorizer.fit_transform(corpus)

# 4. Save new model
with open("models/tfidf.pkl", "wb") as f:
    pickle.dump(vectorizer, f)

print("✅ New TF-IDF model trained and saved.")
print("Vocabulary size:", len(vectorizer.vocabulary_))
import pandas as pd
df = pd.read_csv("input/df_recipes.csv")
print(df.columns)
