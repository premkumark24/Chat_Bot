
# app.py
import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime
import os

DATA_DIR = "data"
RESTAURANTS_CSV = os.path.join(DATA_DIR, "restaurants.csv")
MENU_CSV = os.path.join(DATA_DIR, "menu.csv")
ORDERS_CSV = os.path.join(DATA_DIR, "orders.csv")

st.set_page_config(page_title="Food Delivery Chatbot", layout="wide")

@st.cache_data
def load_data():
    restaurants = pd.read_csv(RESTAURANTS_CSV)
    menu = pd.read_csv(MENU_CSV)
    # ensure orders file exists
    if not os.path.exists(ORDERS_CSV):
        with open(ORDERS_CSV, "w", encoding="utf-8") as f:
            f.write("order_id,order_time,customer_name,items,total_amount,status\n")
    orders = pd.read_csv(ORDERS_CSV)
    return restaurants, menu, orders

restaurants, menu, orders = load_data()

if "cart" not in st.session_state:
    st.session_state.cart = []  # list of (menu_id, qty)
if "messages" not in st.session_state:
    st.session_state.messages = []
if "order_sim" not in st.session_state:
    st.session_state.order_sim = {}

# --- helper functions ---
def bot_reply(user_text):
    text = user_text.lower().strip()
    # very simple rule-based replies
    if any(g in text for g in ["hi", "hello", "hey"]):
        return "Hello! 👋 I can help you search restaurants, view menus, add items to cart and place orders. Type 'browse' to see restaurants or 'search <term>' to search."
    if "browse" in text or "restaurants" in text:
        return "Showing restaurants. Use filters on the left or search by cuisine/name."
    if text.startswith("search "):
        return f"Searching for '{text[7:]}'. The results are on the left."
    if "cart" in text:
        return show_cart_summary()
    if "checkout" in text:
        return "To checkout, fill the checkout form on the right and click 'Place order'."
    if "status" in text:
        return check_order_status_prompt()
    # fallback
    return "Sorry, I didn't understand that. Try: 'browse', 'search <term>', 'cart', 'checkout', or 'status <order_id>'."

def show_cart_summary():
    if not st.session_state.cart:
        return "Your cart is empty. Add items from a restaurant menu."
    lines = []
    total = 0
    for menu_id, qty in st.session_state.cart:
        row = menu[menu['menu_id'] == menu_id].iloc[0]
        lines.append(f"{row['item_name']} x{qty} — ₹{row['price']*qty}")
        total += row['price']*qty
    lines.append(f"Total: ₹{total}")
    return "\n".join(lines)

def check_order_status_prompt():
    return "To check order status type: status <order_id>. Example: status 1"

def add_to_cart(menu_id, qty=1):
    # if same menu item exists, increment
    for i,(mid,q) in enumerate(st.session_state.cart):
        if mid == menu_id:
            st.session_state.cart[i] = (mid, q+qty)
            st.experimental_rerun()
            return
    st.session_state.cart.append((menu_id, qty))
    st.rerun()


def remove_from_cart(menu_id):
    st.session_state.cart = [(m,q) for (m,q) in st.session_state.cart if m != menu_id]
    st.rerun()


def cart_total_amount():
    total = 0
    for menu_id, qty in st.session_state.cart:
        row = menu[menu['menu_id'] == menu_id].iloc[0]
        total += row['price'] * qty
    return total

def place_order(customer_name):
    total = cart_total_amount()
    # compute next order_id
    existing = pd.read_csv(ORDERS_CSV)
    if existing.empty:
        next_id = 1
    else:
        next_id = int(existing['order_id'].max()) + 1
    items_descr = ";".join([f"{int(menu_id)}x{int(qty)}" for menu_id, qty in st.session_state.cart])
    order_time = datetime.now().isoformat(sep=" ", timespec="seconds")
    status = "Placed"
    line = f'{next_id},"{order_time}","{customer_name}","{items_descr}",{total},{status}\n'
    with open(ORDERS_CSV, "a", encoding="utf-8") as f:
        f.write(line)
    # simulate progression
    st.session_state.order_sim[str(next_id)] = {"status_sequence": ["Placed", "Preparing", "Out for delivery", "Delivered"], "index": 0, "last_update": datetime.now()}
    st.session_state.cart = []
    return next_id

def simulate_progress(order_id):
    key = str(order_id)
    if key not in st.session_state.order_sim:
        return None
    sim = st.session_state.order_sim[key]
    # progress every time user checks (or you could use time difference)
    if sim["index"] < len(sim["status_sequence"])-1:
        sim["index"] += 1
    return sim["status_sequence"][sim["index"]]

# --- layout ---
st.title("🍽️ Food Delivery Chatbot (Streamlit)")

col1, col2, col3 = st.columns([2, 3, 2])

