from pathlib import Path
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings

ROOT_DIR = Path(__file__).resolve().parent.parent
CHROMA_PATH = ROOT_DIR / "data" / "chroma_db"

load_dotenv(ROOT_DIR / ".env")

def get_vectorstore() -> Chroma:
    """connects to the ChromaDB recipe collection"""
    embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")

    return Chroma(collection_name="recipes", embedding_function=embeddings, persist_directory=str(CHROMA_PATH))

def retrieve_relevant_recipes(user_query: str, k: int = 3) -> str:
    """
    searches ChromaDB for the top-k recipes matching the user's query
    and formats them into a single context string for prompt injection.
    """
    if not CHROMA_PATH.exists():
        return (
            "NO_LOCAL_RECIPES: Local recipe database not initialized. "
            "Generate a reliable, well-tested recipe directly from your culinary knowledge "
            "while strictly honoring the user's profile constraints."
        )

    try:
        vectorstore = get_vectorstore()
        docs = vectorstore.similarity_search(user_query, k=k)
    except Exception as e:
        return f"RETRIEVAL_ERROR ({type(e).__name__}): Generate a recipe directly using the user's profile."

    if not docs:
        return (
            "NO_MATCHING_RECIPES: No close matches found in the local dataset. "
            "Create an original recipe tailored to the user's request, pantry, equipment, and budget."
        )

    formatted_recipes = [
        f"--- Reference Recipe {idx} ---\n{doc.page_content}"
        for idx, doc in enumerate(docs, start=1)
    ]
    
    return "\n\n".join(formatted_recipes)