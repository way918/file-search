import client from './client';

export function getSiteName() {
  return client.get('/settings/site-name');
}

export function updateSiteName(site_name) {
  return client.put('/settings/site-name', { site_name });
}

export function getFilePathInfo() {
  return client.get('/settings/file-path-info');
}

export function browsePath(path) {
  return client.get('/settings/browse-path', { params: { path: path || '' } });
}

export function updateFileStoragePath(path) {
  return client.put('/settings/file-storage-path', { path });
}
