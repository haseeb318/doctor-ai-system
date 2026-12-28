# AI-Powered Doctor's Note Taker & Prescription System

A full-stack web application for AI-assisted clinical documentation and prescription drafting.

## Technology Stack

- **Frontend:** React.js (Vite), Tailwind CSS, Axios, React Router, Lucide React
- **Backend:** Python, FastAPI, Uvicorn, Pydantic
- **Database:** PostgreSQL, SQLAlchemy, Alembic
- **Version Control:** Git

## Project Structure

```text
doctor-ai-system/
├── backend/
│   ├── app/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── routes/
│   │   ├── services/

│   │   ├── utils/
│   │   ├── __init__.py
│   │   ├── database.py
│   │   └── main.py
│   ├── tests/
│   ├── .env.example
│   ├── .gitignore
│   └── requirements.txt
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── .env.example
│   └── package.json
├── documentation/
├── .gitignore
└── README.md
```

## Prerequisites

- Python 3.10+
- Node.js 18+ and npm
- PostgreSQL (for database features in later steps)
- Git

## Backend Setup (`backend/`)

1. Navigate to the backend folder:
   ```powershell
   cd backend
   ```
2. Create a virtual environment (if not already created):
   ```powershell
   python -m venv venv
   ```
3. Activate the virtual environment:
   - **Windows PowerShell:**
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```
   - **Windows Command Prompt:**
     ```cmd
     venv\Scripts\activate.bat
     ```
   - **macOS / Linux:**
     ```bash
     source venv/bin/activate
     ```
4. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
5. Configure environment variables:
   - Copy `.env.example` to `.env` and update `DATABASE_URL` with your PostgreSQL credentials.
6. Start the backend server:
   ```powershell
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
7. Verify the health endpoint:
   - `GET http://127.0.0.1:8000/api/health`
   - Interactive API docs: `http://127.0.0.1:8000/docs`

## Frontend Setup (`frontend/`)

1. Navigate to the frontend folder:
   ```powershell
   cd frontend
   ```
2. Install dependencies:
   ```powershell
   npm install
   ```
3. Configure environment variables:
   - Copy `.env.example` to `.env` if needed (defaults to `http://127.0.0.1:8000/api`).
4. Start the development server:
   ```powershell
   npm run dev
   ```
5. Open the application in your browser:
   - `http://localhost:5173`

## PostgreSQL Manual Setup Note

PostgreSQL is not automatically provisioned in Step 1. Before running database migrations in future steps:
1. Install PostgreSQL locally and ensure the service is running.
2. Create a database (e.g., `doctor_ai_db`).
3. Update `DATABASE_URL` in `backend/.env` with your PostgreSQL username, password, host, port, and database name.
