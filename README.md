# 🏨 Agentic AI Hotel Reservation Assistant

A **Agentic AI backend** for hotel search, availability, booking, and cancellation, built with **FastAPI**, **LangGraph**, **PostgreSQL**, and **Redis**.  
Designed as a **real-world system** demonstrating modern AI orchestration, transactional data handling, and clean backend architecture.

---

## ✨ Key Features

### 🤖 Agentic AI (LangGraph)
- Multi-step reasoning and tool orchestration
- Robust handling of natural user queries:
  - “What hotels are available in Vienna?”
  - “What room types and prices do you have?”
  - “Book the cheapest option for these dates”
- Safe execution of actions using **Human-in-the-Loop (HITL)** patterns

### 🗄️ Database Design
- **PostgreSQL** with normalized schema
- Tables for:
  - Users
  - Hotels
  - Rooms
  - Reservations
- Transactional booking logic
- Soft-delete semantics for cancellations (`status = CANCELLED`)
- Async SQLAlchemy for scalability

### 🔐 Security & Safety
- JWT-based authentication
- Explicit approval required for:
  - Booking
  - Cancellation
- Prevents unintended database writes
- Designed to be extended to manager-based approvals

### 🚀 API & Tooling
- FastAPI REST endpoints
- Pydantic schemas for strict validation
- Structured tool calls for AI actions
- Redis support for caching / rate-limiting
- Debug and admin utilities for inspection

### 🐳 Docker-Ready
- Dockerfile for the API
- Docker Compose for:
  - API
  - PostgreSQL
  - Redis
- Local and containerized workflows supported

---

## 🧱 Architecture Overview

```
User / Client
   │
   ▼
FastAPI API Layer
   │
   ▼
LangGraph Agent
   ├─ Tool: Search Hotels
   ├─ Tool: Check Availability
   ├─ Tool: Create Reservation (approval required)
   └─ Tool: Cancel Reservation (approval required)
   │
   ▼
CRUD / Service Layer
   │
   ▼
PostgreSQL (async SQLAlchemy)
```

---

## 📁 Project Structure

```
hotel-agent/
├── app/
│   ├── agent/
│   │   ├── graph.py
│   │   ├── tools.py
│   │   ├── schemas.py
│   │   └── prompts.py
│   ├── api/
│   │   └── debug.py
│   ├── auth.py
│   ├── db/
│   │   ├── models.py
│   │   ├── crud.py
│   │   ├── session.py
│   │   └── seed.py
│   ├── settings.py
│   └── main.py
├── scripts/
│   └── print_db.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---

## 🛠️ Tech Stack

| Component | Technology |
|---------|------------|
| API | FastAPI |
| AI Orchestration | LangGraph |
| LLM | OpenAI |
| Database | PostgreSQL |
| ORM | Async SQLAlchemy |
| Cache / Rate Limit | Redis |
| Auth | JWT |
| Containers | Docker & Docker Compose |

---

## ⚙️ Setup (Local – No Docker)

### 1️⃣ Create virtual environment
```bash
python -m venv venv
venv\Scripts\activate
```

### 2️⃣ Install dependencies
```bash
pip install -r requirements.txt
```

### 3️⃣ Configure environment
Create `.env`:
```env
DATABASE_URL=
REDIS_URL=
JWT_SECRET=
OPENAI_API_KEY=your_key_here
```

### 4️⃣ Run the app
```bash
uvicorn app.main:app --reload
```

---

## 🐳 Setup (Docker)

```bash
docker compose up --build
```

---

## 🧪 Example User Flows

- Search hotels in a city
- Check room availability and prices
- Book with explicit approval
- Cancel with explicit approval



## 🧠 Design Decisions

- Human-in-the-loop approval before DB writes
- Soft deletes for auditability
- Async-first architecture
- Clean separation of concerns

---

## 🚧 Future Enhancements
- Manager-based approvals
- Audit/event tables
- Pricing snapshots
- DB-level overbooking prevention
- Notifications

---

## 📄 License
MIT License