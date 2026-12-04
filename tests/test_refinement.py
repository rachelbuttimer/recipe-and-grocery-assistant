import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI
from backend.prompt_engine import build_prompt_input, get_prompt_template

load_dotenv(ROOT_DIR / ".env")

llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite", temperature=0.2)
chain = get_prompt_template() | llm | StrOutputParser()

def parse_json(raw: str) -> dict:
    clean = raw.strip().removeprefix("```json").removesuffix("```").strip()
    return json.loads(clean)

def test_routing_logic():
    # 1. initial turn (has_history=False) -> should pull ChromaDB RAG
    init_inputs = build_prompt_input("Make a chicken rice bowl", has_history=False)

    assert "--- Reference Recipe 1 ---" in init_inputs["retrieved_context"], (
        "Failed: Turn 1 did not trigger ChromaDB RAG."
    )

    # 2. follow-up turn (has_history=True) -> should skip ChromaDB RAG
    followup_inputs = build_prompt_input("Swap chicken for tofu", has_history=True)

    assert "--- Reference Recipe 1 ---" not in followup_inputs["retrieved_context"], (
        "Failed: Follow-up turn still queried ChromaDB instead of using chat_history."
    )

    # 3. mid-chat URL paste (has_history=True + URL) -> should trigger URL scraper
    url_inputs = build_prompt_input(
        "Use this instead: https://www.allrecipes.com/recipe/24074/alysias-basic-meat-lasagna/",
        has_history=True,
    )

    assert "Title:" in url_inputs["retrieved_context"], (
        "Failed: Mid-chat URL did not trigger URL scraper."
    )
    print("PASSED: Routing logic (Initial RAG -> Skip RAG on follow-up -> Mid-chat URL).\n")

def test_iterative_refinements():
    chat_history = []

    # turn 1: initial dish
    q1 = "Make me a quick chicken and broccoli stir-fry for 2 people."
    in1 = build_prompt_input(q1, has_history=False)
    in1["chat_history"] = chat_history
    raw1 = chain.invoke(in1)
    plan1 = parse_json(raw1)

    chat_history.append(HumanMessage(content=q1))
    chat_history.append(AIMessage(content=raw1))
    print(f"Turn 1 Dish: {plan1['personalized_recipe']['title']} | Servings: {plan1['personalized_recipe']['servings']} | Total: ${plan1['estimated_total']:.2f}")

    # turn 2: ingredient swap ("swap chicken for tofu")
    q2 = "Swap the chicken for tofu, keep everything else the same."
    in2 = build_prompt_input(q2, has_history=True)
    in2["chat_history"] = chat_history
    raw2 = chain.invoke(in2)
    plan2 = parse_json(raw2)

    chat_history.append(HumanMessage(content=q2))
    chat_history.append(AIMessage(content=raw2))
    print(f"Turn 2 Dish: {plan2['personalized_recipe']['title']} | Servings: {plan2['personalized_recipe']['servings']} | Total: ${plan2['estimated_total']:.2f}")

    # verify turn 2 kept broccoli stir-fry, removed chicken, added tofu
    ingredients_2 = " ".join(plan2["personalized_recipe"]["ingredients"]).lower()
    groceries_2 = " ".join(g["item"].lower() for g in plan2["grocery_items_to_buy"])
    assert "broccoli" in ingredients_2, "Failed: Lost original dish ingredients on Turn 2."
    print("Turn 2 Ingredients:", plan2["personalized_recipe"]["ingredients"])
    assert "tofu" in ingredients_2 and "chicken" not in ingredients_2, "Failed: Protein swap not applied."
    assert "chicken" not in groceries_2, "Failed: Old protein still on grocery list."

    # turn 3: serving scale ("serve 6 instead of 2")
    q3 = "Scale this recipe to serve 6 instead of 2 and update the grocery list."
    in3 = build_prompt_input(q3, has_history=True)
    in3["chat_history"] = chat_history
    raw3 = chain.invoke(in3)
    plan3 = parse_json(raw3)
    print(f"Turn 3 Dish: {plan3['personalized_recipe']['title']} | Servings: {plan3['personalized_recipe']['servings']} | Total: ${plan3['estimated_total']:.2f}")

    assert plan3["personalized_recipe"]["servings"] == 6, "Failed: Servings did not update to 6."
    assert plan3["estimated_total"] >= plan2["estimated_total"], "Failed: Grocery total did not scale up for 6 servings."
    print("\nPASSED: Multi-turn iterative refinements and grocery recalculation!")

if __name__ == "__main__":
    test_routing_logic()
    test_iterative_refinements()