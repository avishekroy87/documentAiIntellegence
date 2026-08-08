import React, {useState} from 'react'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function App(){
  const [file, setFile] = useState(null)
  const [tokens, setTokens] = useState([])
  const [rid, setRid] = useState(null)
  const [previewHtml, setPreviewHtml] = useState('')
  const [mapping, setMapping] = useState({})

  async function upload(e){
    e.preventDefault()
    if(!file) return
    const fd = new FormData()
    fd.append('file', file)
    const res = await fetch(`${API}/refs`, { method: 'POST', body: fd })
    const j = await res.json()
    setTokens(j.tokens)
    setRid(j.id)
  }

  async function loadPreview(){
    if(!rid) return
    const res = await fetch(`${API}/refs/${rid}/preview`)
    const j = await res.json()
    setPreviewHtml(j.html)
  }

  function updateMapping(key, val){
    setMapping(m => ({...m, [key]: val}))
  }

  async function populate(){
    if(!rid) return
    const res = await fetch(`${API}/refs/${rid}/populate`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({mapping, download_filename: 'populated.docx'})
    })
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'populated.docx'
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  }

  return (
    <div style={{padding:20,fontFamily:'sans-serif'}}>
      <h2>Docx Reference Uploader</h2>
      <form onSubmit={upload}>
        <input type="file" accept=".docx" onChange={e=>setFile(e.target.files[0])} />
        <button type="submit">Upload</button>
      </form>

      {tokens.length>0 && (
        <div style={{marginTop:20}}>
          <h3>Detected tokens</h3>
          {tokens.map(t=> (
            <div key={t} style={{marginBottom:8}}>
              <label>{t}: </label>
              <input onChange={e=>updateMapping(t, e.target.value)} />
            </div>
          ))}
          <button onClick={loadPreview}>Load Preview</button>
          <button onClick={populate} style={{marginLeft:8}}>Populate & Download</button>
        </div>
      )}

      {previewHtml && (
        <div style={{marginTop:20}}>
          <h3>Preview</h3>
          <div dangerouslySetInnerHTML={{__html: previewHtml}} style={{border:'1px solid #ddd', padding:12}} />
        </div>
      )}
    </div>
  )
}
