import { useState, useEffect, useRef } from 'react'
import client from '../api/client'
import {
  ChevronLeft, ChevronRight, ZoomIn, ZoomOut,
  Download, X, FileText, Loader2,
} from 'lucide-react'

// 按需加载重型库
let _pdfjsModule = null
async function getPdfJs() {
  if (!_pdfjsModule) {
    _pdfjsModule = await import('pdfjs-dist')
    _pdfjsModule.GlobalWorkerOptions.workerSrc = '/pdf.worker.min.mjs'
  }
  return _pdfjsModule
}

let _mammothModule = null
async function getMammoth() {
  if (!_mammothModule) {
    _mammothModule = await import('mammoth')
  }
  return _mammothModule
}

export default function DocumentViewer({ file, onClose, onDownload }) {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [viewType, setViewType] = useState('')

  // PDF state
  const [pdfDoc, setPdfDoc] = useState(null)
  const [pageNum, setPageNum] = useState(1)
  const [totalPages, setTotalPages] = useState(0)
  const [scale, setScale] = useState(1.3)

  // DOCX/Text state
  const [htmlContent, setHtmlContent] = useState('')
  const [textContent, setTextContent] = useState('')

  useEffect(() => {
    loadContent()
  }, [file.id])

  const loadContent = async () => {
    setLoading(true)
    setError('')
    const ext = (file.file_ext || '').toLowerCase()

    try {
      if (ext === 'pdf') {
        await loadPdf()
      } else if (ext === 'docx') {
        await loadDocx()
      } else {
        await loadText()
      }
    } catch (e) {
      setError('文件加载失败: ' + (e.message || '未知错误'))
      setLoading(false)
    }
  }

  // ── PDF（pdfjs-dist 渲染） ──
  const loadPdf = async () => {
    setViewType('pdf')
    try {
      const pdfjsLib = await getPdfJs()
      // 通过 axios 获取 PDF 二进制（带认证），再传给 pdfjs
      const res = await client.get(`/files/download/${file.id}`, { responseType: 'arraybuffer' })
      const pdf = await pdfjsLib.getDocument({ data: new Uint8Array(res.data) }).promise
      setPdfDoc(pdf)
      setTotalPages(pdf.numPages)
      setPageNum(1)
      setLoading(false)
    } catch (e) {
      throw new Error('PDF 加载失败: ' + (e.message || '未知错误'))
    }
  }

  // ── DOCX（mammoth 转 HTML） ──
  const loadDocx = async () => {
    setViewType('docx')
    try {
      const res = await client.get(`/files/download/${file.id}`, { responseType: 'arraybuffer' })
      const mammoth = await getMammoth()
      const result = await mammoth.convertToHtml({ arrayBuffer: res.data })
      setHtmlContent(result.value || '<p>(无内容)</p>')
      setLoading(false)
    } catch {
      // 降级：用后端提取的纯文本
      try {
        const previewRes = await client.get(`/files/preview/${file.id}`)
        setTextContent(previewRes.data.content || '(无法提取文本)')
        setViewType('text')
        setLoading(false)
      } catch (e) {
        throw e
      }
    }
  }

  // ── 纯文本 / Office 文本 ──
  const loadText = async () => {
    setViewType('text')
    try {
      const res = await client.get(`/files/preview/${file.id}`)
      const content = res.data.content
      if (!content || content === '(无法提取文本内容)') {
        setError('该文件无法提取文本内容，请下载后查看')
        setLoading(false)
        return
      }
      setTextContent(content)
      setLoading(false)
    } catch (e) {
      throw e
    }
  }

  return (
    <div className="bg-gray-50 dark:bg-gray-950 rounded-b-xl border-t border-gray-200 dark:border-gray-800">
      {/* 工具栏 */}
      <div className="flex items-center justify-between px-4 py-2 bg-white dark:bg-gray-900 border-b border-gray-100 dark:border-gray-800/50 sticky top-0 z-10">
        <div className="flex items-center gap-3 text-sm min-w-0">
          <span className="font-medium text-gray-700 dark:text-gray-300 truncate">
            {file.filename}
          </span>
          {viewType === 'pdf' && totalPages > 0 && (
            <span className="text-gray-400 shrink-0">— 第 {pageNum} / {totalPages} 页</span>
          )}
        </div>

        <div className="flex items-center gap-1 shrink-0">
          {viewType === 'pdf' && (
            <>
              <button onClick={() => setScale(s => Math.max(0.5, s - 0.2))}
                className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-500" title="缩小">
                <ZoomOut size={16} />
              </button>
              <span className="text-xs text-gray-400 w-10 text-center">{Math.round(scale * 100)}%</span>
              <button onClick={() => setScale(s => Math.min(3, s + 0.2))}
                className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-500" title="放大">
                <ZoomIn size={16} />
              </button>
              <span className="w-px h-5 bg-gray-200 dark:bg-gray-700 mx-1" />
              <button onClick={() => setPageNum(p => Math.max(1, p - 1))}
                disabled={pageNum <= 1}
                className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-500 disabled:opacity-30">
                <ChevronLeft size={16} />
              </button>
              <input type="number" value={pageNum}
                onChange={(e) => { const v = parseInt(e.target.value); if (v >= 1 && v <= totalPages) setPageNum(v) }}
                className="w-12 text-center text-xs px-1 py-1 rounded border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300"
                min={1} max={totalPages} />
              <button onClick={() => setPageNum(p => Math.min(totalPages, p + 1))}
                disabled={pageNum >= totalPages}
                className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-500 disabled:opacity-30">
                <ChevronRight size={16} />
              </button>
            </>
          )}

          <span className="w-px h-5 bg-gray-200 dark:bg-gray-700 mx-1" />

          <button onClick={onDownload}
            className="flex items-center gap-1 px-3 py-1.5 bg-primary-600 hover:bg-primary-700 text-white rounded text-xs font-medium">
            <Download size={14} />下载
          </button>
          <button onClick={onClose}
            className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400">
            <X size={18} />
          </button>
        </div>
      </div>

      {/* 内容区 */}
      <div className="overflow-auto" style={{ maxHeight: '75vh' }}>
        {loading && (
          <div className="flex items-center justify-center py-20 text-gray-400">
            <Loader2 size={24} className="animate-spin mr-2" />
            正在加载文档...
          </div>
        )}

        {error && (
          <div className="flex flex-col items-center justify-center py-20 text-gray-400">
            <FileText size={48} className="mb-3 opacity-30" />
            <p className="text-sm">{error}</p>
            <p className="text-xs mt-1">请下载后使用本地应用查看</p>
          </div>
        )}

        {/* PDF Canvas 渲染 */}
        {!loading && !error && viewType === 'pdf' && (
          <div className="flex justify-center p-4">
            <PdfPage pdfDoc={pdfDoc} pageNum={pageNum} scale={scale} />
          </div>
        )}

        {/* DOCX HTML 渲染 */}
        {!loading && !error && viewType === 'docx' && htmlContent && (
          <div className="docx-content px-8 py-6 max-w-3xl mx-auto"
            dangerouslySetInnerHTML={{ __html: htmlContent }} />
        )}

        {/* 纯文本渲染 */}
        {!loading && !error && viewType === 'text' && textContent && (
          <div className="px-6 py-4">
            <pre className="text-sm text-gray-700 dark:text-gray-300 whitespace-pre-wrap font-sans leading-relaxed max-w-4xl mx-auto bg-white dark:bg-gray-900 rounded-lg border border-gray-100 dark:border-gray-800 p-6">
              {textContent}
            </pre>
          </div>
        )}
      </div>
    </div>
  )
}

// ── PDF 单页 Canvas 渲染 ──
function PdfPage({ pdfDoc, pageNum, scale }) {
  const canvasRef = useRef(null)
  const [rendering, setRendering] = useState(false)

  useEffect(() => {
    if (!pdfDoc) return
    let cancelled = false

    ;(async () => {
      setRendering(true)
      try {
        const page = await pdfDoc.getPage(pageNum)
        const viewport = page.getViewport({ scale })
        const canvas = canvasRef.current
        if (!canvas || cancelled) return

        canvas.width = viewport.width
        canvas.height = viewport.height
        const ctx = canvas.getContext('2d')
        await page.render({ canvasContext: ctx, viewport }).promise
      } catch { /* ignore */ }
      if (!cancelled) setRendering(false)
    })()

    return () => { cancelled = true }
  }, [pdfDoc, pageNum, scale])

  return (
    <div className="relative">
      {rendering && (
        <div className="absolute inset-0 flex items-center justify-center bg-white/50 dark:bg-gray-950/50">
          <Loader2 size={20} className="animate-spin text-primary-600" />
        </div>
      )}
      <canvas ref={canvasRef} className="shadow-lg rounded" />
    </div>
  )
}
