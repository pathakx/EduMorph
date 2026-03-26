# Phase 4 — Optimization, UX Polish & Scaling

> **Goal:** Make EduMorph+ production-ready with premium UI, authentication, streaming, DOCX support, cloud storage, and CI/CD.
> **Prerequisite:** Phase 2 ✅ and Phase 3 ✅

---

## 🗂️ Files to Create / Modify (Overview)

### New Files
| Path | Description |
|---|---|
| `backend/middleware/auth.py` | JWT authentication middleware |
| `backend/routers/auth.py` | Sign-up / login / token endpoints |
| `frontend/src/components/CitationSplitScreen.jsx` | PDF split-screen citation viewer |
| `frontend/src/components/FlashcardGrid3D.jsx` | 3D flip flashcard grid (replaces FlashcardNotebook) |
| `frontend/src/components/Skeleton.jsx` | Reusable shimmer skeleton loader |
| `frontend/src/components/LoginPage.jsx` | Auth login / sign-up page |
| `.github/workflows/deploy.yml` | GitHub Actions CI/CD pipeline |
| `gunicorn.conf.py` | Gunicorn production server config |

### Modified Files
| Path | What Changes |
|---|---|
| `backend/main.py` | Add auth router, rate limiter, conversation memory support |
| `backend/routers/qa.py` | Add streaming endpoint + conversation history |
| `backend/services/document_processor.py` | Wire DOCX + EPUB parsing |
| `backend/config.py` | Add JWT secret, Supabase Storage, token expiry |
| `frontend/src/App.jsx` | Auth gate, streaming chat, pass citations to split-screen |
| `frontend/src/components/ChatInterface.jsx` | Stream responses, clickable citation badges |
| `frontend/src/components/FlashcardNotebook.jsx` | Replace with 3D version |
| `requirements.txt` | Add slowapi, python-jose, supabase (already added), ebooklib |

---

## 📦 Step 1 — Install Dependencies

```powershell
# Backend (venv active, from project root)
pip install slowapi python-jose[cryptography] passlib[bcrypt] ebooklib

# Frontend
cd frontend
npm install react-pdf @react-pdf/renderer
```

Add to `requirements.txt`:
```
slowapi==0.1.9
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
ebooklib==0.18
```

---

## 🔧 Step 2 — DOCX & EPUB Support in `document_processor.py`

Find the `extract_text` function in `backend/services/document_processor.py` and extend the file-type switch:

```python
# Add at the top of document_processor.py:
import docx          # python-docx
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup  # pip install beautifulsoup4

# Inside extract_text(), add these cases to the if/elif chain:

elif file_extension == ".docx":
    doc = docx.Document(file_path)
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return text

elif file_extension == ".epub":
    book = epub.read_epub(file_path)
    chapters = []
    for item in book.get_items():
        if item.get_type() == ebooklib.ITEM_DOCUMENT:
            soup = BeautifulSoup(item.get_content(), "html.parser")
            chapters.append(soup.get_text(separator="\n"))
    return "\n\n".join(chapters)
```

Also update the allowed extensions in `backend/services/validators.py`:

```python
# Change the ALLOWED_EXTENSIONS set to include docx and epub:
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".docx", ".epub"}
```

---

## 🔧 Step 3 — Rate Limiting with `slowapi`

### 3a — `backend/main.py` additions

```python
# Add to imports at the top:
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# After creating the FastAPI app (app = FastAPI(...)):
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
```

### 3b — Apply rate limits to heavy endpoints

In `backend/routers/qa.py`, decorate the ask endpoint:

```python
from slowapi import Limiter
from slowapi.util import get_remote_address
from fastapi import Request

limiter = Limiter(key_func=get_remote_address)

@router.post("/ask")
@limiter.limit("20/minute")
async def ask_question(request: Request, body: QuestionRequest):
    ...  # existing code unchanged
```

In `backend/routers/flashcards.py`:

```python
@router.post("/generate")
@limiter.limit("10/minute")
async def generate_flashcards(request: Request, body: FlashcardRequest):
    ...
```

---

## 🔧 Step 4 — JWT Authentication

### 4a — `backend/config.py` additions

