# Django + Next.js (React) starter

This repo contains:

- **Django backend** in `backend/` (REST API)
- **Next.js frontend (React)** in `frontend/`

## Run the backend (Django)

```bash
python3 -m pip install -r requirements.txt
python3 backend/manage.py migrate
python3 backend/manage.py runserver 8000
```

Test the API:

```bash
curl http://localhost:8000/api/hello/
```

## Run the frontend (Next.js / React)

```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

Then open `http://localhost:3000` — the page will fetch from the Django endpoint at `http://localhost:8000/api/hello/`.