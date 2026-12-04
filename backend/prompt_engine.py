from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from backend import db
from prompt_templates.system_prompt import SYSTEM_PROMPT
from prompt_templates.user_prompt import USER_PROMPT_TEMPLATE
from backend.retriever import retrieve_relevant_recipes
from backend.url_scraper import extract_url, scrape_recipe_url

# combines the system prompt and user prompt template into a langchain ChatPromptTemplate
def get_prompt_template() -> ChatPromptTemplate:
  return ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT), 
    MessagesPlaceholder(variable_name="chat_history"), # injects past turns
    ("human", USER_PROMPT_TEMPLATE)
  ])

# formats the user profile for the prompt template
def build_prompt_input(user_query: str, scraped_recipe: str | None = None, has_history: bool = False) -> dict:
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

  return {
      "kitchen_equipment": ", ".join(profile.get("kitchen_equipment", [])) or "none",
      "pantry_ingredients": ", ".join(profile.get("pantry_ingredients", [])) or "none",
      "dietary_restrictions": ", ".join(profile.get("dietary_restrictions", [])) or "none",
      "weekly_budget": f"{profile.get('weekly_budget', 0.0):.2f}",
      "retrieved_context": context,
      "user_query": user_query,
  }