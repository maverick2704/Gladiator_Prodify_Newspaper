# Prodify Newspaper frontend

React, Tailwind CSS, and Vite frontend for the existing FastAPI newspaper service. The design follows the supplied `Prodify_Storytelling_UI_Updated.pdf` mockups. All reporting values and source records come from the API.

## Run locally

From the repository root, start the backend:

```sh
uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```sh
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Use one of the seeded demo accounts described in the root README. The Vite dev server proxies `/api` to port 8000 and sends session cookies with each request. Node.js 20 or newer is needed for the Vite tooling.

For a production build, run `npm run build`. If the API is served from a separate origin, set `VITE_API_BASE_URL` to its origin and allow the frontend origin in `PRODIFY_CORS_ORIGINS` on the backend.

## Source layout

```text
src/
├── components/   # app shell, metric cards, source evidence panel
├── pages/        # login, newspaper, data status, export preview
├── api.js        # authenticated API client
├── format.js     # shared report formatting
├── App.jsx       # session and page state
└── styles.css    # Tailwind import and shared control styles
```
