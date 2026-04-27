# Running the Payment Collection Agent

## 1. Install dependencies (one-time)

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_lg
```

---

## 2. Choose how to run

### Web UI (recommended)

```bash
uvicorn server:app --port 8000
```

Open **http://localhost:8000** in your browser.

> **Note:** Do not use `--reload` during a live session — it restarts the server on file saves and wipes all in-memory sessions.

---

### CLI (terminal chat)

```bash
python main.py
```

---

### Evaluation suite (12 automated test scenarios)

```bash
python evaluation/evaluator.py
```

---

## Test accounts

| Account ID | Name           | DOB        | Aadhaar | Pincode | Balance      |
|------------|----------------|------------|---------|---------|--------------|
| ACC1001    | Nithin Jain    | 1990-05-14 | 4321    | 400001  | Rs. 1,250.75 |
| ACC1002    | Rajarajeswari Balasubramaniam | 1985-11-23 | 9876 | 400002 | Rs. 540.00 |
| ACC1003    | Priya Agarwal  | 1992-08-10 | 2468    | 400003  | Rs. 0.00     |
| ACC1004    | Rahul Mehta    | 1988-02-29 | 1357    | 400004  | Rs. 3,200.50 |

**Test card:** `4532015112830366` · CVV `123` · Expiry `12/2027`
