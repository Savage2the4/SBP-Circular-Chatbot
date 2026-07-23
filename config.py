"""Configuration for the circular assistant."""

# Ollama models — pull these locally first:
#   ollama pull llama3.1
#   ollama pull nomic-embed-text
CHAT_MODEL = "llama3.1"
EMBED_MODEL = "nomic-embed-text"

# Where the vector database lives on disk (persists between runs)
CHROMA_DIR = "./chroma_db"
COLLECTION_NAME = "circulars"

# MongoDB connection settings (source of truth for circulars).
# For local MongoDB: "mongodb://localhost:27017"
# For MongoDB Atlas: use the connection string from your Atlas cluster.
MONGO_URI = "mongodb://localhost:27017"
MONGO_DB_NAME = "circular_assistant"
MONGO_COLLECTION_NAME = "circulars"

# Folder to scan for circular files (PDF/docx/txt/md) to import in bulk.
# Drop files here and use the "Import from Folder" button in the app.
CIRCULARS_FOLDER = "./circulars_inbox"


# Chunking settings
CHUNK_SIZE = 1200       # characters per chunk
CHUNK_OVERLAP = 200     # overlap so an idea isn't cut in half between chunks

# How many chunks to retrieve when answering a question or finding a
# circular to base a draft update on
TOP_K = 5

# Keep the chat model loaded in memory between requests instead of letting
# Ollama unload it after a few idle minutes — without this, the first
# question after any gap pays the cost of reloading the model from disk.
MODEL_KEEP_ALIVE = "30m"

# Context window given to the model. Sized to comfortably fit the amount
# of circular text used per question (see query_circular.py) plus the
# question and instructions, without being needlessly larger — a bigger
# context window costs more memory and compute even when unused.
CONTEXT_WINDOW = 4096

# Caps how long a single answer/draft can run, in tokens. This is mainly
# what keeps response time bounded — an uncapped model can ramble well
# past the point of adding useful information.
MAX_ANSWER_TOKENS = 600
MAX_DRAFT_TOKENS = 2000