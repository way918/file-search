import client from './client';

export function downloadFile(fileId) {
  return `/api/files/download/${fileId}`;
}

export function previewFile(fileId) {
  return client.get(`/files/preview/${fileId}`);
}

export function updateFileMeta(fileId, data) {
  return client.put(`/files/${fileId}`, data);
}

export function triggerScan() {
  return client.post('/files/scan');
}

export function rebuildIndex() {
  return client.post('/files/rebuild-index');
}

export function getFileStats() {
  return client.get('/files/stats');
}
