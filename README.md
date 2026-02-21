# Codebase RAG Assistant 🤖

An AI-powered system that ingests GitHub repositories and lets you **ask natural language questions about your codebase**.

Built with **FastAPI, LangChain, Weaviate, Qwen (Ollama), and React** — fully self-hosted with zero API costs.

---

## 🧠 What This Does

Instead of manually reading thousands of lines of code, you can:

• Ask: *"How does authentication work?"*  
• Ask: *"Where is the database connection configured?"*  
• Ask: *"How do I run this project locally?"*

And get:

✅ Intelligent explanations  
✅ Source file references  
✅ Exact code snippets  
✅ Multi-repository search  

---

## ✨ Features

- 🔍 **Hybrid Search** (Semantic + Keyword)
- 💬 **Natural Language Q&A over Code**
- 🚀 **GitHub Repository Ingestion**
- 🔐 **JWT Authentication + Google OAuth**
- 🔐 **Optional 2FA (OTP via Google Authenticator)**
- 📊 **Source Attribution with Similarity Scores**
- ⚡ **Fully Local LLM (No OpenAI API required)**
- 🧠 **Qwen 2.5 via Ollama**
- 🗂 **Multi-Repository Support**
- 📦 **Production-Ready Architecture**

---

## 🏗️ System Architecture
┌─────────────────┐
│ React Frontend │ (Port 5173 / 8081)
└──────────┬──────┘
│
▼
┌─────────────────┐
│ FastAPI API │ (Port 8000)
└──────────┬──────┘
│
▼
┌─────────────────┐
│ Weaviate │ (Vector Database)
└──────────┬──────┘
│
▼
┌─────────────────┐
│ Qwen LLM │ (Ollama Local Model)
└─────────────────┘

---

## 🛠️ Tech Stack

### Backend

- **FastAPI** – High performance async API
- **SQLAlchemy** – ORM (SQLite / PostgreSQL)
- **LangChain** – RAG orchestration
- **Weaviate** – Vector database
- **Qwen 2.5 (7B)** – Local LLM via Ollama
- **Sentence-Transformers (BGE)** – Embeddings
- **PyOTP** – 2FA Support
- **JWT (python-jose)** – Authentication

### Frontend

- **React 18**
- **TypeScript**
- **Tailwind CSS**
- **shadcn/ui**
- **Vite**

---

## 🚀 Quick Start

---

### 1️⃣ Prerequisites

- Python 3.11+
- Node.js 18+
- Docker
- Ollama

---

### 2️⃣ Clone Repository

```bash
git clone https://github.com/yourusername/codebase-rag.git
cd codebase-rag
````

---

### 3️⃣ Backend Setup

```bash
python -m venv venv
venv\Scripts\activate   # Windows

pip install -r requirements.txt
```

---

### 4️⃣ Create `.env` File

```env
DATABASE_URL=sqlite:///./code_rag.db
JWT_SECRET_KEY=change-this-to-strong-random-string

WEAVIATE_URL=http://localhost:8080
OLLAMA_BASE_URL=http://localhost:11434
QWEN_MODEL=qwen2.5:7b

# Optional
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GITHUB_TOKEN=
```

---

### 5️⃣ Start Infrastructure

```bash
cd docker
docker-compose up -d
```

Start Ollama:

```bash
ollama serve
ollama pull qwen2.5:7b
```

---

### 6️⃣ Start Backend

```bash
python -m api.main
```

Backend runs at:

```
http://localhost:8000
```

Swagger Docs:

```
http://localhost:8000/docs
```

---

### 7️⃣ Start Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at:

```
http://localhost:5173
```

---

## 📖 How To Use

### 1️⃣ Register / Login

Create account or use Google OAuth.

### 2️⃣ Ingest Repository

Go to **Repositories → Paste GitHub URL → Click Ingest**

Example:

```
https://github.com/tiangolo/fastapi
```

### 3️⃣ Ask Questions

Go to **Chat section** and ask:

* "What is the architecture of this project?"
* "Explain the authentication flow"
* "How does repository ingestion work?"

You’ll get:

* Natural language answer
* Source files
* Code snippets
* Similarity score

---

## 📂 Project Structure

```
code_rag/
│
├── api/                    # FastAPI app
│   ├── main.py
│   ├── auth.py
│   └── models.py
│
├── database/
│   ├── models.py
│   ├── crud.py
│   └── database.py
│
├── ingestion/
├── retrieval/
├── chains/
├── vectorstore/
├── llm/
│
├── docker/
│   └── docker-compose.yml
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── lib/
│   └── package.json
│
└── requirements.txt
```

---

## 🔐 Security Features

* JWT Authentication
* Google OAuth Login
* Optional OTP 2FA
* Rate Limiting
* Repository Ownership Tracking

---

## 🧪 Testing

Backend:

```bash
pytest
```

Frontend:

```bash
cd frontend
npm test
```

---

## 🚢 Production Deployment

### Recommended Setup

* PostgreSQL instead of SQLite
* Redis for rate limiting
* Nginx reverse proxy
* HTTPS via Let's Encrypt
* Docker Compose or Kubernetes

---

## 📈 Future Improvements

* Multi-user repository isolation
* Role-based access control
* Repository deletion UI
* Background ingestion queue (Celery)
* Streaming responses
* Code execution preview
* SaaS deployment mode

---

## 🤝 Contributing

1. Fork repository
2. Create feature branch
3. Commit changes
4. Open Pull Request

---

## 📜 License

MIT License

---

## 🙏 Acknowledgments

* LangChain
* Weaviate
* Ollama
* FastAPI
* Qwen LLM

---

# 💡 Vision

This project demonstrates how to build a **fully self-hosted AI system** that understands and reasons about real-world codebases.