```python
# Add inside class Settings:
jwt_secret: str = Field(default="change-me-in-production", env="JWT_SECRET")
jwt_algorithm: str = "HS256"
jwt_expire_minutes: int = Field(default=1440, env="JWT_EXPIRE_MINUTES")  # 24hrs
```

Add to `.env`:
```env
JWT_SECRET=your-very-long-random-secret-key-here
JWT_EXPIRE_MINUTES=1440
```

### 4b — Create `backend/middleware/auth.py`

```python
"""JWT auth utilities for EduMorph+"""
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer
from backend.config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    settings = get_settings()
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=settings.jwt_expire_minutes))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    payload = decode_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    return {"user_id": user_id, "role": payload.get("role", "student")}


async def require_teacher(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="Teacher access required")
    return current_user
```

### 4c — Create `backend/routers/auth.py`

```python
"""EduMorph+ — Auth Router: sign-up, login, token"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.middleware.auth import hash_password, verify_password, create_access_token
from backend.services.db_service import get_supabase

router = APIRouter(prefix="/auth", tags=["Auth"])


class SignUpRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str = "student"  # "student" | "teacher"


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/signup")
async def signup(request: SignUpRequest):
    db = get_supabase()
    existing = db.table("users").select("id").eq("email", request.email).execute().data
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    hashed = hash_password(request.password)
    result = db.table("users").insert({
        "name": request.name,
        "email": request.email,
        "password_hash": hashed,
        "role": request.role,
    }).execute()
    user = result.data[0]
    token = create_access_token({"sub": user["id"], "role": user["role"]})
    return {"access_token": token, "token_type": "bearer", "user": {"id": user["id"], "name": user["name"], "role": user["role"]}}


@router.post("/token")
async def login(request: LoginRequest):
    db = get_supabase()
    result = db.table("users").select("*").eq("email", request.email).execute().data
    if not result:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    user = result[0]
    if not verify_password(request.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token({"sub": user["id"], "role": user["role"]})
    return {"access_token": token, "token_type": "bearer", "user": {"id": user["id"], "name": user["name"], "role": user["role"]}}


@router.get("/me")
async def me(current_user: dict = __import__('fastapi').Depends(
    __import__('backend.middleware.auth', fromlist=['get_current_user']).get_current_user
)):
    return current_user
```

> **Supabase schema update** — add `email` and `password_hash` columns:
> ```sql
> ALTER TABLE users ADD COLUMN email TEXT UNIQUE;
> ALTER TABLE users ADD COLUMN password_hash TEXT;
> ```

### 4d — Register auth router in `backend/main.py`

```python
from backend.routers import documents, qa, quiz, flashcards, teacher, analytics, auth  # ← add auth
# ...
app.include_router(auth.router)  # ← add this line
```

---

## 🔧 Step 5 — Streaming Chat Responses

### 5a — New streaming endpoint in `backend/routers/qa.py`

```python
from fastapi.responses import StreamingResponse as FastAPIStreamingResponse
import json

@router.post("/ask/stream")
@limiter.limit("20/minute")
async def ask_stream(request: Request, body: QuestionRequest):
    """Streaming version of /ask — returns Server-Sent Events."""
    question = body.question
    vector_store = get_vector_store()
    llm_service = get_llm_service()

    results = vector_store.query(query_text=question, n_results=5)
    docs = results.get("documents", [[]])[0]
    context = "\n\n---\n\n".join(docs) if docs else "No relevant context found."

    messages = [
        {"role": "system", "content": f"Answer ONLY from the context below. Cite sources.\n\nContext:\n{context}"},
        {"role": "user", "content": question}
    ]

    async def event_generator():
        try:
            stream = llm_service.client.chat.completions.create(
                model=llm_service.settings.llm_model,
                messages=messages,
                stream=True,
                temperature=0.2,
                max_tokens=1024
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    yield f"data: {json.dumps({'token': delta})}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return FastAPIStreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )
```

### 5b — Conversation Memory in `/ask`

Replace the existing `ask_question` body in `qa.py` to accept and pass history:

