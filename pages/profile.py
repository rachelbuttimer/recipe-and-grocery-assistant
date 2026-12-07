import streamlit as st
from backend import db

if "editing_profile" not in st.session_state:
  st.session_state.editing_profile = False

profile = db.get_user_profile()
saved_kitchen_equipment = profile.get("kitchen_equipment", []) if profile else []
saved_pantry_ingredients = profile.get("pantry_ingredients", []) if profile else []
saved_dietary_restrictions = profile.get("dietary_restrictions", []) if profile else []
saved_weekly_budget = profile.get("weekly_budget", 0.0) if profile else 0.0

# view profile
if not st.session_state.editing_profile:
    st.title("Your Profile")

    if profile:
        st.write(
            f"**Kitchen Equipment:** {
                ', '.join(profile['kitchen_equipment']) if profile.get('kitchen_equipment') else 'none'
            }"
        )
        st.write(
            f"**Pantry Ingredients:** {
                ', '.join(profile['pantry_ingredients']) if profile.get('pantry_ingredients') else 'none'
            }"
        )
        st.write(
            f"**Dietary Restrictions:** {
                ', '.join(profile['dietary_restrictions']) if profile.get('dietary_restrictions') else 'none'
            }"
        )
        st.write(f"**Weekly Budget:** ${profile['weekly_budget']:.2f}")

    if st.button("Edit profile"):
        st.session_state.editing_profile = True
        st.rerun()

# edit profile
else:
    if st.button("Back"):
        st.session_state.editing_profile = False
        st.rerun()

    st.title("Edit Profile")
    
    catalog = db.get_catalog_options()
    kitchen_equipment_options = catalog["equipment"]
    pantry_by_category = catalog["pantry"]
    dietary_restriction_options = [
        "dairy free", "gluten free", "lactose free", "low fodmap", "nut free", "vegan", "vegetarian", "low sugar", "zero sugar"
    ]
    weekly_budget_options = ["$25", "$50", "$75", "$100", "$125", "$150", "$200", "$300", "$400", "$500"]

    kitchen_equipment = st.pills(
        "What kitchen equipment do you have?", 
        kitchen_equipment_options, 
        default=[item for item in saved_kitchen_equipment if item in kitchen_equipment_options], 
        selection_mode="multi", 
        key="edit_kitchen_equipment"
    ) or []

    pantry_ingredients = []

    st.write("<small>What pantry ingredients do you have?</small>", unsafe_allow_html=True)
    with st.container(border=True):
        for category, options in pantry_by_category.items():
            selected = st.pills(
                category,
                options,
                default=[x for x in saved_pantry_ingredients if x in options],
                selection_mode="multi",
                key=f"edit_pantry_{category}",
            ) or []
            pantry_ingredients.extend(selected)

    dietary_restrictions = st.pills(
        "What dietary restrictions do you have?",
        dietary_restriction_options, 
        default=[item for item in saved_dietary_restrictions if item in dietary_restriction_options],
        selection_mode="multi",
        key="edit_dietary_restrictions"
    ) or []

    weekly_budget_label = f"${int(saved_weekly_budget)}" if saved_weekly_budget else None
    weekly_budget = st.pills(
        "What is your weekly budget?", 
        weekly_budget_options, 
        default=weekly_budget_label if weekly_budget_label in weekly_budget_options else None,
        selection_mode="single",
        key="edit_weekly_budget"
    ) or []
    weekly_budget_float = float(str(weekly_budget).replace("$", "").strip()) if weekly_budget else 0.0

    if st.button("Save profile"):
        db.save_user_profile(kitchen_equipment, pantry_ingredients, dietary_restrictions, weekly_budget_float)
        st.session_state.editing_profile = False
        st.rerun()

