# LDRS - Legal Document Retrieval System

LDRS is a Streamlit-based legal search application that lets a user describe an incident in plain language and retrieve the most relevant legal sections from a local statute knowledge base. It combines keyword matching, semantic vector search, and an optional external API fallback.

## What the system does

- Searches legal text stored in `data/raw_documents/`
- Splits statutes into structured section blocks
- Builds embeddings and stores them in a local ChromaDB vector database
- Ranks results using both semantic similarity and keyword overlap
- Displays matched sections in a modern Streamlit UI
- Generates a downloadable PDF report for the retrieved results
- Optionally queries an external legal API when configured

## Project structure

### `src/app.py`
Main Streamlit application.

Responsibilities:
- Renders the user interface
- Accepts an incident description from the user
- Calls the retriever to find matching legal sections
- Displays result cards and expandable detail panels
- Creates the PDF download report
- Applies the custom page styling and layout

### `src/retriever.py`
Retrieval engine.

Responsibilities:
- Loads the local ChromaDB collection from `vector_db/`
- Uses a SentenceTransformer embedding model for semantic search
- Performs keyword-based scoring over parsed statute fields
- Merges keyword and vector results, with an in-memory semantic fallback when the vector index is missing or returns too few matches
- Falls back to the API client when local results are insufficient

### `src/preprocess.py`
Document parsing and ingestion helpers.

Responsibilities:
- Reads raw legal text files from `data/raw_documents/`
- Splits content into individual `Section:` blocks
- Extracts fields such as section, domain, title, legal provision, scenarios, case law, and action/charges
- Returns structured document dictionaries for indexing and retrieval

### `src/indexer.py`
Vector database builder.

Responsibilities:
- Loads and parses the raw statute documents
- Generates embeddings for every section block
- Creates or rebuilds the ChromaDB collection named `legal_docs`
- Stores vectors, metadata, and document IDs in `vector_db/`

### `src/api_client.py`
Optional external search client.

Responsibilities:
- Reads API configuration from environment variables
- Calls an external legal search endpoint when enabled
- Normalizes different response shapes into the app’s result format
- Returns fallback results when the local database does not cover the query well enough

### `data/raw_documents/indian_statutes.txt`
Primary legal source document.

Responsibilities:
- Contains the statute text used to build the local search index
- Must be formatted with repeated field labels such as `Section:`, `Domain:`, and `Title:` so parsing works correctly

### `vector_db/`
Persistent local vector store.

Responsibilities:
- Stores the ChromaDB SQLite database and collection files
- Lets the app perform semantic search without rebuilding embeddings every time

### `requirements.txt`
Python dependency list.

Responsibilities:
- Defines the packages required to run the app, build embeddings, and generate PDFs

## Data flow

1. `indexer.py` reads the statute text from `data/raw_documents/`
2. `preprocess.py` splits and parses the document into structured section records
3. `indexer.py` embeds the records and stores them in ChromaDB under `vector_db/`
4. `app.py` sends the user query to `retriever.py`
5. `retriever.py` ranks matches using:
   - keyword overlap
   - semantic vector similarity
   - optional API fallback through `api_client.py`
6. `app.py` displays the results and allows PDF export

## Running the project

Run these commands from the project root (`LDRS/`). Python 3.10 or newer is recommended.

### 1. Create and activate a virtual environment

**Windows PowerShell:**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If Python 3.14 is not installed, replace `py -3.14` with `python`.

**macOS/Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

In PowerShell, you can also use the virtual environment's interpreter explicitly to make sure packages install into the right environment:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Build the local index

Run this once after installing dependencies, and again whenever the source statute file changes. This rebuilds the `legal_docs` collection in `vector_db/`.

```bash
python src/indexer.py
```

### 4. Start the Streamlit app

```bash
python -m streamlit run src/app.py
```

Streamlit prints a local URL (usually `http://localhost:8501`) to open in your browser. Stop the server with `Ctrl+C`.

On Windows, if PowerShell activation is unavailable or the app reports package errors from a global Python installation, run it with the virtual environment directly:

```powershell
.\.venv\Scripts\python.exe -m streamlit run src/app.py
```

Check the interpreter path with `python -c "import sys; print(sys.executable)"`; it should point to this project's `.venv` directory.

## Environment variables for the external API fallback

If you want API fallback support, set:

- `LEGAL_API_URL` - search endpoint URL
- `LEGAL_API_KEY` - optional bearer token or API key
- `LEGAL_API_QUERY_PARAM` - query parameter name, defaults to `query`
- `LEGAL_API_TIMEOUT` - request timeout in seconds, defaults to `10`

If `LEGAL_API_URL` is not set, the app uses only local retrieval.

## Notes

- The statute data and ChromaDB paths are resolved relative to this project, so launching the app from a different working directory will not select a different or empty database.
- The local search works best when the raw statute file follows a consistent field format.
- The PDF report includes only the fields shown in the UI results.
- The app is optimized for statute lookup and retrieval, not for legal advice.
