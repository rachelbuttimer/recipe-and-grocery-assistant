import html
import json
import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI
from backend.prompt_engine import build_prompt_input, get_prompt_template

# initialize session memory on first load
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

if "current_plan" not in st.session_state:
    st.session_state.current_plan = None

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

spacer_col, recipe_col, spacer_col, groceries_col, spacer_col = st.columns([0.5, 2, 1, 2, 0.5])
plan = st.session_state.get("current_plan")

# recipe on notebook paper
with recipe_col:
    if plan and "personalized_recipe" in plan:
        recipe = plan["personalized_recipe"]
        ingredients_html = "".join(f"<li>{item}</li>" for item in recipe.get("ingredients", []))
        directions_html = "".join(f"<li>{step}</li>" for step in recipe.get("directions", []))

        st.markdown(f"""
            <div class="notebook-page">
                <div class="paper-title">{recipe.get("title", "Personalized Recipe")}</div>
                <p><b>Prep time:</b> {recipe.get("prep_time", "--")} | <b>Cook time:</b> {recipe.get("cook_time", "--")} | <b>Servings:</b> {recipe.get("servings", "--")}</p>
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
    if plan:
        pantry_used = ", ".join(plan.get("pantry_items_used", [])) or "None"
        grocery_items = plan.get("grocery_items_to_buy", [])
        if grocery_items:
            groceries_html = "".join(
                f'<label class="grocery-item"><input type="checkbox"><span>{html.escape(str(g.get("item", "")))} — <b>${float(g.get("estimated_cost", 0)):.2f}</b></span></label>'
                for g in grocery_items
            )
        else:
            groceries_html = "<p style='margin: 0;'>Nothing to buy; you already have everything!</p>"

        total = float(plan.get("estimated_total", 0.0))

        st.markdown(f"""
            <div class="ripped-paper">
                <div class="paper-title">Grocery List</div>
                <p style="margin: 0 0 10px 0;"><b>From your pantry:</b> {pantry_used}</p>
                <p style="margin: 0 0 6px 0;"><b>Items to buy:</b></p>
                <ul style="list-style-type: '☐ '; margin: 0; padding-left: 20px;">{groceries_html}</ul>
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

llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite", temperature=0.2)
chain = get_prompt_template() | llm | StrOutputParser()
user_prompt = st.chat_input("Ask for a recipe, paste a URL, or refine a previous request", max_chars=1000)

if user_prompt:
    with st.spinner("Updating your recipe and grocery list..."):
        # build profile + RAG/URL context
        inputs = build_prompt_input(user_prompt)
        inputs["chat_history"] = st.session_state.chat_history
        # invoke Gemini with full conversation history
        raw_response = chain.invoke(inputs)

        # save turn to session memory
        st.session_state.chat_history.append(HumanMessage(content=user_prompt))
        st.session_state.chat_history.append(AIMessage(content=raw_response))

        # parse JSON for the recipe/grocery cards
        clean_json = raw_response.strip().removeprefix("```json").removesuffix("```").strip()
        st.session_state.current_plan = json.loads(clean_json)

    formatted_messages = get_prompt_template().format_messages(**inputs)
    token_count = llm.get_num_tokens_from_messages(formatted_messages)

    st.caption(f"Input received: {len(user_prompt)} characters ({token_count:,} total prompt tokens)")
