import { useState, useEffect } from 'react'
import client from '../api/client'
import {
  Users, Tag, Settings,
  Plus, Trash2, Edit3, RefreshCw, HardDrive,
  FolderOpen, Folder, ChevronRight, ArrowUp, Check, X, MapPin,
} from 'lucide-react'
import { browsePath, updateFileStoragePath as updatePath } from '../api/settings'

// ── 管理面板主页面 ────────────────────────────────────────────

export default function AdminPage() {
  const [tab, setTab] = useState('types'); // types | users | files | settings

  return (
    <div>
      {/* Tab 导航 */}
      <div className="border-b border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 rounded-t-xl">
        <div className="max-w-6xl mx-auto px-4 flex gap-0">
          {[
            { key: 'types', label: '检索类型', icon: Tag },
            { key: 'users', label: '用户管理', icon: Users },
            { key: 'files', label: '文件管理', icon: HardDrive },
            { key: 'settings', label: '系统设置', icon: Settings },
          ].map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              onClick={() => setTab(key)}
              className={`flex items-center gap-2 px-5 py-3 text-sm font-medium border-b-2 transition-colors ${
                tab === key
                  ? 'border-primary-600 text-primary-600'
                  : 'border-transparent text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'
              }`}
            >
              <Icon size={16} />
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Tab 内容 */}
      <div className="max-w-6xl mx-auto px-4 py-6">
        {tab === 'types' && <SearchTypesTab />}
        {tab === 'users' && <UsersTab />}
        {tab === 'files' && <FilesTab />}
        {tab === 'settings' && <SettingsTab />}
      </div>
    </div>
  )
}

// ── 检索类型管理 ──────────────────────────────────────────────

