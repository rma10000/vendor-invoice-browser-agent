
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from agent import InvoiceAgent

agent = InvoiceAgent()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create two sample invoices on startup: one valid with PII, one missing VAT
    docs = agent.cfg.data_dir / "portal_docs"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "INV101.txt").write_text(
        "Invoice: INV101\nVAT: GB123456789\nSort Code: 20-00-00\nTotal: GBP 1200.00\n",
        encoding="utf-8",
    )
    (docs / "INV102.txt").write_text(
        "Invoice: INV102\nVAT: MISSING\nTotal: GBP 595.00\n",
        encoding="utf-8",
    )
    yield


app = FastAPI(title="Vendor Invoice Reconciler", lifespan=lifespan)

HTML_PAGE = """
<!DOCTYPE html>
<html><body style="font-family:sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem">
  <h2>Vendor Invoice Reconciler</h2>
  <p>Select Playwright browser collection or direct file upload. Personal details are masked locally.</p>

  <form id="bForm" onsubmit="run('/browser', this, event)" style="margin-bottom:1rem;padding:1rem;border:1px solid #ccc">
    <strong>Mode 1: Playwright Browser</strong><br><br>
    <input name="portal_url" value="http://127.0.0.1:8000/portal" style="width:70%" />
    <input name="user_prompt" placeholder="Optional summary note" style="width:70%;margin-top:4px" />
    <button type="submit">Run Browser</button>
  </form>

  <form id="uForm" onsubmit="run('/upload', this, event)" style="margin-bottom:1rem;padding:1rem;border:1px solid #ccc">
    <strong>Mode 2: Direct File Upload (PDF, Image, CSV, XLSX, TXT)</strong><br><br>
    <input type="file" name="files" multiple required />
    <input name="user_prompt" placeholder="Optional summary note" style="width:70%;margin-top:4px" />
    <button type="submit">Upload Files</button>
  </form>

  <form onsubmit="run('/ask', this, event)" style="margin-bottom:1rem;padding:1rem;border:1px solid #ccc">
    <strong>Ask the Ledger</strong><br><br>
    <input name="question" placeholder="Which invoices need review?" style="width:70%" required />
    <button type="submit">Ask</button>
  </form>

  <pre id="out" style="background:#111;color:#0f0;padding:1rem;overflow:auto">Ready.</pre>

  <script>
    async function run(url, form, e) {
      e.preventDefault();
      const res = await fetch(url, { method: 'POST', body: new FormData(form) });
      document.getElementById('out').textContent = JSON.stringify(await res.json(), null, 2);
    }
  </script>
</body></html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML_PAGE


@app.get("/portal", response_class=HTMLResponse)
def mock_portal() -> str:
    return (
        '<html><body><h3>Mock Portal</h3>'
        '<a href="/dl/INV101.txt" download="INV101.txt">INV101</a> | '
        '<a href="/dl/INV102.txt" download="INV102.txt">INV102</a>'
        "</body></html>"
    )


@app.get("/dl/{name}")
def download_doc(name: str) -> FileResponse:
    target = agent.cfg.data_dir / "portal_docs" / Path(name).name
    if not target.exists():
        raise HTTPException(404, "Not found")
    return FileResponse(target, filename=target.name)


@app.post("/browser")
def run_browser(portal_url: str = Form(...), user_prompt: str = Form("")) -> dict:
    try:
        items = agent.run_browser(portal_url, user_prompt)
        return {"results": [r.model_dump() for r in items]}
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/upload")
async def run_upload(files: list[UploadFile] = File(...), user_prompt: str = Form("")) -> dict:
    up_dir = agent.cfg.data_dir / "uploads"
    up_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = agent.cfg.max_upload_mb * 1024 * 1024
    results: list[dict] = list()
    try:
        for f in files:
            raw = await f.read()
            if len(raw) > max_bytes:
                raise ValueError("File exceeds size limit")
            dest = up_dir / Path(f.filename or "file.txt").name
            dest.write_bytes(raw)
            results.append(agent.process_file(dest, user_prompt).model_dump())
        return {"results": results}
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/ask")
def ask(question: str = Form(...)) -> dict:
    return {"answer": agent.ask(question)}