```python
class QuestionRequest(BaseModel):
    question: str
    history: list[dict] = []  # [{"role": "user"|"assistant", "content": "..."}]
    document_ids: list[str] = []  # optional workspace scoping

# Inside ask_question, change the messages array to include history:
messages = [
    {"role": "system", "content": f"Answer ONLY from the context below.\n\nContext:\n{context}"},
    *body.history[-6:],   # last 3 turns (6 messages) for memory
    {"role": "user", "content": body.question}
]
```

---

## 🔧 Step 6 — Supabase Storage for File Uploads

### 6a — Create a storage bucket in Supabase

In **Supabase → Storage → New Bucket**: name it `documents`, set it to **Private**.

### 6b — Add storage helper to `db_service.py`

```python
def upload_file_to_storage(file_bytes: bytes, filename: str, content_type: str) -> str:
    """Upload a file to Supabase Storage and return the public path."""
    db = get_supabase()
    path = f"uploads/{filename}"
    db.storage.from_("documents").upload(
        path=path,
        file=file_bytes,
        file_options={"content-type": content_type}
    )
    return path


def get_signed_url(storage_path: str, expires_in: int = 3600) -> str:
    """Get a time-limited signed URL for a stored file."""
    db = get_supabase()
    result = db.storage.from_("documents").create_signed_url(storage_path, expires_in)
    return result["signedURL"]
```

### 6c — Update `backend/routers/documents.py` upload handler

At the top of the `upload_document` function, after reading the file bytes, add:

```python
# Store file in Supabase Storage (Phase 4)
try:
    from backend.services.db_service import upload_file_to_storage
    storage_path = upload_file_to_storage(
        file_bytes=file_content,
        filename=safe_filename,
        content_type=file.content_type or "application/octet-stream"
    )
    logger.info(f"File stored at: {storage_path}")
except Exception as storage_err:
    logger.warning(f"Storage upload failed (using local only): {storage_err}")
```

---

## 🔧 Step 7 — Gunicorn Production Server

### 7a — Create `gunicorn.conf.py` at project root

```python
# gunicorn.conf.py
import multiprocessing

bind = "0.0.0.0:8000"
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "uvicorn.workers.UvicornWorker"
timeout = 120
keepalive = 5
loglevel = "info"
accesslog = "-"    # stdout
errorlog = "-"     # stdout
```

### 7b — Update `Dockerfile`

```dockerfile
# Replace the CMD line at the bottom of the Dockerfile:
# FROM:
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]

# TO:
RUN pip install gunicorn
CMD ["gunicorn", "backend.main:app", "--config", "gunicorn.conf.py"]
```

### 7c — Local production test

```powershell
pip install gunicorn
gunicorn backend.main:app --config gunicorn.conf.py
```

---

## 🔧 Step 8 — Frontend: `Skeleton.jsx` (Reusable Shimmer Loader)

Create `frontend/src/components/Skeleton.jsx`:

```jsx
export function SkeletonLine({ width = 'w-full', height = 'h-4' }) {
    return (
        <div className={`${width} ${height} bg-gradient-to-r from-gray-200 via-gray-100 to-gray-200 bg-[length:400%_100%] rounded animate-[shimmer_1.4s_infinite] `} />
    );
}

export function SkeletonCard() {
    return (
        <div className="bg-white rounded-xl border border-gray-100 p-5 space-y-3">
            <SkeletonLine height="h-6" width="w-2/3" />
            <SkeletonLine height="h-4" />
            <SkeletonLine height="h-4" width="w-5/6" />
            <SkeletonLine height="h-4" width="w-4/6" />
        </div>
    );
}

export function SkeletonGrid({ count = 4 }) {
    return (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Array.from({ length: count }).map((_, i) => <SkeletonCard key={i} />)}
        </div>
    );
}
```

Add the shimmer keyframe to `frontend/src/index.css`:

```css
@keyframes shimmer {
  0%   { background-position: 100% 50%; }
  100% { background-position: 0% 50%; }
}
```

### Usage pattern (apply in FlashcardNotebook, TeacherDashboard, etc.)

```jsx
import { SkeletonGrid } from './Skeleton';

// Replace "Loading..." spinners with:
{loading ? <SkeletonGrid count={4} /> : <ActualContent />}
```

---

## 🔧 Step 9 — Frontend: 3D Flashcard Grid

