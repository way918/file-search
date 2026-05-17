import { useState, useEffect, useCallback } from 'react'
import client from '../api/client'
import {
  Search, FileText, Download,
  X, Filter, Tag, Calendar, ChevronLeft, ChevronRight, Eye,
  ArrowUpDown,
} from 'lucide-react'
import DocumentViewer from '../components/DocumentViewer'

// ── 辅助函数 ─────────────────────────────────────────────────

function highlightText(text, keyword) {
  if (!text || !keyword) return text || ''
  const parts = text.split(new RegExp(`(${keyword.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi'))
  return parts.map((part, i) =>
    part.toLowerCase() === keyword.toLowerCase()
      ? `<mark>${part}</mark>`
      : part
  ).join('')
}

// ── 搜索页面 ─────────────────────────────────────────────────

export default function SearchPage() {
  // 搜索参数
  const [keyword, setKeyword] = useState('')
  const [searchTypeId, setSearchTypeId] = useState('')
  const [fileExt, setFileExt] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [page, setPage] = useState(1)
  const [sortBy, setSortBy] = useState('relevance')

  // 数据
  const [results, setResults] = useState(null)
  const [searchTypes, setSearchTypes] = useState([])
  const [loading, setLoading] = useState(false)
  const [showFilters, setShowFilters] = useState(false)
  const [siteName, setSiteName] = useState('合智数创文件检索系统')

  // 标签编辑
  const [editingFile, setEditingFile] = useState(null)
  const [editTags, setEditTags] = useState('')
  const [editTypeId, setEditTypeId] = useState('')

  // 初始化：获取检索类型
  useEffect(() => {
    client.get('/search-types')
      .then((res) => setSearchTypes(res.data))
      .catch(() => {})
  }, [])

  // 执行搜索
  const doSearch = useCallback(async (p = 1) => {
    setLoading(true)
    try {
      const params = { keyword, page: p, page_size: 20, sort_by: sortBy }
      if (searchTypeId) params.search_type_id = searchTypeId
      if (fileExt) params.file_ext = fileExt
      if (dateFrom) params.date_from = dateFrom
      if (dateTo) params.date_to = dateTo
      const res = await client.get('/search', { params })
      setResults(res.data)
      setPage(p)
    } catch (err) {
      console.error('搜索失败:', err)
    } finally {
      setLoading(false)
    }
  }, [keyword, searchTypeId, fileExt, dateFrom, dateTo, sortBy])

  // 首次加载：获取站点名称 + 检索类型 + 执行搜索
  useEffect(() => {
    client.get('/settings/site-name')
      .then((res) => { if (res.data?.site_name) setSiteName(res.data.site_name) })
      .catch(() => {})
    doSearch(1)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // 类型筛选变化时自动搜索
  useEffect(() => {
    doSearch(1)
  }, [searchTypeId]) // eslint-disable-line react-hooks/exhaustive-deps

  // 排序方式变化时自动搜索
  useEffect(() => {
    doSearch(1)
  }, [sortBy]) // eslint-disable-line react-hooks/exhaustive-deps

  const handleSearch = (e) => {
    e.preventDefault()
    doSearch(1)
  }

  // 文件预览（内联展开）
  const [expandedFileId, setExpandedFileId] = useState(null)
  const handlePreview = (file) => {
    setExpandedFileId(expandedFileId === file.id ? null : file.id)
  }

  // 下载文件（带认证）
  const handleDownload = async (file) => {
    try {
      const res = await client.get(`/files/download/${file.id}`, {
        responseType: 'blob',
      })
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', file.filename)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
    } catch (err) {
      alert('下载失败: ' + (err.response?.data?.detail || '未知错误'))
    }
  }

  // 更新标签
  const handleUpdateTags = async () => {
    if (!editingFile) return
    try {
      await client.put(`/files/${editingFile.id}`, {
        search_type_id: editTypeId ? parseInt(editTypeId) : null,
        custom_tags: editTags,
      })
      setEditingFile(null)
      doSearch(page)
    } catch (err) {
      alert('更新失败: ' + (err.response?.data?.detail || '未知错误'))
    }
  }

  // 文件格式列表
  const extOptions = ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'md', 'csv', 'py', 'java', 'js', 'ts', 'html', 'css', 'xml', 'json', 'yaml', 'yml']

  // 按类型快速筛选
  const handleTypeClick = (typeId) => {
    const newId = searchTypeId === String(typeId) ? '' : String(typeId)
    setSearchTypeId(newId)
    setKeyword('')
  }

  const sortOptions = [
    { value: 'relevance', label: '相关度' },
    { value: 'date_desc', label: '最新优先' },
    { value: 'date_asc', label: '最早优先' },
    { value: 'filename', label: '文件名' },
    { value: 'size', label: '文件大小' },
  ]

  return (
    <>
    <div className="max-w-7xl mx-auto">
          {/* ── 站点标题 ── */}
          <div className="text-center mb-8 pt-4">
            <div className="inline-flex items-center gap-4 mb-2">
              {/* 公司标识 */}
              <div className="w-14 h-14 rounded-xl bg-gradient-to-br from-primary-600 to-primary-800 flex items-center justify-center shadow-lg shadow-primary-200 dark:shadow-primary-950">
                <span className="text-white font-bold text-xl">合智</span>
              </div>
              <div className="text-left">
                <h1 className="text-2xl font-bold text-gray-900 dark:text-white tracking-wide">
                  {siteName}
                </h1>
                <p className="text-sm text-gray-500 dark:text-gray-400">
                  高效 · 精准 · 便捷 — 部门文件全文检索平台
                </p>
              </div>
            </div>
          </div>

          {/* ── 搜索栏 ── */}
          <form onSubmit={handleSearch} className="mb-4">
            <div className="flex gap-2">
              <div className="flex-1 relative">
                <Search size={20} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                <input
                  type="text"
                  value={keyword}
                  onChange={(e) => setKeyword(e.target.value)}
                  placeholder="搜索文件名..."
                  className="w-full pl-10 pr-4 py-3 rounded-xl border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-900 text-gray-900 dark:text-white focus:ring-2 focus:ring-primary-500 focus:border-transparent outline-none text-lg"
                />
              </div>
              <button
                type="submit"
                className="px-6 py-3 bg-primary-600 hover:bg-primary-700 text-white font-medium rounded-xl transition-colors"
              >
                搜索
              </button>
              <button
                type="button"
                onClick={() => setShowFilters(!showFilters)}
                className={`px-3 py-3 rounded-xl border transition-colors ${
                  showFilters
                    ? 'bg-primary-50 border-primary-300 text-primary-700 dark:bg-primary-950 dark:border-primary-700 dark:text-primary-300'
                    : 'border-gray-300 dark:border-gray-700 text-gray-500 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800'
                }`}
              >
                <Filter size={20} />
              </button>
            </div>

            {/* 高级筛选 */}
            {showFilters && (
              <div className="mt-3 p-4 bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div>
                  <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                    <Tag size={12} className="inline mr-1" />检索类型
                  </label>
                  <select
                    value={searchTypeId}
                    onChange={(e) => { setSearchTypeId(e.target.value); setKeyword(''); }}
                    className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm text-gray-900 dark:text-white outline-none focus:ring-2 focus:ring-primary-500"
                  >
                    <option value="">全部类型</option>
                    {searchTypes.map((t) => (
                      <option key={t.id} value={t.id}>{t.name} ({t.file_count})</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                    <FileText size={12} className="inline mr-1" />文件格式
                  </label>
                  <select
                    value={fileExt}
                    onChange={(e) => setFileExt(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm text-gray-900 dark:text-white outline-none focus:ring-2 focus:ring-primary-500"
                  >
                    <option value="">全部格式</option>
                    {extOptions.map((ext) => (
                      <option key={ext} value={ext}>.{ext}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                    <Calendar size={12} className="inline mr-1" />开始日期
                  </label>
                  <input
                    type="date"
                    value={dateFrom}
                    onChange={(e) => setDateFrom(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm text-gray-900 dark:text-white outline-none focus:ring-2 focus:ring-primary-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                    <Calendar size={12} className="inline mr-1" />结束日期
                  </label>
                  <input
                    type="date"
                    value={dateTo}
                    onChange={(e) => setDateTo(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm text-gray-900 dark:text-white outline-none focus:ring-2 focus:ring-primary-500"
                  />
                </div>
              </div>
            )}
          </form>

          {/* ── 检索类型快捷标签 ── */}
          <div className="flex flex-wrap items-center gap-2 mb-4">
            <button
              onClick={() => { setSearchTypeId(''); setKeyword(''); }}
              className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
                !searchTypeId
                  ? 'bg-primary-600 text-white shadow-sm'
                  : 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-700'
              }`}
            >
              全部
            </button>
            {searchTypes.map((t) => (
              <button
                key={t.id}
                onClick={() => handleTypeClick(t.id)}
                className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
                  searchTypeId === String(t.id)
                    ? 'bg-primary-600 text-white shadow-sm'
                    : 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-700'
                }`}
              >
                {t.name} ({t.file_count})
              </button>
            ))}
          </div>

          {/* ── 结果统计 + 排序 ── */}
          {results && (
            <div className="flex items-center justify-between mb-4">
              <div className="text-sm text-gray-500 dark:text-gray-400">
                共 <span className="font-semibold text-gray-900 dark:text-white">{results.total}</span> 个文件
                {keyword && <> — "<span className="font-semibold text-gray-900 dark:text-white">{keyword}</span>"</>}
                {searchTypeId && <> — 类型: <span className="font-semibold text-gray-900 dark:text-white">{searchTypes.find(t => String(t.id) === searchTypeId)?.name}</span></>}
              </div>
              <div className="flex items-center gap-2">
                <ArrowUpDown size={16} className="text-gray-400" />
                <select
                  value={sortBy}
                  onChange={(e) => { setSortBy(e.target.value); setPage(1); }}
                  className="px-3 py-1.5 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm text-gray-700 dark:text-gray-300 outline-none focus:ring-2 focus:ring-primary-500"
                >
                  {sortOptions.map((opt) => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                  ))}
                </select>
              </div>
            </div>
          )}

          {/* 搜索结果列表 */}
          <div className="space-y-3">
            {loading && (
              <div className="text-center py-12 text-gray-400">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600 mx-auto mb-3" />
                搜索中...
              </div>
            )}

            {!loading && results?.items?.length === 0 && (
              <div className="text-center py-16 text-gray-400">
                <Search size={48} className="mx-auto mb-4 opacity-30" />
                <p className="text-lg">未找到匹配的文件</p>
                <p className="text-sm mt-1">尝试更换关键词或筛选条件</p>
              </div>
            )}

            {!loading && results?.items?.map((file, i) => (
              <div
                key={file.id}
                className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-4 hover:border-primary-300 dark:hover:border-primary-700 transition-colors group"
              >
                <div className="flex items-start gap-3">
                  {/* 文件编号 */}
                  <span className="text-xs text-gray-400 dark:text-gray-500 font-mono mt-0.5 shrink-0 w-8 text-right">
                    {(page - 1) * 20 + i + 1}
                  </span>
                  <div className="flex items-start justify-between gap-4 flex-1 min-w-0">
                  <div className="flex-1 min-w-0">
                    {/* 文件名 */}
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-xs px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-500 dark:text-gray-400 font-mono">
                        .{file.file_ext}
                      </span>
                      <span className="text-xs px-2 py-0.5 rounded bg-primary-50 dark:bg-primary-950 text-primary-600 dark:text-primary-400">
                        {file.search_type_name}
                      </span>
                      <h3
                        className="text-base font-medium text-gray-900 dark:text-white truncate"
                        dangerouslySetInnerHTML={{
                          __html: highlightText(file.filename, keyword),
                        }}
                      />
                    </div>

                    {/* 摘要 */}
                    {file.summary && (
                      <p
                        className="text-sm text-gray-500 dark:text-gray-400 line-clamp-2 mt-1"
                        dangerouslySetInnerHTML={{
                          __html: highlightText(file.summary, keyword),
                        }}
                      />
                    )}

                    {/* 标签 */}
                    {file.custom_tags && (
                      <div className="flex flex-wrap gap-1 mt-2">
                        {file.custom_tags.split(',').filter(Boolean).map((tag, i) => (
                          <span
                            key={i}
                            className="text-xs px-2 py-0.5 rounded-full bg-blue-50 dark:bg-blue-950 text-blue-600 dark:text-blue-400"
                          >
                            {tag.trim()}
                          </span>
                        ))}
                      </div>
                    )}

                    {/* 元信息 */}
                    <div className="flex gap-4 mt-2 text-xs text-gray-400 dark:text-gray-500">
                      <span>{file.file_size_display}</span>
                      <span>{file.file_mtime}</span>
                    </div>
                  </div>

                  {/* 操作按钮 */}
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      onClick={() => handlePreview(file)}
                      className={`p-2 rounded-lg transition-colors ${
                        expandedFileId === file.id
                          ? 'bg-primary-50 dark:bg-primary-950 text-primary-600'
                          : 'hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400 hover:text-primary-600'
                      }`}
                      title={expandedFileId === file.id ? '收起' : '预览'}
                    >
                      <Eye size={18} />
                    </button>
                    <button
                      onClick={() => handleDownload(file)}
                      className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400 hover:text-primary-600 transition-colors"
                      title="下载"
                    >
                      <Download size={18} />
                    </button>
                    <button
                      onClick={() => {
                        setEditingFile(file)
                        setEditTags(file.custom_tags || '')
                        setEditTypeId(file.search_type_id ? String(file.search_type_id) : '')
                      }}
                      className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400 hover:text-primary-600 transition-colors"
                      title="编辑标签"
                    >
                      <Tag size={18} />
                    </button>
                  </div>
                </div>
                </div>

                {/* ── 内联文档查看器 ── */}
                {expandedFileId === file.id && (
                  <DocumentViewer
                    file={file}
                    onClose={() => setExpandedFileId(null)}
                    onDownload={() => handleDownload(file)}
                  />
                )}
              </div>
            ))}
          </div>

          {/* 分页 */}
          {results && results.total_pages > 1 && (
            <div className="flex items-center justify-center gap-2 mt-8">
              <button
                onClick={() => doSearch(page - 1)}
                disabled={page <= 1}
                className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 disabled:opacity-30 disabled:cursor-not-allowed text-gray-500"
              >
                <ChevronLeft size={20} />
              </button>
              <span className="text-sm text-gray-500 dark:text-gray-400 px-4">
                第 {page} / {results.total_pages} 页
              </span>
              <button
                onClick={() => doSearch(page + 1)}
                disabled={page >= results.total_pages}
                className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 disabled:opacity-30 disabled:cursor-not-allowed text-gray-500"
              >
                <ChevronRight size={20} />
              </button>
            </div>
          )}
      </div>

      {/* ── 标签编辑弹窗 ── */}
      {editingFile && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setEditingFile(null)}>
          <div
            className="bg-white dark:bg-gray-900 rounded-2xl shadow-2xl w-full max-w-md p-6"
            onClick={(e) => e.stopPropagation()}
          >
            <h3 className="font-semibold text-gray-900 dark:text-white mb-4">
              编辑标签 — {editingFile.filename}
            </h3>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  检索类型
                </label>
                <select
                  value={editTypeId}
                  onChange={(e) => setEditTypeId(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm"
                >
                  <option value="">未分类</option>
                  {searchTypes.map((t) => (
                    <option key={t.id} value={t.id}>{t.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  自定义标签 (逗号分隔)
                </label>
                <input
                  type="text"
                  value={editTags}
                  onChange={(e) => setEditTags(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm"
                  placeholder="例如: 重要, 2024年度, 已审核"
                />
              </div>
              <div className="flex gap-2 justify-end">
                <button
                  onClick={() => setEditingFile(null)}
                  className="px-4 py-2 rounded-lg border border-gray-300 dark:border-gray-700 text-sm hover:bg-gray-100 dark:hover:bg-gray-800"
                >
                  取消
                </button>
                <button
                  onClick={handleUpdateTags}
                  className="px-4 py-2 rounded-lg bg-primary-600 hover:bg-primary-700 text-white text-sm"
                >
                  保存
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
