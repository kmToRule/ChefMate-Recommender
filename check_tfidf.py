import pickle
from sklearn.exceptions import NotFittedError

p = "models/tfidf.pkl"
with open(p, "rb") as f:
    tfidf = pickle.load(f)

print("Loaded:", type(tfidf))
# For TfidfVectorizer -> it should have .vocabulary_
if hasattr(tfidf, "vocabulary_"):
    print("vocabulary_ length:", len(tfidf.vocabulary_))
else:
    print("No vocabulary_ attribute: model is probably not fitted.")