Create `frontend/src/components/FlashcardGrid3D.jsx`:

```jsx
import { useState } from 'react';

function FlashCard3D({ card }) {
    const [flipped, setFlipped] = useState(false);

    return (
        <div
            className="cursor-pointer"
            style={{ perspective: '1000px', height: '260px' }}
            onClick={() => setFlipped(f => !f)}
        >
            <div
                style={{
                    position: 'relative', width: '100%', height: '100%',
                    transformStyle: 'preserve-3d',
                    transition: 'transform 0.6s cubic-bezier(0.23, 1, 0.32, 1)',
                    transform: flipped ? 'rotateY(180deg)' : 'rotateY(0deg)',
                }}
            >
                {/* FRONT */}
                <div style={{ backfaceVisibility: 'hidden', position: 'absolute', inset: 0 }}
                     className="bg-gradient-to-br from-blue-600 to-purple-700 rounded-2xl p-5 flex flex-col justify-between shadow-lg">
                    <span className="text-xs font-bold text-blue-200 uppercase tracking-widest">Concept</span>
                    <div>
                        <h3 className="text-white font-black text-xl mb-2">{card.concept}</h3>
                        <p className="text-blue-100 text-sm line-clamp-3">{card.definition}</p>
                    </div>
                    <span className="text-blue-300 text-xs">Click to flip →</span>
                </div>

                {/* BACK */}
                <div style={{ backfaceVisibility: 'hidden', position: 'absolute', inset: 0, transform: 'rotateY(180deg)' }}
                     className="bg-white rounded-2xl p-5 flex flex-col justify-between shadow-lg border border-purple-100 overflow-y-auto">
                    <div className="space-y-3">
                        {card.deep_explanation && (
                            <div>
                                <p className="text-xs font-bold text-purple-600 uppercase mb-1">Deep Dive</p>
                                <p className="text-sm text-gray-700 line-clamp-4">{card.deep_explanation}</p>
                            </div>
                        )}
                        {card.real_life_examples && (
                            <div>
                                <p className="text-xs font-bold text-green-600 uppercase mb-1">Real-Life Example</p>
                                <p className="text-sm text-gray-600 italic">{card.real_life_examples}</p>
                            </div>
                        )}
                        {card.exam_tips && (
                            <div>
                                <p className="text-xs font-bold text-orange-500 uppercase mb-1">Exam Tip</p>
                                <p className="text-sm text-gray-600">{card.exam_tips}</p>
                            </div>
                        )}
                        {card.mnemonics && (
                            <div>
                                <p className="text-xs font-bold text-pink-500 uppercase mb-1">Mnemonic</p>
                                <p className="text-sm text-gray-600">🧠 {card.mnemonics}</p>
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
}

export default function FlashcardGrid3D({ flashcards, onDownload }) {
    if (!flashcards?.length) return null;

    return (
        <div>
            <div className="flex justify-between items-center mb-4">
                <p className="text-sm text-gray-500">{flashcards.length} cards — click any card to flip</p>
                {onDownload && (
                    <button onClick={onDownload}
                        className="px-4 py-2 text-sm font-semibold border border-purple-300 text-purple-700 rounded-lg hover:bg-purple-50 transition-colors">
                        ⬇ Download .md
                    </button>
                )}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                {flashcards.map((card, i) => <FlashCard3D key={i} card={card} />)}
            </div>
        </div>
    );
}
```

Update `App.jsx` — replace `FlashcardNotebook` import with `FlashcardGrid3D`:

```jsx
// Remove: import FlashcardNotebook from './components/FlashcardNotebook';
// Add:
import FlashcardGrid3D from './components/FlashcardGrid3D';

// In renderMainContent(), 'flashcards' case — replace FlashcardNotebook usage:
case 'flashcards':
    return <FlashcardGrid3D flashcards={generatedFlashcards} onDownload={handleDownloadFlashcards} />;
```

---

## 🔧 Step 10 — Frontend: Citation Split-Screen

### 10a — Update `ChatInterface.jsx` to make citation badges clickable

Find where the AI response is rendered and add citation click handling:

