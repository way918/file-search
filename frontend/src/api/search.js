import client from './client';

export function searchFiles(params) {
  return client.get('/search', { params });
}
