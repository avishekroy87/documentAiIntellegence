import os
import re
import uuid
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict
from pathlib import Path
import shutil
import mammoth
from docx import Document

BASE_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = BASE_DIR / "storage"
STORAGE_DIR.mkdir(exist_ok=True)

app = FastAPI(title="Docx Reference Uploader")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TOKEN_RE = re.compile(r"{{\s*([a-zA-Z0-9_\.]+)\s*}}")

# Simple metadata store in-memory for scaffold
METADATA: Dict[str, Dict] = {}


def extract_tokens_from_docx(path: Path):
    doc = Document(path)
    text = []
    for p in doc.paragraphs:
        text.append(p.text)
    # also check tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                text.append(cell.text)
    joined = "\n".join(text)
    tokens = set(TOKEN_RE.findall(joined))
    return sorted(tokens)


@app.post("/refs")
async def upload_ref(file: UploadFile = File(...)):
    if not file.filename.lower().endswith('.docx'):
        raise HTTPException(status_code=400, detail="Only .docx files are supported")
    rid = str(uuid.uuid4())
    save_dir = STORAGE_DIR / rid
    save_dir.mkdir()
    file_path = save_dir / file.filename
    with open(file_path, 'wb') as out:
        shutil.copyfileobj(file.file, out)
    tokens = extract_tokens_from_docx(file_path)
    METADATA[rid] = {
        'id': rid,
        'filename': file.filename,
        'tokens': tokens,
        'path': str(file_path)
    }
    return JSONResponse({'id': rid, 'tokens': tokens})


@app.get("/refs/{rid}")
async def get_ref(rid: str):
    meta = METADATA.get(rid)
    if not meta:
        raise HTTPException(status_code=404, detail='Not found')
    return meta


@app.get("/refs/{rid}/preview")
async def preview_ref(rid: str):
    meta = METADATA.get(rid)
    if not meta:
        raise HTTPException(status_code=404, detail='Not found')
    path = meta['path']
    with open(path, 'rb') as docx_file:
        result = mammoth.convert_to_html(docx_file)
        html = result.value
    return JSONResponse({"html": html})


@app.post("/refs/{rid}/populate")
async def populate_ref(rid: str, request: Request):
    meta = METADATA.get(rid)
    if not meta:
        raise HTTPException(status_code=404, detail='Not found')
    data = await request.json()
    # data expected: { "mapping": { "first_name": "Alice" }, "download_filename": "out.docx" }
    mapping = data.get('mapping', {})
    download_name = data.get('download_filename', f"populated-{meta['filename']}")
    src_path = Path(meta['path'])
    doc = Document(src_path)

    def replace_in_text(text: str):
        def repl(m):
            key = m.group(1).strip()
            return str(mapping.get(key, m.group(0)))
        return TOKEN_RE.sub(repl, text)

    for p in doc.paragraphs:
        if TOKEN_RE.search(p.text):
            inline = p.runs
            # naive approach: rebuild paragraph text by replacing tokens and setting single run
            new_text = replace_in_text(p.text)
            # clear runs
            for i in range(len(inline)-1, -1, -1):
                p._element.remove(inline[i]._element)
            p.add_run(new_text)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if TOKEN_RE.search(cell.text):
                    new_text = replace_in_text(cell.text)
                    # clear existing paragraphs
                    cell._element.clear_content()
                    cell.text = new_text

    out_path = src_path.parent / download_name
    doc.save(out_path)

    def iterfile():
        with open(out_path, 'rb') as f:
            yield from f

    return StreamingResponse(iterfile(), media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document', headers={'Content-Disposition': f'attachment; filename="{download_name}"'})