```jsx
// Add state at top of ChatInterface:
const [pdfSource, setPdfSource] = useState(null); // { url, page }
const [splitOpen, setSplitOpen] = useState(false);

// Wrap message display with a citation parser:
function CitationText({ text, sources, onCitationClick }) {
    // Replace [Doc N, Pg M] patterns with clickable badges
    const parts = text.split(/(\[Doc\s*\d+(?:,\s*Pg\s*\d+)?\])/gi);
    return (
        <span>
            {parts.map((part, i) => {
                const match = part.match(/\[Doc\s*(\d+)(?:,\s*Pg\s*(\d+))?\]/i);
                if (match && sources) {
                    const docIdx = parseInt(match[1]) - 1;
                    const page = match[2] ? parseInt(match[2]) : 1;
                    const source = sources[docIdx];
                    return (
                        <button key={i}
                            onClick={() => source && onCitationClick(source, page)}
                            className="inline-flex items-center px-1.5 py-0.5 mx-0.5 rounded bg-blue-100 text-blue-700 text-xs font-semibold hover:bg-blue-200 transition-colors">
                            {part}
                        </button>
                    );
                }
                return <span key={i}>{part}</span>;
            })}
        </span>
    );
}
```

### 10b — Create `frontend/src/components/CitationSplitScreen.jsx`

```jsx
import { useState } from 'react';
import { Document, Page, pdfjs } from 'react-pdf';
import { X } from 'lucide-react';

// Required for react-pdf worker
pdfjs.GlobalWorkerOptions.workerSrc = `//cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjs.version}/pdf.worker.min.js`;

export default function CitationSplitScreen({ sourceUrl, pageNumber, onClose }) {
    const [numPages, setNumPages] = useState(null);

    return (
        <div className="fixed inset-0 z-50 flex">
            {/* Dimmed left half — clicking closes */}
            <div className="w-1/2 bg-black/40 cursor-pointer" onClick={onClose} />

            {/* PDF panel slides in from right */}
            <div className="w-1/2 bg-white shadow-2xl flex flex-col animate-[slideInRight_0.3s_ease]">
                <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200 bg-gray-50">
                    <div>
                        <p className="font-semibold text-sm text-gray-800">Source Document</p>
                        <p className="text-xs text-gray-500">Page {pageNumber} of {numPages || '?'}</p>
                    </div>
                    <button onClick={onClose} className="p-2 hover:bg-gray-200 rounded-lg">
                        <X size={18} />
                    </button>
                </div>
                <div className="flex-1 overflow-y-auto flex justify-center p-4">
                    <Document
                        file={sourceUrl}
                        onLoadSuccess={({ numPages }) => setNumPages(numPages)}
                        loading={<div className="text-gray-400 text-sm mt-10">Loading PDF…</div>}
                        error={<div className="text-red-500 text-sm mt-10">Failed to load PDF.</div>}
                    >
                        <Page
                            pageNumber={pageNumber}
                            width={Math.min(window.innerWidth * 0.45, 600)}
                            renderTextLayer={true}
                            renderAnnotationLayer={false}
                        />
                    </Document>
                </div>
            </div>
        </div>
    );
}
```

Add the slide-in animation to `index.css`:

```css
@keyframes slideInRight {
  from { transform: translateX(100%); opacity: 0; }
  to   { transform: translateX(0);    opacity: 1; }
}
```

---

## 🔧 Step 11 — Frontend: `LoginPage.jsx`

```jsx
import { useState } from 'react';

const BASE_URL = '/api';

