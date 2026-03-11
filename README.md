# RumeLiLM

### *Ask Your Data with Pivot Paşa*

> No Excel formulas, no pivot tables — just type in Turkish, let Pivot Paşa analyze.

![RumeLiLM Interface](screenshot.png)


## Features

- **Turkish Natural Language Commands** — Queries like "Sort the Price column descending", "What's the total VAT amount?"
- **Excel & CSV Support** — Upload, analyze, and edit .xlsx and .csv files
- **Analyze & Edit Modes** — Just analyze or directly modify the table
- **Version Control** — Undo/Redo every change
- **Confirmation System** — Preview changes before applying
- **Pivot Paşa** — Claude-powered smart assistant running on AWS Bedrock

## Installation

### Requirements

- Python 3.10+
- AWS account (Bedrock Claude access)

### Steps

```bash
# 1. Clone the repo
git clone https://github.com/your_username/RumeLiLM.git
cd RumeLiLM

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate   # Windows

# 3. Install packages
pip install -r requirements.txt

# 4. Create .env file
cp .env.example .env
# Fill in .env with your AWS credentials
```

### .env Configuration

```env
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_DEFAULT_REGION=us-east-1
BEDROCK_MODEL_ID=anthropic.claude-3-7-sonnet-20250219-v1:0
LLM_MAX_TOKENS=2000
LLM_TEMPERATURE=0.2
```

---

## Running

```bash
uvicorn app:app --reload --port 8000
```

Open in browser: http://localhost:8000

## Usage

1. Upload your Excel or CSV file
2. Select **Analyze** or **Edit** mode
3. Type your Turkish command:

```
"How many total rows are there?"
"Sort the Price column from high to low"
"Filter where Status = Paid"
"Add a new Total column, Price × Quantity"
"What's the highest expense item this month?"
```

---

## Project Structure

```
RumeLiLM/
├── app.py          # FastAPI application
├── excel_ops.py    # Pandas operations and LLM integration
├── llm_helper.py   # AWS Bedrock Claude connection
├── storage.py      # Local file storage
├── history.py      # Event logging
├── templates/      # HTML templates
├── static/         # CSS, JS files
└── data/           # Uploaded files and versions
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Home page |
| `/upload` | POST | File upload |
| `/chat` | POST | Send command |
| `/confirm` | POST | Approve/reject change |
| `/undo` | POST | Undo |
| `/redo` | POST | Redo |
| `/download/{file_id}` | GET | Download file |
| `/history` | GET | Action history |

## License

MIT
