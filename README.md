# Recipe and Grocery Assistant

An AI-powered culinary and meal-planning web application built with Streamlit, LangChain, Google Gemini, ChromaDB, and SQLite. Users save their kitchen equipment, pantry inventory, dietary restrictions, and weekly budget, and the assistant generates personalized recipes and grocery lists.

---

## Architecture Overview

The application uses a decoupled, four-layer architecture separating the user interface, prompt orchestration, local retrieval/extraction tools, and relational persistence:

```text
+-----------------------------------------------------------------------+
|                       STREAMLIT FRONT-END (UI)                        |
|  - pages/profile.py: Pill-based profile editor (equipment, pantry,    |
|    dietary restrictions, weekly budget)                               |
|  - pages/home.py: Chat input, version pills (v1..vn), saved recipe    |
|    tabs, Notebook Recipe Card, & Ripped-Paper Grocery Checklist       |
+-----------------------------------+-----------------------------------+
                                    |
                                    v
+-----------------------------------------------------------------------+
|               PROMPT ENGINE & ORCHESTRATION (LangChain)               |
|  - backend/prompt_engine.py: Fetches SQLite profile, routes context   |
|    (URL Scraper vs. Multi-Turn Edit vs. ChromaDB RAG), logs assembled |
|    prompts to logs/assembled_prompts.log                              |
|  - prompt_templates/system_prompt.py & user_prompt.py                 |
+-----------------+---------------------------------+-------------------+
                  |                                 |
                  v                                 v
+-----------------------------------+ +---------------------------------+
|   RELATIONAL PERSISTENCE          | |   CONTEXT RETRIEVAL & TOOLS     |
|   (SQLite: data/user_profile.db)  | | - ChromaDB (data/chroma_db/):   |
| - User profile CRUD               | |   500 embedded Kaggle recipes   |
| - Saved recipes & version history | | - Scraper (backend/url_scraper):|
| - Auto-expanding pill catalog     | |   recipe-scrapers + BS4 fallback|
+-----------------------------------+ +---------------------------------+
                                    |
                                    v
+-----------------------------------------------------------------------+
|                    LLM GENERATION (Google Gemini)                     |
|  - ChatGoogleGenerativeAI (gemini-3.5-flash-lite, temperature=0.2)    |
|  - Embedding Model: models/gemini-embedding-001                       |
|  - Chain-of-Thought auditing & strict JSON schema enforcement         |
+-----------------------------------------------------------------------+
```

## Prerequisites and Setup

### 1. Clone the Repository & Install Dependencies
This project uses uv for dependency management (Python 3.11+):

```bash
git clone <https://github.com/rachelbuttimer/recipe-and-grocery-assistant.git>
cd recipe-and-grocery-assistant
uv sync
```

### 2. Configure Environment Variables
Create a .env file in the project root directory and add your Google Gemini API key:

```bash
GEMINI_API_KEY=your_gemini_api_key_here
```

### 3. Download the Foundational Recipe Dataset
Download the recipe dataset from Kaggle: https://www.kaggle.com/datasets/wafaaelhusseini/extended-recipes-dataset-64k-dishes

Extract the CSV file, rename it to "recipes.csv", and place it inside the data/ directory

### 4. Build the Local ChromaDB Vector Store
Run the ingestion script (backend/ingest_recipes.py) once to sample 500 diverse recipes from the dataset, extract dietary tags, and generate embeddings:

```bash
uv run --no-project python backend/ingest_recipes.py
```

## Running and Testing

### Launch the Streamlit web app

```bash
uv run --no-project streamlit run app.py
```

### Run Backend Verification Scripts

Verify Gemini API connection:

```bash
uv run --no-project python backend/test_api.py
```

Run the prompt & JSON validation:

```bash
uv run --no-project python backend/test_prompts.py
```

Test semantic recipe retrieval from ChromaDB:
```bash
uv run --no-project python -c "from backend.retriever import retrieve_relevant_recipes; print(retrieve_relevant_recipes('quick vegetarian dinner', k=2))"
```

Test that the system switches between ChromaDB RAG retrieval and URL scraping:
```bash
uv run --no-project python backend/test_pipeline.py
```
