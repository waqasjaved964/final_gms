import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import json
import os
import re
import speech_recognition as sr
from audio_recorder_streamlit import audio_recorder
from pydub import AudioSegment
import tempfile
from PIL import Image
import pytesseract
from pdf2image import convert_from_bytes
import warnings
import io

# Suppress warnings
warnings.filterwarnings("ignore")

# Configure Tesseract path for different environments
try:
    # For Windows development
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
except:
    try:
        # Alternative path
        pytesseract.pytesseract.tesseract_cmd = r'C:\Users\HP\AppData\Local\Programs\Tesseract-OCR\tesseract.exe'
    except:
        st.warning("Tesseract OCR not found. Install it for invoice processing.")

# Page config
st.set_page_config(
    page_title="Grocery Expense Tracker",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #2E7D32;
        text-align: center;
        font-weight: bold;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        text-align: center;
        color: #666;
        font-size: 0.9rem;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
    .budget-card {
        background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
    .success-card {
        background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
    .warning-card {
        background: linear-gradient(135deg, #f5576c 0%, #f093fb 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
    .stButton>button {
        background-color: #4CAF50;
        color: white;
        border-radius: 8px;
        padding: 0.5rem 2rem;
        font-weight: bold;
    }
    .pending-item {
        background-color: #fff3cd;
        border-left: 4px solid #ffc107;
        padding: 1rem;
        border-radius: 8px;
        margin-bottom: 0.5rem;
    }
    .transaction-item {
        background-color: #f8f9fa;
        border-left: 4px solid #4CAF50;
        padding: 1rem;
        border-radius: 8px;
        margin-bottom: 0.5rem;
        transition: all 0.3s ease;
    }
    .transaction-item:hover {
        background-color: #e9ecef;
        transform: translateX(5px);
    }
    .developer-footer {
        text-align: center;
        color: #666;
        font-size: 0.9rem;
        padding: 2rem;
        border-top: 1px solid #e0e0e0;
        margin-top: 2rem;
    }
    .audio-recorder {
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'transactions' not in st.session_state:
    st.session_state.transactions = []
if 'budget' not in st.session_state:
    st.session_state.budget = 50000
if 'pending_items' not in st.session_state:
    st.session_state.pending_items = []
if 'invoice_items' not in st.session_state:
    st.session_state.invoice_items = []

# Pakistani grocery items with categories
GROCERY_ITEMS = {
    'wheat flour': {'urdu': 'آٹا', 'aliases': ['atta', 'aata', 'flour'], 'unit': 'kg', 'emoji': '🌾',
                    'category': 'Staples'},
    'rice': {'urdu': 'چاول', 'aliases': ['chawal', 'basmati'], 'unit': 'kg', 'emoji': '🍚', 'category': 'Staples'},
    'sugar': {'urdu': 'چینی', 'aliases': ['cheeni', 'chini'], 'unit': 'kg', 'emoji': '🧂', 'category': 'Staples'},
    'cooking oil': {'urdu': 'تیل', 'aliases': ['oil', 'tel', 'ghee'], 'unit': 'liter', 'emoji': '🛢️',
                    'category': 'Staples'},
    'milk': {'urdu': 'دودھ', 'aliases': ['doodh', 'dudh'], 'unit': 'liter', 'emoji': '🥛', 'category': 'Dairy'},
    'eggs': {'urdu': 'انڈے', 'aliases': ['anday', 'egg', 'anda'], 'unit': 'dozen', 'emoji': '🥚', 'category': 'Dairy'},
    'chicken': {'urdu': 'مرغی', 'aliases': ['murgi', 'murghi', 'broiler'], 'unit': 'kg', 'emoji': '🍗',
                'category': 'Meat'},
    'beef': {'urdu': 'گائے کا گوشت', 'aliases': ['gosht', 'meat', 'gai'], 'unit': 'kg', 'emoji': '🥩',
             'category': 'Meat'},
    'tomatoes': {'urdu': 'ٹماٹر', 'aliases': ['tamatar', 'tomato'], 'unit': 'kg', 'emoji': '🍅',
                 'category': 'Vegetables'},
    'onions': {'urdu': 'پیاز', 'aliases': ['piaz', 'pyaz', 'onion'], 'unit': 'kg', 'emoji': '🧅',
               'category': 'Vegetables'},
    'potatoes': {'urdu': 'آلو', 'aliases': ['aloo', 'alu', 'potato'], 'unit': 'kg', 'emoji': '🥔',
                 'category': 'Vegetables'},
    'bread': {'urdu': 'ڈبل روٹی', 'aliases': ['double roti', 'roti'], 'unit': 'piece', 'emoji': '🍞',
              'category': 'Bakery'},
    'tea': {'urdu': 'چائے', 'aliases': ['chai', 'chaey'], 'unit': 'packet', 'emoji': '🍵', 'category': 'Beverages'},
    'salt': {'urdu': 'نمک', 'aliases': ['namak'], 'unit': 'kg', 'emoji': '🧂', 'category': 'Staples'},
    'lentils': {'urdu': 'دال', 'aliases': ['daal', 'dal', 'lentil'], 'unit': 'kg', 'emoji': '🫘', 'category': 'Staples'},
    'butter': {'urdu': 'مکھن', 'aliases': ['makhan'], 'unit': 'kg', 'emoji': '🧈', 'category': 'Dairy'},
    'cheese': {'urdu': 'پنیر', 'aliases': ['paneer'], 'unit': 'kg', 'emoji': '🧀', 'category': 'Dairy'},
    'bananas': {'urdu': 'کیلے', 'aliases': ['kelay', 'banana'], 'unit': 'dozen', 'emoji': '🍌', 'category': 'Fruits'},
    'apples': {'urdu': 'سیب', 'aliases': ['saib', 'apple'], 'unit': 'kg', 'emoji': '🍎', 'category': 'Fruits'},
}

# File paths
DATA_FILE = 'transactions.json'
BUDGET_FILE = 'budget.json'


def load_data():
    """Load transactions from file"""
    try:
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                st.session_state.transactions = json.load(f)
        if os.path.exists(BUDGET_FILE):
            with open(BUDGET_FILE, 'r') as f:
                st.session_state.budget = json.load(f).get('budget', 50000)
    except Exception as e:
        st.session_state.transactions = []
        st.session_state.budget = 50000


def save_data():
    """Save transactions to file"""
    try:
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(st.session_state.transactions, f, ensure_ascii=False, indent=2)
        with open(BUDGET_FILE, 'w') as f:
            json.dump({'budget': st.session_state.budget}, f)
    except Exception as e:
        st.error(f"Error saving data: {str(e)}")


def convert_audio_format(audio_bytes, target_format='wav'):
    """Convert audio to WAV format if needed"""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix='.webm') as tmp_input:
            tmp_input.write(audio_bytes)
            input_path = tmp_input.name

        audio = AudioSegment.from_file(input_path)

        with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as tmp_output:
            audio.export(tmp_output.name, format='wav')
            with open(tmp_output.name, 'rb') as f:
                wav_bytes = f.read()

        os.unlink(input_path)
        os.unlink(tmp_output.name)

        return wav_bytes
    except Exception as e:
        st.error(f"Audio conversion error: {str(e)}")
        return audio_bytes


def parse_voice_text(text):
    """Enhanced parser to extract items, quantities, and prices from voice input"""
    text = text.lower().strip()
    items = []

    number_words = {
        'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
        'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
        'half': 0.5, 'quarter': 0.25
    }

    words = text.split()
    for i, word in enumerate(words):
        if word in number_words:
            words[i] = str(number_words[word])
    text = ' '.join(words)

    patterns = [
        r'(\d+\.?\d*)\s*(kg|kilogram|liter|litre|dozen|piece|packet|bottle)?\s*([a-z\s]+?)\s+(\d+)\s*(rupees|rs|rp|rps)',
        r'([a-z\s]+?)\s+(\d+\.?\d*)\s*(kg|kilogram|liter|litre|dozen|piece|packet|bottle)?\s+(\d+)\s*(rupees|rs|rp|rps)',
        r'(\d+\.?\d*)\s*(kg|kilogram|liter|litre|dozen|piece|packet|bottle)?\s*([a-z\s]+?)\s+for\s+(\d+)',
        r'([a-z\s]+?)\s+(\d+)\s*(rupees|rs|rp|rps)',
    ]

    for pattern in patterns:
        matches = re.findall(pattern, text)
        for match in matches:
            if len(match) >= 4:
                try:
                    if 'for' in pattern:
                        quantity_str, unit, item_name, price_str = match[:4]
                    elif pattern.startswith('([a-z') and 'rupees' in pattern:
                        item_name, price_str = match[0], match[1]
                        quantity_str, unit = "1", "piece"
                    else:
                        quantity_str, unit, item_name, price_str, _ = match[:5]

                    quantity = float(quantity_str)
                    price = float(price_str)

                    item_name = item_name.strip()

                    if not unit or unit == '':
                        unit = 'piece'
                    elif unit in ['kg', 'kilogram']:
                        unit = 'kg'
                    elif unit in ['liter', 'litre']:
                        unit = 'liter'
                    elif unit == 'dozen':
                        unit = 'dozen'
                    else:
                        unit = unit

                    matched_item = None
                    item_data = None

                    for item_key, data in GROCERY_ITEMS.items():
                        all_names = [item_key] + data['aliases']
                        for name in all_names:
                            if name in item_name:
                                matched_item = item_key
                                item_data = data
                                break
                        if matched_item:
                            break

                    if matched_item:
                        items.append({
                            'name': matched_item.title(),
                            'quantity': quantity,
                            'unit': unit,
                            'price': price,
                            'emoji': item_data['emoji'],
                            'category': item_data.get('category', 'Other')
                        })
                except ValueError:
                    continue

    if not items:
        words = text.split()
        i = 0
        while i < len(words):
            word = words[i]
            for item_key, data in GROCERY_ITEMS.items():
                all_names = [item_key] + data['aliases']
                for name in all_names:
                    if name in word:
                        quantity = 1.0
                        price = 0.0

                        if i > 0 and words[i - 1].replace('.', '').isdigit():
                            quantity = float(words[i - 1])

                        if i + 1 < len(words) and words[i + 1].replace('.', '').isdigit():
                            price = float(words[i + 1])
                        elif i + 2 < len(words) and words[i + 2].replace('.', '').isdigit():
                            price = float(words[i + 2])

                        if price > 0:
                            items.append({
                                'name': item_key.title(),
                                'quantity': quantity,
                                'unit': data['unit'],
                                'price': price,
                                'emoji': data['emoji'],
                                'category': data.get('category', 'Other')
                            })
                        break
            i += 1

    return items


def transcribe_audio(audio_bytes, language='en-PK'):
    """Transcribe audio using Google Speech Recognition"""
    recognizer = sr.Recognizer()

    try:
        if not isinstance(audio_bytes, bytes):
            audio_bytes = audio_bytes.read()

        if audio_bytes[:4] != b'RIFF':
            audio_bytes = convert_audio_format(audio_bytes)

        with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as tmp_file:
            tmp_file.write(audio_bytes)
            tmp_path = tmp_file.name

        with sr.AudioFile(tmp_path) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio = recognizer.record(source)

        text = recognizer.recognize_google(audio, language=language, show_all=False)

        os.unlink(tmp_path)
        return text
    except sr.UnknownValueError:
        return "Could not understand audio"
    except sr.RequestError as e:
        return f"Error with speech recognition service: {str(e)}"
    except Exception as e:
        return f"Error processing audio: {str(e)}"


def add_transaction(items):
    """Add transaction to the list"""
    for item in items:
        transaction = {
            'date': datetime.now().strftime('%Y-%m-%d'),
            'time': datetime.now().strftime('%H:%M:%S'),
            'item': item['name'],
            'quantity': item['quantity'],
            'unit': item['unit'],
            'price': item['price'],
            'total': item['quantity'] * item['price'],
            'emoji': item['emoji'],
            'category': item.get('category', 'Other')
        }
        st.session_state.transactions.append(transaction)
    save_data()


def get_monthly_data():
    """Get current month's transactions"""
    current_month = datetime.now().strftime('%Y-%m')
    if st.session_state.transactions:
        df = pd.DataFrame(st.session_state.transactions)
        df['month'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m')
        return df[df['month'] == current_month]
    return pd.DataFrame()


def get_weekly_data():
    """Get current week's transactions"""
    if st.session_state.transactions:
        df = pd.DataFrame(st.session_state.transactions)
        df['date'] = pd.to_datetime(df['date'])
        start_date = datetime.now() - timedelta(days=datetime.now().weekday())
        end_date = start_date + timedelta(days=6)
        return df[(df['date'] >= start_date) & (df['date'] <= end_date)]
    return pd.DataFrame()


def get_category_spending(df):
    """Calculate spending by category"""
    if not df.empty and 'category' in df.columns:
        return df.groupby('category')['total'].sum().sort_values(ascending=False)
    return pd.Series()


def export_data():
    """Export transactions to CSV"""
    if st.session_state.transactions:
        df = pd.DataFrame(st.session_state.transactions)
        csv = df.to_csv(index=False)
        return csv
    return None


# Load data at startup
load_data()

# Header
st.markdown('<p class="main-header">🛒 Grocery Expense Tracker</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Developed by WAQAS JAVED - Voice Enabled</p>', unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.header("⚙️ Settings & Budget")

    # Budget Management
    st.subheader("💰 Budget Settings")
    new_budget = st.number_input(
        "Monthly Budget (Rs)",
        min_value=0,
        value=st.session_state.budget,
        step=1000
    )

    if st.button("Update Budget", use_container_width=True):
        st.session_state.budget = new_budget
        save_data()
        st.success("Budget updated!")

    st.divider()

    # Quick Stats
    st.subheader("📊 Quick Stats")
    monthly_df = get_monthly_data()
    weekly_df = get_weekly_data()

    total_spent_monthly = monthly_df['total'].sum() if not monthly_df.empty else 0
    total_spent_weekly = weekly_df['total'].sum() if not weekly_df.empty else 0
    remaining = st.session_state.budget - total_spent_monthly

    st.metric("Monthly Spent", f"Rs {total_spent_monthly:,.0f}")
    st.metric("Weekly Spent", f"Rs {total_spent_weekly:,.0f}")
    st.metric("Remaining", f"Rs {remaining:,.0f}")

    if remaining < 0:
        st.error("⚠️ Over Budget!")
    elif remaining < st.session_state.budget * 0.2:
        st.warning("⚠️ Low Budget Warning!")

# Main tabs
tab1, tab2, tab3, tab4 = st.tabs(["🎤 Voice Entry", "✍️ Manual Entry", "📋 Transactions", "📊 Analytics"])

# Tab 1: Voice Recording
with tab1:
    st.header("🎤 Voice Entry")
    st.info(
        "💡 **Tip:** Speak clearly! Examples: '2 kg rice 300 rupees', '1 liter milk 250 rupees', '1 dozen eggs 400 rupees'")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🎙️ Record Audio")

        # Voice recorder
        audio_bytes = audio_recorder(
            text="🎤 Click to Record",
            recording_color="#e74c3c",
            neutral_color="#3498db",
            icon_name="microphone",
            icon_size="2x",
            pause_threshold=3.0
        )

        if audio_bytes:
            st.audio(audio_bytes, format="audio/wav")

            if st.button("🎯 Process Recording", type="primary", use_container_width=True):
                with st.spinner("Processing your voice..."):
                    try:
                        text = transcribe_audio(audio_bytes, 'en-PK')

                        if text.startswith("Error") or text == "Could not understand audio":
                            st.error(f"❌ {text}")
                            st.info("🔊 Try speaking louder and clearer, or check your microphone permissions.")
                        else:
                            st.success(f"**🎯 Transcribed Text:** {text}")

                            items = parse_voice_text(text)

                            if items:
                                st.session_state.pending_items = items
                                st.success(f"✅ Found {len(items)} item(s)! Review below.")
                            else:
                                st.warning("No items detected. Try these examples:")
                                st.code("""
                                - "2 kg rice 300 rupees"
                                - "1 liter milk 250 rupees" 
                                - "1 dozen eggs 400 rupees"
                                - "1 kg chicken 600 rupees"
                                """)
                    except Exception as e:
                        st.error(f"Error processing audio: {str(e)}")

    with col2:
        st.subheader("📤 Upload Voice Note")

        uploaded_audio = st.file_uploader(
            "Upload audio file",
            type=['wav', 'mp3', 'ogg', 'm4a', 'webm'],
            help="Upload a voice recording of your grocery purchase"
        )

        if uploaded_audio:
            st.audio(uploaded_audio.read(), format="audio/wav")
            uploaded_audio.seek(0)

            if st.button("🎯 Process Uploaded Audio", type="primary", use_container_width=True):
                with st.spinner("Processing uploaded audio..."):
                    try:
                        audio_bytes = uploaded_audio.read()
                        text = transcribe_audio(audio_bytes, 'en-PK')

                        if text.startswith("Error") or text == "Could not understand audio":
                            st.error(f"❌ {text}")
                        else:
                            st.success(f"**🎯 Transcribed Text:** {text}")

                            items = parse_voice_text(text)

                            if items:
                                st.session_state.pending_items = items
                                st.success(f"✅ Found {len(items)} item(s)! Review below.")
                            else:
                                st.warning("No items detected. Try a clearer recording.")
                    except Exception as e:
                        st.error(f"Error: {str(e)}")

    # Display pending items for review
    if st.session_state.pending_items:
        st.divider()
        st.subheader("📝 Review & Edit Detected Items")

        with st.form("review_items_form"):
            st.markdown("### Detected Items")

            for idx, item in enumerate(st.session_state.pending_items):
                with st.container():
                    st.markdown(f'<div class="pending-item">', unsafe_allow_html=True)

                    col1, col2, col3, col4 = st.columns([1, 2, 2, 2])

                    with col1:
                        st.write(f"**{item['emoji']}**")

                    with col2:
                        item['name'] = st.selectbox(
                            "Item Name",
                            options=[k.title() for k in GROCERY_ITEMS.keys()],
                            index=list(GROCERY_ITEMS.keys()).index(item['name'].lower()) if item[
                                                                                                'name'].lower() in GROCERY_ITEMS else 0,
                            key=f"name_{idx}"
                        )

                    with col3:
                        item_key = item['name'].lower()
                        unit = GROCERY_ITEMS.get(item_key, {}).get('unit', 'piece')
                        item['unit'] = unit

                        item['quantity'] = st.number_input(
                            f"Quantity",
                            min_value=0.1,
                            value=float(item['quantity']),
                            step=0.1,
                            key=f"qty_{idx}"
                        )
                        st.caption(f"Unit: {unit}")

                    with col4:
                        item['price'] = st.number_input(
                            "Price per Unit (Rs)",
                            min_value=0,
                            value=int(item['price']) if item['price'] > 0 else 100,
                            step=10,
                            key=f"price_{idx}"
                        )
                        total = item['quantity'] * item['price']
                        st.metric("Total", f"Rs {total:,.0f}")

                    st.markdown('</div>', unsafe_allow_html=True)

            col1, col2, col3 = st.columns([2, 1, 1])
            with col1:
                if st.form_submit_button("✅ Add All Items", type="primary", use_container_width=True):
                    for item in st.session_state.pending_items:
                        item_key = item['name'].lower()
                        if item_key in GROCERY_ITEMS:
                            item['category'] = GROCERY_ITEMS[item_key].get('category', 'Other')

                    add_transaction(st.session_state.pending_items)
                    st.session_state.pending_items = []
                    st.success("All items added successfully!")
                    st.rerun()

            with col2:
                if st.form_submit_button("🔄 Process Again", use_container_width=True):
                    st.rerun()

            with col3:
                if st.form_submit_button("❌ Cancel", use_container_width=True):
                    st.session_state.pending_items = []
                    st.rerun()

# Tab 2: Manual Entry
with tab2:
    st.header("✍️ Manual Entry")

    with st.form("manual_entry_form"):
        col1, col2, col3 = st.columns(3)

        with col1:
            item_name = st.selectbox(
                "Item Name",
                options=[k.title() for k in GROCERY_ITEMS.keys()],
                help="Select grocery item from the list"
            )

        with col2:
            item_key = item_name.lower()
            unit = GROCERY_ITEMS.get(item_key, {}).get('unit', 'piece')
            quantity = st.number_input(
                f"Quantity ({unit})",
                min_value=0.1,
                value=1.0,
                step=0.1,
                help="Enter the quantity purchased"
            )

        with col3:
            price = st.number_input(
                "Price per Unit (Rs)",
                min_value=0,
                value=100,
                step=10,
                help="Price per unit in Pakistani Rupees"
            )

        submitted = st.form_submit_button("Add Transaction", type="primary", use_container_width=True)

        if submitted:
            if price > 0:
                item_data = GROCERY_ITEMS.get(item_key, GROCERY_ITEMS['rice'])
                add_transaction([{
                    'name': item_name,
                    'quantity': quantity,
                    'unit': unit,
                    'price': price,
                    'emoji': item_data['emoji'],
                    'category': item_data.get('category', 'Other')
                }])
                st.success(f"✅ Added {quantity} {unit} of {item_name} for Rs {quantity * price:,.0f}")
                st.rerun()
            else:
                st.error("Please enter a valid price")

# Tab 3: Review Transactions
with tab3:
    st.header("📋 Transaction History")

    if st.session_state.transactions:
        df = pd.DataFrame(st.session_state.transactions)
        df = df.sort_values('date', ascending=False)

        # Summary Cards
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Transactions", len(df))
        with col2:
            st.metric("Total Items", f"{df['quantity'].sum():.1f}")
        with col3:
            st.metric("Total Spent", f"Rs {df['total'].sum():,.0f}")
        with col4:
            st.metric("Avg per Transaction", f"Rs {df['total'].mean():,.0f}")

        st.divider()

        # Display transactions
        st.subheader("📄 All Transactions")
        for idx, row in df.iterrows():
            with st.container():
                st.markdown('<div class="transaction-item">', unsafe_allow_html=True)
                col1, col2, col3, col4, col5 = st.columns([1, 3, 2, 2, 1])

                with col1:
                    st.write(f"**{row['emoji']}**")

                with col2:
                    st.write(f"**{row['item']}**")
                    st.caption(f"📅 {row['date']} at {row['time']}")
                    st.caption(f"🏷️ {row.get('category', 'N/A')}")

                with col3:
                    st.write(f"**{row['quantity']} {row['unit']}**")
                    st.caption(f"@ Rs {row['price']:,}")

                with col4:
                    st.write(f"**Rs {row['total']:,.0f}**")

                with col5:
                    if st.button("🗑️", key=f"del_{idx}"):
                        st.session_state.transactions.pop(idx)
                        save_data()
                        st.rerun()

                st.markdown('</div>', unsafe_allow_html=True)

        # Export data
        st.divider()
        csv_data = export_data()
        if csv_data:
            st.download_button(
                label="📥 Export to CSV",
                data=csv_data,
                file_name=f"grocery_expenses_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )

    else:
        st.info("📝 No transactions yet. Start adding items using voice or manual entry!")

# Tab 4: Analytics
with tab4:
    st.header("📊 Spending Analytics")

    monthly_df = get_monthly_data()

    if not monthly_df.empty:
        # Key Metrics
        col1, col2, col3, col4 = st.columns(4)

        total_spent_monthly = monthly_df['total'].sum()
        budget_used = (total_spent_monthly / st.session_state.budget) * 100 if st.session_state.budget > 0 else 0

        with col1:
            st.metric("Monthly Spent", f"Rs {total_spent_monthly:,.0f}")
        with col2:
            st.metric("Budget Used", f"{budget_used:.1f}%")
        with col3:
            st.metric("Transactions", len(monthly_df))
        with col4:
            st.metric("Avg per Day", f"Rs {total_spent_monthly / 30:,.0f}")

        st.divider()

        # Charts
        col1, col2 = st.columns(2)

        with col1:
            st.subheader("📊 Spending by Category")
            category_spending = get_category_spending(monthly_df)
            if not category_spending.empty:
                fig = px.pie(
                    values=category_spending.values,
                    names=category_spending.index,
                    hole=0.4
                )
                st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.subheader("📈 Top Items")
            item_spending = monthly_df.groupby('item')['total'].sum().sort_values(ascending=False).head(6)
            if not item_spending.empty:
                fig = px.bar(
                    x=item_spending.values,
                    y=item_spending.index,
                    orientation='h',
                    labels={'x': 'Amount (Rs)', 'y': 'Item'}
                )
                st.plotly_chart(fig, use_container_width=True)

    else:
        st.info("📊 No data available for analytics. Add some transactions first!")

# Footer
st.divider()
st.markdown("""
<div class="developer-footer">
    <p><strong>Grocery Expense Tracker v2.0</strong></p>
    <p>Developed by <strong>WAQAS JAVED</strong></p>
    <p>Advanced Voice Recognition System | © 2024 All Rights Reserved</p>
</div>
""", unsafe_allow_html=True)