import client from './client';

export function listUsers() {
  return client.get('/users');
}

export function createUser(data) {
  return client.post('/users', data);
}

export function updateUser(userId, data) {
  return client.put(`/users/${userId}`, data);
}

export function resetUserPassword(userId, new_password) {
  return client.post(`/users/${userId}/reset-password`, { new_password });
}
