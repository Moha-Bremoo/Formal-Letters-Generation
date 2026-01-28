## Arabic Official Letters Generator

Web application (Flask) and Streamlit interface to generate formal Arabic letters based on:
- **User categories/examples** (uploaded PDF/DOCX letters)
- **Regulations/rules documents** (also PDF/DOCX)
- **Gemini/OpenAI models** to rank relevant articles and draft the final letter

### 1. Main Features
- **User accounts** with login/registration.
- **Manage regulations**: upload, auto‑extract text, split into articles, delete.
- **Manage categories**: create categories, upload example letters per category.
- **Generate letter**: choose category, (optionally) select regulation file and rules, then get a complete formal Arabic letter.
- **Streamlit demo** (`main.py`) for a simpler, tabbed UI of the same idea.

### 2. Requirements & Installation
1. Create and activate a virtual environment (recommended).
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Set your API keys (very important):
   - Update `GEMINI_API_KEY` (and/or OpenAI key) in `gemini_utils.py` or via environment variables as you prefer.

### 3. Running the Flask Web App (recommended)
From the project root:

```bash
python app.py
```

Then open `http://127.0.0.1:5000/` in your browser, register a user, and start uploading regulations/categories and generating letters.

### 4. Running the Streamlit Interface (optional)

```bash
streamlit run main.py
```

This starts the Streamlit app with tabs for managing regulations, categories, and generating a new letter.

### 5. Data & Storage (per user)
- User‑specific data is stored under `data/user_<id>/`:
  - `rules/` for uploaded regulation files.
  - `categories/` for uploaded example letters.
  - `processed/` for pre‑processed JSON files (articles and cleaned texts).

