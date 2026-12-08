from datetime import datetime
from pathlib import Path

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from backend import db
from prompt_templates.system_prompt import SYSTEM_PROMPT
from prompt_templates.user_prompt import USER_PROMPT_TEMPLATE
from backend.retriever import retrieve_relevant_recipes
from backend.url_scraper import extract_url, scrape_recipe_url

ROOT_DIR = Path(__file__).resolve().parent.parent
PROMPT_LOG_PATH = ROOT_DIR / "logs" / "assembled_prompts.log"

def get_prompt_template() -> ChatPromptTemplate:
  """combines the system prompt and user prompt template into a langchain ChatPromptTemplate"""
  return ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT), 
    MessagesPlaceholder(variable_name="chat_history"), # injects past turns
    ("human", USER_PROMPT_TEMPLATE)
  ])

def _log_assembled_prompt(prompt_vars: dict, has_history: bool) -> None:
    """appends the rendered human prompt payload to data/assembled_prompts.log"""
    PROMPT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    rendered_user_prompt = USER_PROMPT_TEMPLATE.format(**prompt_vars)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with open(PROMPT_LOG_PATH, "a", encoding="utf-8") as log_file:
        log_file.write(f"[{timestamp}] (has_history={has_history})\n")
        log_file.write(f"RAW QUERY: {prompt_vars['user_query']}\n")
        log_file.write("ASSEMBLED USER PROMPT:\n")
        log_file.write(f"{rendered_user_prompt}\n")
        log_file.write("=" * 60 + "\n\n")

def build_prompt_input(user_query: str, scraped_recipe: str | None = None, has_history: bool = False) -> dict:
  """formats the user profile for the prompt template"""
  profile = db.get_user_profile() or {}
  url = extract_url(user_query)

  if url:
    context = scrape_recipe_url(url)
  elif has_history:
    # iterative refinement turn -> don't pull unrelated RAG recipes
    context = "Active recipe is in chat history. Modify the existing recipe based on the user's request unless they explicitly ask for a completely different dish."
  else:
    # initial turn -> retrieve top-k matching recipes from ChromaDB
    context = retrieve_relevant_recipes(user_query, k=3)

  prompt_vars = {
      "kitchen_equipment": ", ".join(profile.get("kitchen_equipment", [])) or "none",
      "pantry_ingredients": ", ".join(profile.get("pantry_ingredients", [])) or "none",
      "dietary_restrictions": ", ".join(profile.get("dietary_restrictions", [])) or "none",
      "weekly_budget": f"{profile.get('weekly_budget', 0.0):.2f}",
      "retrieved_context": context,
      "user_query": user_query,
  }

  _log_assembled_prompt(prompt_vars, has_history=has_history)
  
  return prompt_vars