export default function LoginPage({ onLogin }) {
    const [mode, setMode] = useState('login');   // 'login' | 'signup'
    const [form, setForm] = useState({ name: '', email: '', password: '', role: 'student' });
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const handleSubmit = async (e) => {
        e.preventDefault();
        setLoading(true); setError('');
        try {
            const endpoint = mode === 'signup' ? '/auth/signup' : '/auth/token';
            const res = await fetch(`${BASE_URL}${endpoint}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(form),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || 'Auth failed');
            localStorage.setItem('edumorph_token', data.access_token);
            localStorage.setItem('edumorph_user_id', data.user.id);
            localStorage.setItem('edumorph_role', data.user.role);
            onLogin(data.user);
        } catch (e) {
            setError(e.message);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-purple-50">
            <div className="bg-white rounded-2xl shadow-xl p-8 w-full max-w-md">
                <h1 className="text-3xl font-black text-center bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent mb-2">
                    EduMorph+
                </h1>
                <p className="text-center text-gray-400 text-sm mb-8">AI-Powered Learning Ecosystem</p>

                <div className="flex rounded-xl bg-gray-100 p-1 mb-6">
                    {['login', 'signup'].map(m => (
                        <button key={m} onClick={() => setMode(m)}
                            className={`flex-1 py-2 rounded-lg text-sm font-semibold transition-all ${mode === m ? 'bg-white shadow text-gray-800' : 'text-gray-400'}`}>
                            {m === 'login' ? 'Sign In' : 'Sign Up'}
                        </button>
                    ))}
                </div>

                <form onSubmit={handleSubmit} className="space-y-4">
                    {mode === 'signup' && (
                        <>
                            <input required placeholder="Full Name" value={form.name}
                                onChange={e => setForm({...form, name: e.target.value})}
                                className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-purple-400 outline-none" />
                            <select value={form.role} onChange={e => setForm({...form, role: e.target.value})}
                                className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-purple-400 outline-none">
                                <option value="student">🎓 Student</option>
                                <option value="teacher">🏫 Teacher</option>
                            </select>
                        </>
                    )}
                    <input required type="email" placeholder="Email" value={form.email}
                        onChange={e => setForm({...form, email: e.target.value})}
                        className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-purple-400 outline-none" />
                    <input required type="password" placeholder="Password" value={form.password}
                        onChange={e => setForm({...form, password: e.target.value})}
                        className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-purple-400 outline-none" />
                    {error && <p className="text-red-500 text-xs">{error}</p>}
                    <button type="submit" disabled={loading}
                        className="w-full py-3 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-xl font-bold hover:opacity-90 disabled:opacity-50 transition-all">
                        {loading ? 'Please wait…' : mode === 'login' ? 'Sign In' : 'Create Account'}
                    </button>
                </form>
            </div>
        </div>
    );
}
```

### Wire auth gate into `App.jsx`

```jsx
import LoginPage from './components/LoginPage';

// Add state at top of App():
const [currentUser, setCurrentUser] = useState(() => {
    const token = localStorage.getItem('edumorph_token');
    const role  = localStorage.getItem('edumorph_role');
    const id    = localStorage.getItem('edumorph_user_id');
    return token ? { id, role } : null;
});

// Wrap the entire return JSX:
if (!currentUser) {
    return <LoginPage onLogin={(user) => setCurrentUser(user)} />;
}
// ... rest of existing return unchanged
```

---

## 🔧 Step 12 — CI/CD: GitHub Actions

Create `.github/workflows/deploy.yml`:

```yaml
name: EduMorph+ CI/CD

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test-backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install backend dependencies
        run: pip install -r requirements.txt
      - name: Run backend tests
        env:
          GROQ_API_KEY: ${{ secrets.GROQ_API_KEY }}
          SUPABASE_URL: ${{ secrets.SUPABASE_URL }}
          SUPABASE_KEY: ${{ secrets.SUPABASE_KEY }}
          JWT_SECRET: ${{ secrets.JWT_SECRET }}
        run: pytest tests/ -v --tb=short

  test-frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "20"
      - name: Install frontend dependencies
        working-directory: frontend
        run: npm ci
      - name: Build frontend
        working-directory: frontend
        run: npm run build

  deploy:
    needs: [test-backend, test-frontend]
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Deploy to Render
        run: |
          curl -X POST "${{ secrets.RENDER_DEPLOY_HOOK_URL }}"
```

> **Setup:** In GitHub → Settings → Secrets, add:
> `GROQ_API_KEY`, `SUPABASE_URL`, `SUPABASE_KEY`, `JWT_SECRET`, `RENDER_DEPLOY_HOOK_URL`
> Get the Render deploy hook from: Render Dashboard → Service → Settings → Deploy Hook

---

## ✅ Step 13 — Verification

### 13a — Backend

```powershell
# Test DOCX upload
curl -X POST http://localhost:8000/documents/upload -F "file=@test.docx"

# Test auth
curl -X POST http://localhost:8000/auth/signup -H "Content-Type: application/json" ^
  -d "{\"name\":\"Test User\",\"email\":\"test@test.com\",\"password\":\"secret123\",\"role\":\"student\"}"

# Test streaming (watch tokens arrive one by one)
curl -N -X POST http://localhost:8000/ask/stream ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"What is inertia?\",\"history\":[]}"

# Test rate limit (run >20 times quickly)
for /L %i in (1,1,25) do curl -s -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d "{\"question\":\"test\"}"
# Should get 429 Too Many Requests after 20
```

### 13b — Frontend visual checks

1. `http://localhost:3000` → **Login page** should appear first
2. Sign up as student → enter app → workspace appears as before
3. **Flashcards** → 3D flip cards instead of old flat cards
4. **Chat** → messages stream in token-by-token
5. Click a `[Doc 1, Pg 2]` badge → right panel slides in with PDF
6. Upload a `.docx` → should process successfully
7. **Teacher mode** → Engagement Table populated with real data

---

## 📁 Final File Structure After Phase 4

```
.github/
└── workflows/
    └── deploy.yml                         ← NEW

backend/
├── middleware/
│   └── auth.py                            ← NEW
├── routers/
│   ├── auth.py                            ← NEW
│   ├── qa.py                              ← MODIFIED (streaming, history)
│   └── documents.py                       ← MODIFIED (Supabase Storage)
├── services/
│   ├── document_processor.py              ← MODIFIED (DOCX, EPUB)
│   └── db_service.py                      ← MODIFIED (storage helpers)
├── config.py                              ← MODIFIED
├── main.py                                ← MODIFIED (auth, rate limit)
└── gunicorn.conf.py                       ← NEW

frontend/src/
├── components/
│   ├── LoginPage.jsx                      ← NEW
│   ├── Skeleton.jsx                       ← NEW
│   ├── FlashcardGrid3D.jsx                ← NEW
│   └── CitationSplitScreen.jsx            ← NEW
├── App.jsx                                ← MODIFIED (auth gate, 3D cards)
└── index.css                              ← MODIFIED (shimmer + slide keyframes)
```

---

## ⚡ Quick-Start Order

```
1.  pip install slowapi python-jose[cryptography] passlib[bcrypt] ebooklib
2.  cd frontend && npm install react-pdf
3.  Update requirements.txt (Step 1)
4.  Extend document_processor.py for DOCX + EPUB (Step 2)
5.  Update validators.py ALLOWED_EXTENSIONS (Step 2)
6.  Add slowapi to main.py (Step 3)
7.  Update config.py with JWT fields (Step 4a)
8.  Add JWT_SECRET to .env (Step 4a)
9.  Create backend/middleware/auth.py (Step 4b)
10. Create backend/routers/auth.py (Step 4c)
11. Add email + password_hash columns to Supabase users table (Step 4c)
12. Register auth router in main.py (Step 4d)
13. Add streaming /ask/stream endpoint to qa.py (Step 5a)
14. Add history[] to existing /ask endpoint (Step 5b)
15. Create Supabase Storage bucket "documents" (Step 6a)
16. Add storage helpers to db_service.py (Step 6b)
17. Update documents.py upload handler (Step 6c)
18. Create gunicorn.conf.py (Step 7)
19. Update Dockerfile CMD to gunicorn (Step 7b)
20. Create Skeleton.jsx + add CSS keyframes (Step 8)
21. Create FlashcardGrid3D.jsx (Step 9)
22. Replace FlashcardNotebook in App.jsx (Step 9)
23. Update ChatInterface.jsx with CitationText component (Step 10a)
24. Create CitationSplitScreen.jsx (Step 10b)
25. Create LoginPage.jsx (Step 11)
26. Add auth gate to App.jsx (Step 11)
27. Create .github/workflows/deploy.yml (Step 12)
28. Add GitHub secrets in repo settings (Step 12)
29. Run full verification (Step 13)
```

> ⚠️ **Auth breakage note:** Once JWT auth is added to protected endpoints, all existing `curl` test commands need an `Authorization: Bearer <token>` header. Add the token gate incrementally — start with just `/teacher/*` endpoints, then expand to all routes.
