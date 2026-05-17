import client from './client';

export function listSearchTypes() {
  return client.get('/search-types');
}

export function createSearchType(data) {
  return client.post('/search-types', data);
}

export function updateSearchType(typeId, data) {
  return client.put(`/search-types/${typeId}`, data);
}

export function deleteSearchType(typeId) {
  return client.delete(`/search-types/${typeId}`);
}
