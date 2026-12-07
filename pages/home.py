import html
import json
import uuid
import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI
from backend import db
from backend.prompt_engine import build_prompt_input, get_prompt_template

db.init_db()

# initialize session memory on first load
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

if "current_plan" not in st.session_state:
    st.session_state.current_plan = None

# initialize from SQLite
if "saved_recipes" not in st.session_state:
    st.session_state.saved_recipes = db.get_all_saved_recipes()

if "active_recipe_id" not in st.session_state:
    existing_ids = list(st.session_state.saved_recipes.keys())
    st.session_state.active_recipe_id = existing_ids[-1] if existing_ids else None

st.set_page_config(layout="wide")

icon_col, title_col = st.columns([1, 10], vertical_alignment="center")

with icon_col:
    st.image("assets/egg_chef.jpg", width=200)

with title_col:
    st.title("Recipe & Grocery Assistant")

# embedded css and svg paper filters
st.html("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Oregano:ital@0;1&display=swap');

        /* paper texture using single-line svg data uri */
        :root {
            --paper-wrinkle-texture: url("data:image/svg+xml;utf8,%3Csvg viewBox='0 0 250 250' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noiseFilter'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.04' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix type='matrix' values='1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 0.07 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noiseFilter)'/%3E%3C/svg%3E");
        }

        /* lined notebook paper */
        .notebook-page {
            position: relative;
            background-color: ##f5f3f0;
            background-image: 
                var(--paper-wrinkle-texture),
                /* crease shading */
                linear-gradient(
                    135deg, rgba(255,255,255,0.4) 0%, 
                    rgba(0,0,0,0.02) 40%, 
                    rgba(0,0,0,0.06) 50%, 
                    rgba(255,255,255,0.2) 60%
                ),
                /* vertical red margin */
                linear-gradient(90deg, transparent 48px, #f28b9f 48px, #f28b9f 50px, transparent 50px),
                /* horizontal blue ruled lines */
                linear-gradient(#bcd2e8 1px, transparent 1px);
            background-size: auto, 100% 100%, 100% 100%, 100% 30px;
            line-height: 30px;
            padding: 32px 24px 30px 62px;
            border-radius: 2px 8px 8px 3px;
            box-shadow:
                0 1px 3px rgba(0,0,0,0.12),
                4px 8px 18px rgba(0,0,0,0.14),
                inset 0 0 60px rgba(220, 205, 175, 0.35);
            border: 1px solid #e2dac9;
            font-family: 'Oregano', cursive;
            font-size: 1.15rem;
            color: #2b2b2b;
            min-height: 480px;
        }

        /* ripped paper */
        .ripped-paper {
            position: relative;
            background-color: ##f5f3f0;
            background-image: 
                var(--paper-wrinkle-texture),
                /* diagonal wrinkle shadows and crumple highlights */
                linear-gradient(115deg, rgba(255,255,255,0.7) 0%, rgba(0,0,0,0.03) 25%, rgba(255,255,255,0.4) 50%, rgba(0,0,0,0.04) 75%),
                /* vertical pink/red legal pad margin */
                linear-gradient(90deg, transparent 38px, rgba(240, 130, 130, 0.45) 38px, rgba(240, 130, 130, 0.45) 39px, transparent 39px),
                /* faint horizontal writing lines across the entire sheet */
                linear-gradient(rgba(215, 205, 175, 0.4) 1px, transparent 1px);
            background-size: auto, 100% 100%, 100% 100%, 100% 28px;
            line-height: 28px;
            padding: 34px 22px 34px 48px;
            font-family: 'Oregano', cursive;
            font-size: 1.15rem;
            color: #2e2e2e;
            min-height: 480px;
            /* organic, varied tears across top and bottom */
            clip-path: polygon(
                0% 16px, 3% 4px, 7% 17px, 11% 3px, 15% 15px, 19% 5px, 24% 18px, 28% 2px, 
                33% 14px, 38% 6px, 42% 16px, 47% 3px, 52% 17px, 57% 5px, 62% 15px, 67% 2px, 
                72% 16px, 77% 4px, 82% 18px, 87% 3px, 92% 15px, 96% 5px, 100% 14px,
                100% calc(100% - 15px), 96% calc(100% - 3px), 91% calc(100% - 14px), 86% calc(100% - 4px),
                81% calc(100% - 16px), 76% calc(100% - 2px), 70% calc(100% - 15px), 64% calc(100% - 5px),
                58% calc(100% - 17px), 52% calc(100% - 3px), 46% calc(100% - 14px), 40% calc(100% - 6px),
                34% calc(100% - 16px), 28% calc(100% - 2px), 22% calc(100% - 15px), 16% calc(100% - 4px),
                10% calc(100% - 17px), 5% calc(100% - 3px), 0% calc(100% - 13px)
            );
            filter: drop-shadow(2px 6px 14px rgba(0, 0, 0, 0.15));
        }

        /* notebook binder punch holes along the left margin */
        .notebook-page::before {
            content: '';
            position: absolute;
            left: 14px;
            top: 24px;
            bottom: 20px;
            width: 14px;
            background-image: radial-gradient(circle 6px at 7px 7px, #fafafa 90%, transparent 95%);
            background-size: 14px 70px;
        }

        .paper-title {
            font-size: 1.25rem;
            font-weight: bold;
            margin-bottom: 14px;
            background-image: linear-gradient(to right, #6e6e6e 50%, transparent 50%);
            background-position: bottom;
            background-size: 15px 1.5px;
            background-repeat: repeat-x;
            padding-bottom: 6px;
            padding-bottom: 6px;
            letter-spacing: 0.5px;
        }

        .grocery-item {
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 6px;
            cursor: pointer;
            user-select: none;
        }

        .grocery-item input[type="checkbox"] {
            accent-color: #4a6b53;
            width: 16px;
            height: 16px;
            cursor: pointer;
        }

        .grocery-item input[type="checkbox"]:checked + span {
            text-decoration: line-through;
            color: #8c8577;
            opacity: 0.75;
        }
    </style>
""")

# initialize multi-recipe session storage
if "saved_recipes" not in st.session_state:
    st.session_state.saved_recipes = {}

if "active_recipe_id" not in st.session_state:
    st.session_state.active_recipe_id = None

active_recipe = st.session_state.saved_recipes.get(st.session_state.active_recipe_id)
llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite", temperature=0.2)
chain = get_prompt_template() | llm | StrOutputParser()
user_prompt = st.chat_input("Ask for a recipe, paste a URL, or refine a previous request", max_chars=1000)
MAX_PROMPT_TOKENS = 8000

if user_prompt:
    with st.spinner("Updating your recipe and grocery list..."):
        try:
            current_history = active_recipe["chat_history"] if active_recipe else []
            has_history = len(current_history) > 0

            # build profile + RAG/URL context
            inputs = build_prompt_input(user_prompt, has_history=has_history)
            inputs["chat_history"] = current_history

            # calculate token count for the full assembled payload before invoking
            formatted_messages = get_prompt_template().format_messages(**inputs)
            token_count = llm.get_num_tokens_from_messages(formatted_messages)

            # invoke Gemini with this recipe's conversation history
            raw_response = chain.invoke(inputs)
            clean_json = raw_response.strip().removeprefix("```json").removesuffix("```").strip()
            parsed_plan = json.loads(clean_json)

            # use exact math so estimated_total never disagrees with itemized costs
            grocery_items = parsed_plan.get("grocery_items_to_buy", [])
            true_total = round(sum(float(item.get("estimated_cost", 0.0)) for item in grocery_items), 2)
            parsed_plan["estimated_total"] = true_total
            budget_val = float(parsed_plan.get("weekly_budget", 0.0))

            if budget_val > 0:
                parsed_plan["within_budget"] = true_total <= budget_val

            discovered = parsed_plan.get("discovered_options", {})
            
            db.add_catalog_options(new_ingredients=discovered.get("ingredients", []), new_equipment=discovered.get("equipment", []))
        except json.JSONDecodeError:
            st.error("The assistant returned an unexpected format. Please try submitting your request again.")
            st.stop()
        except Exception as e:
            st.error(f"Could not generate a response right now ({type(e).__name__}). Please check your connection or API key and try again.")
            st.stop()

        dish_title = parsed_plan.get("personalized_recipe", {}).get("title", "Untitled Recipe")

        if parsed_plan.get("is_new_dish") and active_recipe is not None:
            # leave the previous recipe untouched in saved_recipes and start a fresh entry
            new_id = str(uuid.uuid4())[:8]
            st.session_state.saved_recipes[new_id] = {"title": dish_title, "chat_history": [], "versions": [],}
            st.session_state.active_recipe_id = new_id
            active_recipe = st.session_state.saved_recipes[new_id]

        # if starting from nothing, create and auto-save a new recipe entry
        if active_recipe is None:
            new_id = str(uuid.uuid4())[:8]
            st.session_state.saved_recipes[new_id] = {"title": dish_title, "chat_history": [], "versions": [],}
            st.session_state.active_recipe_id = new_id
            active_recipe = st.session_state.saved_recipes[new_id]

        # update title, LLM history, UI version history, and token stats
        active_recipe["title"] = dish_title
        active_recipe["chat_history"].append(HumanMessage(content=user_prompt))
        active_recipe["chat_history"].append(AIMessage(content=raw_response))
        active_recipe["versions"].append({
            "prompt": user_prompt,
            "plan": parsed_plan,
            "tokens": token_count,
            "input_chars": len(user_prompt),
        })

        # save to SQLite so it persists across reloads
        db.upsert_saved_recipe(
            recipe_id=st.session_state.active_recipe_id,
            title=active_recipe["title"],
            chat_history=active_recipe["chat_history"],
            versions=active_recipe["versions"],
        )

        # automatically select the newly added version on rerun
        newest_idx = len(active_recipe["versions"]) - 1
        newest_prompt = active_recipe["versions"][newest_idx]["prompt"]
        newest_label = f"v{newest_idx + 1}: {newest_prompt[:30]}{'...' if len(newest_prompt) > 30 else ''}"
        st.session_state[f"ver_pills_{st.session_state.active_recipe_id}"] = newest_label

        st.rerun()

# saved recipes tab bar
if st.session_state.saved_recipes:
    st.caption("Saved Recipes")
    recipe_items = list(st.session_state.saved_recipes.items())

    # create columns for each saved recipe tab + 1 column for '+ New Recipe'
    tab_cols = st.columns([2] * len(recipe_items) + [1.5], gap="small")

    for idx, (rec_id, rec_data) in enumerate(recipe_items):
        with tab_cols[idx]:
            btn_col, del_col = st.columns([5, 1], gap="small")
            is_active = rec_id == st.session_state.active_recipe_id
            short_title = rec_data["title"][:22] + ("..." if len(rec_data["title"]) > 22 else "")

            with btn_col:
                if st.button(
                    short_title,
                    key=f"select_{rec_id}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                ):
                    st.session_state.active_recipe_id = rec_id
                    st.rerun()

            with del_col:
                if st.button("✕", key=f"del_{rec_id}", help=f"Delete {rec_data['title']}"):
                    db.delete_saved_recipe(rec_id)
                    del st.session_state.saved_recipes[rec_id]
                    if st.session_state.active_recipe_id == rec_id:
                        remaining = list(st.session_state.saved_recipes.keys())
                        st.session_state.active_recipe_id = remaining[-1] if remaining else None
                    st.rerun()

    with tab_cols[-1]:
        if st.button("＋ New Recipe", use_container_width=True):
            # current recipe is already saved in saved_recipes; opening a blank canvas auto-saves it
            st.session_state.active_recipe_id = None
            st.rerun()

# UI versioning bar (for the currently active recipe)
active_plan = None
active_recipe = st.session_state.saved_recipes.get(st.session_state.active_recipe_id)

if active_recipe and active_recipe["versions"]:
    versions = active_recipe["versions"]
    version_labels = [
        f"v{i + 1}: {v['prompt'][:30]}{'...' if len(v['prompt']) > 30 else ''}"
        for i, v in enumerate(versions)
    ]

    selected_ver = st.pills(
        "Iteration Version",
        options=version_labels,
        default=version_labels[-1],
        key=f"ver_pills_{st.session_state.active_recipe_id}",
        label_visibility="collapsed",
    )

    ver_idx = version_labels.index(selected_ver) if selected_ver else -1
    selected_entry = versions[ver_idx]
    active_plan = selected_entry["plan"]

    # display character and token usage for this turn
    tokens = selected_entry.get("tokens", 0)
    chars = selected_entry.get("input_chars", 0)
    pct_used = (tokens / MAX_PROMPT_TOKENS) * 100
    st.caption(f"Input: {chars:,} chars | Full context: {tokens:,} / {MAX_PROMPT_TOKENS:,} tokens ({pct_used:.1f}%)")

    # AI assistant response note (summarizes changes or answers cooking questions)
    ai_msg = active_plan.get("assistant_message", "Your recipe and grocery list are ready below.")
    safe_ai_msg = ai_msg.replace("$", r"\$")
    with st.chat_message("assistant", avatar="assets/egg_chef.jpg"):
        st.markdown(safe_ai_msg)

_, recipe_col, _, groceries_col, _ = st.columns([0.2, 2, 0.2, 2, 0.2])

# recipe on notebook paper
with recipe_col:
    if active_plan and "personalized_recipe" in active_plan:
        recipe = active_plan["personalized_recipe"]
        ingredients_html = "".join(f"<li>{html.escape(str(item))}</li>" for item in recipe.get("ingredients", []))
        directions_html = "".join(f"<li>{html.escape(str(step))}</li>" for step in recipe.get("directions", []))

        st.markdown(f"""
            <div class="notebook-page">
                <div class="paper-title">{html.escape(str(recipe.get("title", "Personalized Recipe")))}</div>
                <p><b>Prep time:</b> {html.escape(str(recipe.get("prep_time", "--")))} | <b>Cook time:</b> {html.escape(str(recipe.get("cook_time", "--")))} | <b>Servings:</b> {html.escape(str(recipe.get("servings", "--")))}</p>
                <p><b>Ingredients:</b></p>
                <ul>{ingredients_html}</ul>
                <p><b>Directions:</b></p>
                <ol>{directions_html}</ol>
            </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
            <div class="notebook-page">
                <div class="paper-title">Personalized Recipe</div>
                <p>Your personalized recipe will appear here.</p>
            </div>
        """, unsafe_allow_html=True)

# groceries on ripped page
with groceries_col:
    if active_plan:
        pantry_used = html.escape(", ".join(active_plan.get("pantry_items_used", [])) or "None")
        grocery_items = active_plan.get("grocery_items_to_buy", [])
        if grocery_items:
            groceries_html = "".join(
                f'<label class="grocery-item"><input type="checkbox"><span>{html.escape(str(g.get("item", "")))} — <b>${float(g.get("estimated_cost", 0)):.2f}</b></span></label>'
                for g in grocery_items
            )
        else:
            groceries_html = "<p style='margin: 0;'>Nothing to buy; you already have everything!</p>"

        total = float(active_plan.get("estimated_total", 0.0))
        budget = float(active_plan.get("weekly_budget", 0.0))
        within_budget = active_plan.get("within_budget", True)

        if budget > 0 and not within_budget:
            budget_status_html = (
                f"<p style='color: #b91c1c; font-weight: bold;'>"
                f"⚠️ Over Budget: ${total:.2f} / ${budget:.2f} (+${total - budget:.2f})"
                f"</p>"
            )
        elif budget > 0:
            budget_status_html = f"<p style='color: #15803d;'><b>Within Budget:</b> ${total:.2f} / ${budget:.2f}</p>"
        else:
            budget_status_html = f"<p><b>Estimated Total:</b> ${total:.2f} <i>(No budget set)</i></p>"

        st.markdown(f"""
            <div class="ripped-paper">
                <div class="paper-title">Grocery List</div>
                <p style="margin: 0 0 10px 0;"><b>From your pantry:</b> {pantry_used}</p>
                <p style="margin: 0 0 6px 0;"><b>Items to buy:</b></p>
                <div style="margin: 0; padding-left: 4px;">{groceries_html}</div>
                <div style="margin-top: 28px; border-top: 1px dashed #c4baa4; padding-top: 8px;">
                    <p style="margin: 0;"><b>Estimated total:</b> ${total:.2f}</p>
                </div>
            </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
            <div class="ripped-paper">
                <div class="paper-title">Grocery List</div>
                <p>Your grocery list will appear here.</p>
            </div>
        """, unsafe_allow_html=True)
