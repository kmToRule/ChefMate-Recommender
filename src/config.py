import os

# Base directory = project root (one level above src)
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

RECIPES_PATH = os.path.join(BASE_DIR, "input", "df_recipes.csv")
PARSED_PATH   = os.path.join(BASE_DIR, "input", "df_parsed.csv")

TFIDF_ENCODING_PATH = os.path.join(BASE_DIR, "models", "tfidf_encodings.pkl")
TFIDF_MODEL_PATH    = os.path.join(BASE_DIR, "models", "tfidf.pkl")

# optional, not required for local run
LINUX_PATH = "/home/jack/projects/whatscooking-deployment/"
OS_PATH    = "/Users/Jack/Documents/Projects/whatscooking_heroku/"
