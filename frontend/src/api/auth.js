import client from './client';

export function login(username, password) {
  return client.post('/auth/login', { username, password });
}

export function getMe() {
  return client.get('/auth/me');
}

export function changePassword(old_password, new_password) {
  return client.post('/auth/change-password', { old_password, new_password });
}