with col1:
    st.header("Search & Filters")
    city = st.selectbox("City", options=["Chennai"], index=0)
    cuisine_filter = st.text_input("Cuisine or name contains", value="")
    min_rating = st.slider("Min rating", 0.0, 5.0, 4.0, step=0.1)
    sort_by = st.selectbox("Sort by", options=["rating", "delivery_time_mins", "avg_cost_for_two"])
    if st.button("Apply filters"):
        st.session_state.messages.append(("user", f"search {cuisine_filter}"))
        st.session_state.messages.append(("bot", bot_reply(f"search {cuisine_filter}")))

    st.markdown("### Restaurants")
    # filter restaurants
    filtered = restaurants.copy()
    if cuisine_filter:
        filtered = filtered[filtered['cuisine'].str.lower().str.contains(cuisine_filter.lower()) | filtered['name'].str.lower().str.contains(cuisine_filter.lower())]
    filtered = filtered[filtered['rating'] >= min_rating]
    filtered = filtered.sort_values(by=sort_by, ascending=(sort_by!="rating"))
    for _, r in filtered.iterrows():
        with st.expander(f"{r['name']} — {r['cuisine']} — ⭐ {r['rating']} — ₹{r['avg_cost_for_two']}"):
            st.write(f"Delivery time: {r['delivery_time_mins']} mins")
            if st.button(f"View menu — {r['name']}", key=f"view_{r['restaurant_id']}"):
                st.session_state.selected_restaurant = int(r['restaurant_id'])
                st.experimental_rerun()

with col2:
    st.header("Chat / Bot")
    # chat messages
    for who, msg in st.session_state.messages:
        if who == "user":
            st.markdown(f"**You:** {msg}")
        else:
            st.markdown(f"**Bot:** {msg}")
    user_input = st.text_input("Type a message (examples: 'browse', 'search pizza', 'cart', 'checkout', 'status 1')", key="user_input")
    if st.button("Send"):
        if user_input:
            st.session_state.messages.append(("user", user_input))
            reply = bot_reply(user_input)
            st.session_state.messages.append(("bot", reply))
            # handle status command quickly
            if user_input.lower().startswith("status "):
                parts = user_input.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    oid = int(parts[1])
                    new_status = simulate_progress(oid)
                    if new_status:
                        st.session_state.messages.append(("bot", f"Order {oid} status: {new_status}"))
                    else:
                        st.session_state.messages.append(("bot", f"Order {oid} not found or not simulated."))
            st.experimental_rerun()

    st.markdown("---")
    st.markdown("**Selected restaurant / Menu**")
    sel = st.session_state.get("selected_restaurant", None)
    if sel is None:
        st.info("Select a restaurant from the left to view its menu.")
    else:
        r = restaurants[restaurants['restaurant_id'] == sel].iloc[0]
        st.subheader(r['name'])
        rmenu = menu[menu['restaurant_id'] == sel]
        for _, item in rmenu.iterrows():
            col_a, col_b = st.columns([5,1])
            with col_a:
                st.write(f"**{item['item_name']}** — {item['category']} — ₹{item['price']} {'(veg)' if item.get('veg', False) else ''}")
            with col_b:
                if st.button("Add", key=f"add_{item['menu_id']}"):
                    add_to_cart(int(item['menu_id']), qty=1)

with col3:
    st.header("Cart & Checkout")
    if not st.session_state.cart:
        st.info("Cart is empty")
    else:
        cart_df = []
        for menu_id, qty in st.session_state.cart:
            item = menu[menu['menu_id'] == menu_id].iloc[0]
            cart_df.append({"item": item['item_name'], "qty": int(qty), "price": item['price'], "subtotal": int(item['price']*qty)})
        df = pd.DataFrame(cart_df)
        st.dataframe(df)
        st.markdown(f"**Total: ₹{cart_total_amount()}**")
        # remove item
        for menu_id, qty in st.session_state.cart:
            if st.button(f"Remove {menu[menu['menu_id']==menu_id].iloc[0]['item_name']}", key=f"rm_{menu_id}"):
                remove_from_cart(menu_id)

    st.markdown("---")
    st.subheader("Place order")
    name = st.text_input("Your name", key="name")
    if st.button("Place order"):
        if not st.session_state.cart:
            st.warning("Add items to cart first.")
        elif not name:
            st.warning("Enter your name.")
        else:
            oid = place_order(name)
            st.success(f"Order placed! Your order id: {oid}")
            st.session_state.messages.append(("bot", f"Order {oid} placed successfully. Use 'status {oid}' to check progress."))

    st.markdown("---")
    st.subheader("Check order status")
    status_order_id = st.text_input("Order ID to check", key="status_oid")
    if st.button("Check status"):
        if status_order_id and status_order_id.isdigit():
            oid = int(status_order_id)
            new_status = simulate_progress(oid)
            if new_status:
                st.info(f"Order {oid} status: {new_status}")
            else:
                st.warning("Order not found or not simulated.")
        else:
            st.warning("Enter a numeric order id.")

st.markdown("---")
st.caption("This is a demo app. For real production you'd integrate an auth system, payment gateway, maps, and a backend DB.")