function SearchTypesTab() {
  const [types, setTypes] = useState([])
  const [loading, setLoading] = useState(true)
  const [editing, setEditing] = useState(null) // { id, name, sort_order }
  const [newName, setNewName] = useState('')

  const load = async () => {
    try {
      const res = await client.get('/search-types')
      setTypes(res.data)
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleAdd = async () => {
    if (!newName.trim()) return
    try {
      await client.post('/search-types', { name: newName.trim(), sort_order: 0 })
      setNewName('')
      load()
    } catch (err) {
      alert('添加失败: ' + (err.response?.data?.detail || ''))
    }
  }

  const handleUpdate = async (id) => {
    if (!editing) return
    try {
      await client.put(`/search-types/${id}`, {
        name: editing.name,
        sort_order: editing.sort_order,
      })
      setEditing(null)
      load()
    } catch (err) {
      alert('更新失败: ' + (err.response?.data?.detail || ''))
    }
  }

  const handleDelete = async (id, name) => {
    if (!confirm(`确定删除"${name}"？关联的文件将变为"未分类"。`)) return
    try {
      await client.delete(`/search-types/${id}`)
      load()
    } catch (err) {
      alert('删除失败: ' + (err.response?.data?.detail || ''))
    }
  }

  if (loading) return <div className="text-center py-8 text-gray-400">加载中...</div>

  return (
    <div>
      <div className="flex gap-2 mb-6">
        <input
          type="text"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleAdd()}
          placeholder="输入新类型名称"
          className="flex-1 max-w-xs px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-900 text-sm outline-none focus:ring-2 focus:ring-primary-500"
        />
        <button
          onClick={handleAdd}
          className="flex items-center gap-1 px-4 py-2 bg-primary-600 hover:bg-primary-700 text-white rounded-lg text-sm font-medium"
        >
          <Plus size={16} />
          添加
        </button>
      </div>

      <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-200 dark:border-gray-800 text-left text-gray-500 dark:text-gray-400">
              <th className="px-4 py-3 font-medium">名称</th>
              <th className="px-4 py-3 font-medium">排序</th>
              <th className="px-4 py-3 font-medium">文件数</th>
              <th className="px-4 py-3 font-medium">操作</th>
            </tr>
          </thead>
          <tbody>
            {types.map((t) => (
              <tr key={t.id} className="border-b border-gray-100 dark:border-gray-800/50 last:border-0">
                <td className="px-4 py-3">
                  {editing?.id === t.id ? (
                    <input
                      value={editing.name}
                      onChange={(e) => setEditing({ ...editing, name: e.target.value })}
                      className="px-2 py-1 rounded border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm w-full"
                    />
                  ) : (
                    <span className="text-gray-900 dark:text-white">{t.name}</span>
                  )}
                </td>
                <td className="px-4 py-3">
                  {editing?.id === t.id ? (
                    <input
                      type="number"
                      value={editing.sort_order}
                      onChange={(e) => setEditing({ ...editing, sort_order: parseInt(e.target.value) || 0 })}
                      className="px-2 py-1 rounded border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm w-20"
                    />
                  ) : (
                    <span className="text-gray-500">{t.sort_order}</span>
                  )}
                </td>
                <td className="px-4 py-3 text-gray-500">{t.file_count}</td>
                <td className="px-4 py-3">
                  <div className="flex gap-1">
                    {editing?.id === t.id ? (
                      <>
                        <button
                          onClick={() => handleUpdate(t.id)}
                          className="px-2 py-1 bg-green-600 hover:bg-green-700 text-white rounded text-xs"
                        >
                          保存
                        </button>
                        <button
                          onClick={() => setEditing(null)}
                          className="px-2 py-1 bg-gray-300 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded text-xs"
                        >
                          取消
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          onClick={() => setEditing({ id: t.id, name: t.name, sort_order: t.sort_order })}
                          className="p-1 rounded hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400 hover:text-primary-600"
                        >
                          <Edit3 size={14} />
                        </button>
                        <button
                          onClick={() => handleDelete(t.id, t.name)}
                          className="p-1 rounded hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400 hover:text-red-600"
                        >
                          <Trash2 size={14} />
                        </button>
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
            {types.length === 0 && (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-gray-400">暂无检索类型</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// ── 用户管理 ──────────────────────────────────────────────────

function UsersTab() {
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({ username: '', password: '', display_name: '', role: 'user' })
  const [resetPwd, setResetPwd] = useState(null) // { id, username }
  const [newPwd, setNewPwd] = useState('')

  const load = async () => {
    try {
      const res = await client.get('/users')
      setUsers(res.data)
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleCreate = async () => {
    if (!form.username.trim() || !form.password.trim()) {
      alert('用户名和密码不能为空')
      return
    }
    try {
      await client.post('/users', form)
      setShowForm(false)
      setForm({ username: '', password: '', display_name: '', role: 'user' })
      load()
    } catch (err) {
      alert('创建失败: ' + (err.response?.data?.detail || ''))
    }
  }

  const handleToggleActive = async (user) => {
    try {
      await client.put(`/users/${user.id}`, {
        display_name: user.display_name,
        role: user.role,
        is_active: !user.is_active,
      })
      load()
    } catch (err) {
      alert('操作失败: ' + (err.response?.data?.detail || ''))
    }
  }

  const handleResetPwd = async () => {
    if (!resetPwd || !newPwd.trim()) return
    try {
      await client.post(`/users/${resetPwd.id}/reset-password`, { new_password: newPwd })
      setResetPwd(null)
      setNewPwd('')
      alert('密码重置成功')
    } catch (err) {
      alert('重置失败: ' + (err.response?.data?.detail || ''))
    }
  }

  if (loading) return <div className="text-center py-8 text-gray-400">加载中...</div>

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h3 className="text-lg font-semibold text-gray-900 dark:text-white">用户列表</h3>
        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-1 px-4 py-2 bg-primary-600 hover:bg-primary-700 text-white rounded-lg text-sm font-medium"
        >
          <Plus size={16} />
          新建用户
        </button>
      </div>

      {showForm && (
        <div className="mb-6 p-4 bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              placeholder="用户名"
              value={form.username}
              onChange={(e) => setForm({ ...form, username: e.target.value })}
              className="px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm outline-none focus:ring-2 focus:ring-primary-500"
            />
            <input
              type="password"
              placeholder="密码"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              className="px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm outline-none focus:ring-2 focus:ring-primary-500"
            />
            <input
              placeholder="显示名称"
              value={form.display_name}
              onChange={(e) => setForm({ ...form, display_name: e.target.value })}
              className="px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm outline-none focus:ring-2 focus:ring-primary-500"
            />
            <select
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
              className="px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm outline-none focus:ring-2 focus:ring-primary-500"
            >
              <option value="user">普通用户</option>
              <option value="admin">管理员</option>
            </select>
          </div>
          <div className="flex gap-2">
            <button
              onClick={handleCreate}
              className="px-4 py-2 bg-green-600 hover:bg-green-700 text-white rounded-lg text-sm font-medium"
            >
              创建
            </button>
            <button
              onClick={() => setShowForm(false)}
              className="px-4 py-2 border border-gray-300 dark:border-gray-700 rounded-lg text-sm hover:bg-gray-100 dark:hover:bg-gray-800"
            >
              取消
            </button>
          </div>
        </div>
      )}

      <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-200 dark:border-gray-800 text-left text-gray-500 dark:text-gray-400">
              <th className="px-4 py-3 font-medium">用户名</th>
              <th className="px-4 py-3 font-medium">显示名称</th>
              <th className="px-4 py-3 font-medium">角色</th>
              <th className="px-4 py-3 font-medium">状态</th>
              <th className="px-4 py-3 font-medium">创建时间</th>
              <th className="px-4 py-3 font-medium">操作</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className="border-b border-gray-100 dark:border-gray-800/50 last:border-0">
                <td className="px-4 py-3 font-medium text-gray-900 dark:text-white">{u.username}</td>
                <td className="px-4 py-3 text-gray-500">{u.display_name}</td>
                <td className="px-4 py-3">
                  <span className={`text-xs px-2 py-0.5 rounded-full ${
                    u.role === 'admin'
                      ? 'bg-purple-50 dark:bg-purple-950 text-purple-600 dark:text-purple-400'
                      : 'bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400'
                  }`}>
                    {u.role === 'admin' ? '管理员' : '用户'}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <button
                    onClick={() => handleToggleActive(u)}
                    className={`text-xs px-2 py-0.5 rounded-full ${
                      u.is_active
                        ? 'bg-green-50 dark:bg-green-950 text-green-600 dark:text-green-400'
                        : 'bg-red-50 dark:bg-red-950 text-red-600 dark:text-red-400'
                    }`}
                  >
                    {u.is_active ? '正常' : '禁用'}
                  </button>
                </td>
                <td className="px-4 py-3 text-gray-500">{u.created_at}</td>
                <td className="px-4 py-3">
                  <button
                    onClick={() => { setResetPwd(u); setNewPwd('') }}
                    className="text-xs text-primary-600 hover:text-primary-700"
                  >
                    重置密码
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* 重置密码弹窗 */}
      {resetPwd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setResetPwd(null)}>
          <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-2xl w-full max-w-sm p-6" onClick={(e) => e.stopPropagation()}>
            <h3 className="font-semibold mb-4">重置密码 — {resetPwd.username}</h3>
            <input
              type="password"
              value={newPwd}
              onChange={(e) => setNewPwd(e.target.value)}
              placeholder="新密码"
              className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm mb-4"
            />
            <div className="flex gap-2 justify-end">
              <button onClick={() => setResetPwd(null)} className="px-4 py-2 border rounded-lg text-sm">取消</button>
              <button onClick={handleResetPwd} className="px-4 py-2 bg-primary-600 text-white rounded-lg text-sm">确认</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

// ── 文件管理 ──────────────────────────────────────────────────

function FilesTab() {
  const [pathInfo, setPathInfo] = useState(null);
  const [scanResult, setScanResult] = useState(null);
  const [scanning, setScanning] = useState(false);

  useEffect(() => {
    loadStats();
  }, []);

  const loadStats = () => {
    client.get('/files/stats')
      .then((res) => setPathInfo(res.data))
      .catch(() => {});
  };

  const handleScan = async () => {
    setScanning(true);
    try {
      const res = await client.post('/files/scan');
      setScanResult(res.data.result);
      loadStats();
    } catch (err) {
      alert('扫描失败: ' + (err.response?.data?.detail || ''));
    } finally {
      setScanning(false);
    }
  };

  const handleRebuild = async () => {
    if (!confirm('确定重建索引？这可能需要一些时间。')) return;
    try {
      await client.post('/files/rebuild-index');
      alert('索引重建完成');
      loadStats();
    } catch (err) {
      alert('重建失败: ' + (err.response?.data?.detail || ''));
    }
  };

  return (
    <div className="space-y-6">
      {/* 索引操作 */}
      <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-6">
        <h3 className="font-semibold text-gray-900 dark:text-white mb-4 flex items-center gap-2">
          <RefreshCw size={18} />
          索引管理
        </h3>
        <p className="text-sm text-gray-500 dark:text-gray-400 mb-4">
          扫描文件目录以更新索引，或重建全部索引。索引基于文件修改时间增量更新。
        </p>
        <div className="flex gap-3">
          <button
            onClick={handleScan}
            disabled={scanning}
            className="flex items-center gap-2 px-4 py-2 bg-primary-600 hover:bg-primary-700 disabled:opacity-50 text-white rounded-lg text-sm font-medium"
          >
            <RefreshCw size={16} className={scanning ? 'animate-spin' : ''} />
            {scanning ? '扫描中...' : '扫描新文件'}
          </button>
          <button
            onClick={handleRebuild}
            className="flex items-center gap-2 px-4 py-2 border border-gray-300 dark:border-gray-700 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg text-sm font-medium text-gray-700 dark:text-gray-300"
          >
            重建全部索引
          </button>
        </div>
        {scanResult && (
          <div className="mt-4 p-3 bg-green-50 dark:bg-green-950 rounded-lg text-sm text-green-700 dark:text-green-400">
            扫描完成 — 新增 {scanResult.added}, 更新 {scanResult.updated}, 移除 {scanResult.removed}
            {scanResult.error && <span className="text-red-600 ml-2">错误: {scanResult.error}</span>}
          </div>
        )}
      </div>

      {/* 文件存储信息 */}
      <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-6">
        <h3 className="font-semibold text-gray-900 dark:text-white mb-4 flex items-center gap-2">
          <HardDrive size={18} />
          存储概览
        </h3>
        {pathInfo ? (
          <div className="space-y-2 text-sm text-gray-600 dark:text-gray-400">
            <div>
              <span className="font-medium text-gray-700 dark:text-gray-300">存储路径: </span>
              <code className="px-2 py-0.5 bg-gray-100 dark:bg-gray-800 rounded text-xs">{pathInfo.storage_root}</code>
            </div>
            <div>
              <span className="font-medium text-gray-700 dark:text-gray-300">已索引文件数: </span>
              <span className="text-primary-600 font-semibold">{pathInfo.total_files}</span>
            </div>
            {pathInfo.by_extension && Object.keys(pathInfo.by_extension).length > 0 && (
              <div>
                <span className="font-medium text-gray-700 dark:text-gray-300">文件类型分布: </span>
                <div className="flex flex-wrap gap-1 mt-1">
                  {Object.entries(pathInfo.by_extension)
                    .sort(([, a], [, b]) => b - a)
                    .map(([ext, count]) => (
                      <span key={ext} className="text-xs px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-800">
                        .{ext}: {count}
                      </span>
                    ))}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="text-gray-400 text-sm">加载中...</div>
        )}
      </div>
    </div>
  );
}

// ── 系统设置 ──────────────────────────────────────────────────

function SettingsTab() {
  const [siteName, setSiteName] = useState('')
  const [saving, setSaving] = useState(false)
  const [pathInfo, setPathInfo] = useState(null)

  // 目录选择器状态
  const [showBrowser, setShowBrowser] = useState(false)
  const [browserPath, setBrowserPath] = useState('')
  const [browserEntries, setBrowserEntries] = useState([])
  const [browserLoading, setBrowserLoading] = useState(false)
  const [selectedPath, setSelectedPath] = useState('')
  const [savingPath, setSavingPath] = useState(false)

  useEffect(() => {
    client.get('/settings/site-name').then((res) => setSiteName(res.data.site_name)).catch(() => {})
    client.get('/settings/file-path-info').then((res) => setPathInfo(res.data)).catch(() => {})
  }, [])

  const handleSaveSiteName = async () => {
    if (!siteName.trim()) return
    setSaving(true)
    try {
      await client.put('/settings/site-name', { site_name: siteName.trim() })
      alert('站点名称已更新')
    } catch (err) {
      alert('保存失败: ' + (err.response?.data?.detail || ''))
    } finally {
      setSaving(false)
    }
  }

  // ── 目录选择器 ──
  const openBrowser = async (initialPath) => {
    setShowBrowser(true)
    setSelectedPath(initialPath || '')
    setBrowserLoading(true)
    try {
      const res = await browsePath(initialPath || '')
      setBrowserPath(res.data.current_path)
      setBrowserEntries(res.data.entries)
    } catch (err) {
      alert('浏览目录失败: ' + (err.response?.data?.detail || ''))
    } finally {
      setBrowserLoading(false)
    }
  }

  const navigateTo = async (path) => {
    setBrowserLoading(true)
    try {
      const res = await browsePath(path)
      setBrowserPath(res.data.current_path)
      setBrowserEntries(res.data.entries)
      setSelectedPath(res.data.current_path)
    } catch (err) {
      alert('浏览目录失败: ' + (err.response?.data?.detail || ''))
    } finally {
      setBrowserLoading(false)
    }
  }

  const handleSavePath = async () => {
    if (!selectedPath) return
    setSavingPath(true)
    try {
      const res = await updatePath(selectedPath)
      setShowBrowser(false)
      alert(res.data.message || '文件存储路径已更新，正在重新扫描文件...')
      // 刷新路径信息
      const info = await client.get('/settings/file-path-info')
      setPathInfo(info.data)
    } catch (err) {
      alert('保存失败: ' + (err.response?.data?.detail || ''))
    } finally {
      setSavingPath(false)
    }
  }

  return (
    <div className="space-y-8">
      {/* 站点名称 */}
      <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-6">
        <h3 className="font-semibold text-gray-900 dark:text-white mb-4">站点名称</h3>
        <p className="text-sm text-gray-500 dark:text-gray-400 mb-4">
          修改页面标题和登录页显示的站点名称。
        </p>
        <div className="flex gap-2 max-w-md">
          <input
            value={siteName}
            onChange={(e) => setSiteName(e.target.value)}
            className="flex-1 px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-sm outline-none focus:ring-2 focus:ring-primary-500"
          />
          <button
            onClick={handleSaveSiteName}
            disabled={saving}
            className="px-4 py-2 bg-primary-600 hover:bg-primary-700 text-white rounded-lg text-sm font-medium disabled:opacity-50"
          >
            {saving ? '保存中...' : '保存'}
          </button>
        </div>
      </div>

      {/* 文件存储路径 — 带目录选择器 */}
      <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-6">
        <h3 className="font-semibold text-gray-900 dark:text-white mb-4 flex items-center gap-2">
          <HardDrive size={18} />
          文件存储路径
        </h3>

        {pathInfo ? (
          <div className="space-y-3 text-sm text-gray-600 dark:text-gray-400">
            {/* 当前路径显示 */}
            <div className="flex items-start gap-3">
              <div className="flex-1 min-w-0">
                <div className="font-medium text-gray-700 dark:text-gray-300 mb-1">当前路径</div>
                <div className="flex items-center gap-2">
                  <code className="flex-1 px-3 py-2 bg-gray-50 dark:bg-gray-800 rounded-lg text-xs break-all border border-gray-200 dark:border-gray-700">
                    {pathInfo.current_path}
                  </code>
                  <button
                    onClick={() => openBrowser(pathInfo.current_path)}
                    className="flex items-center gap-1 px-3 py-2 bg-primary-600 hover:bg-primary-700 text-white rounded-lg text-sm font-medium shrink-0 transition-colors"
                  >
                    <FolderOpen size={16} />
                    选取文件夹
                  </button>
                </div>
              </div>
            </div>

            {/* 状态信息 */}
            <div className="flex gap-6 pt-1">
              <div>
                <span className="font-medium text-gray-700 dark:text-gray-300">状态: </span>
                <span className={pathInfo.is_accessible
                  ? 'text-green-600 dark:text-green-400'
                  : 'text-red-600 dark:text-red-400'
                }>
                  {pathInfo.is_accessible ? '✓ 可访问' : '✗ 无法访问'}
                </span>
              </div>
              <div>
                <span className="font-medium text-gray-700 dark:text-gray-300">已索引文件: </span>
                <span className="text-primary-600 font-semibold">{pathInfo.file_count} 个</span>
              </div>
            </div>
          </div>
        ) : (
          <div className="text-gray-400 text-sm">加载中...</div>
        )}
      </div>

      {/* ── 目录选择器弹窗 ── */}
      {showBrowser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowBrowser(false)}>
          <div
            className="bg-white dark:bg-gray-900 rounded-2xl shadow-2xl w-full max-w-lg max-h-[80vh] flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            {/* 标题栏 */}
            <div className="flex items-center justify-between px-5 py-4 border-b border-gray-200 dark:border-gray-800">
              <h3 className="font-semibold text-gray-900 dark:text-white flex items-center gap-2">
                <FolderOpen size={18} className="text-amber-500" />
                选择文件存储目录
              </h3>
              <button
                onClick={() => setShowBrowser(false)}
                className="p-1 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 text-gray-400"
              >
                <X size={20} />
              </button>
            </div>

            {/* 当前位置 + 已选择 */}
            <div className="px-5 py-3 space-y-2 border-b border-gray-100 dark:border-gray-800/50">
              <div className="flex items-center gap-2 text-xs text-gray-500">
                <MapPin size={12} />
                <span className="truncate">当前位置: {browserPath || '(计算机)'}</span>
              </div>
              {selectedPath && (
                <div className="flex items-center gap-2 text-xs">
                  <Check size={12} className="text-green-500" />
                  <span className="text-green-600 dark:text-green-400 truncate">
                    已选择: {selectedPath}
                  </span>
                </div>
              )}
            </div>

            {/* 目录列表 */}
            <div className="flex-1 overflow-y-auto p-2">
              {browserLoading ? (
                <div className="text-center py-12 text-gray-400">
                  <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-primary-600 mx-auto mb-3" />
                  加载中...
                </div>
              ) : browserEntries.length === 0 ? (
                <div className="text-center py-12 text-gray-400">
                  <Folder size={32} className="mx-auto mb-2 opacity-30" />
                  <p className="text-sm">此目录下没有子文件夹</p>
                </div>
              ) : (
                browserEntries.map((entry) => (
                  <button
                    key={entry.path}
                    onClick={() => navigateTo(entry.path)}
                    className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 text-left transition-colors group"
                  >
                    <span className="text-amber-500 shrink-0">
                      {entry.name === '.. (上级目录)' ? <ArrowUp size={18} /> : <Folder size={18} />}
                    </span>
                    <span className="text-sm text-gray-700 dark:text-gray-300 truncate flex-1 group-hover:text-gray-900 dark:group-hover:text-white">
                      {entry.name}
                    </span>
                    <ChevronRight size={14} className="text-gray-300 dark:text-gray-600 opacity-0 group-hover:opacity-100 transition-opacity" />
                  </button>
                ))
              )}
            </div>

            {/* 底部操作 */}
            <div className="px-5 py-3 border-t border-gray-200 dark:border-gray-800 flex items-center justify-between">
              <button
                onClick={() => setSelectedPath(browserPath)}
                className="flex items-center gap-1 text-sm text-primary-600 hover:text-primary-700 font-medium"
              >
                <MapPin size={14} />
                使用当前位置
              </button>
              <div className="flex gap-2">
                <button
                  onClick={() => setShowBrowser(false)}
                  className="px-4 py-2 border border-gray-300 dark:border-gray-700 rounded-lg text-sm text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800"
                >
                  取消
                </button>
                <button
                  onClick={handleSavePath}
                  disabled={!selectedPath || savingPath}
                  className="px-4 py-2 bg-primary-600 hover:bg-primary-700 disabled:opacity-50 text-white rounded-lg text-sm font-medium flex items-center gap-1"
                >
                  <Check size={16} />
                  {savingPath ? '保存中...' : '确认并扫描'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
