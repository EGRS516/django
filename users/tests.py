from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase, APIClient
from rest_framework import status

User = get_user_model()

REGISTER_URL = reverse('auth_register')
LOGIN_URL = reverse('token_obtain_pair')
REFRESH_URL = reverse('token_refresh')
ME_URL = reverse('user_detail')


def create_user(**kwargs):
    """Helper to create a user with sensible defaults."""
    defaults = {
        'username': 'testuser',
        'email': 'testuser@example.com',
        'password': 'StrongPass123!',
        'role': User.Role.CUSTOMER,
    }
    defaults.update(kwargs)
    password = defaults.pop('password')
    user = User(**defaults)
    user.set_password(password)
    user.save()
    return user


class UserRegistrationTests(APITestCase):
    """Tests for POST /api/users/register/"""

    def test_register_with_valid_data(self):
        payload = {
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password': 'StrongPass123!',
        }
        response = self.client.post(REGISTER_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('id', response.data)
        self.assertEqual(response.data['username'], payload['username'])
        self.assertEqual(response.data['email'], payload['email'])
        # Password must never be returned
        self.assertNotIn('password', response.data)
        # User actually exists in DB
        self.assertTrue(User.objects.filter(username='newuser').exists())

    def test_register_sets_default_role_to_customer(self):
        payload = {
            'username': 'customeruser',
            'email': 'customer@example.com',
            'password': 'StrongPass123!',
        }
        self.client.post(REGISTER_URL, payload, format='json')
        user = User.objects.get(username='customeruser')
        self.assertEqual(user.role, User.Role.CUSTOMER)

    def test_register_with_duplicate_username_fails(self):
        create_user(username='existinguser', email='existing@example.com')
        payload = {
            'username': 'existinguser',
            'email': 'other@example.com',
            'password': 'StrongPass123!',
        }
        response = self.client.post(REGISTER_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('username', response.data)

    def test_register_missing_username_fails(self):
        payload = {'email': 'nouser@example.com', 'password': 'StrongPass123!'}
        response = self.client.post(REGISTER_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('username', response.data)

    def test_register_missing_password_fails(self):
        payload = {'username': 'nopassuser', 'email': 'nopass@example.com'}
        response = self.client.post(REGISTER_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', response.data)

    def test_register_missing_email_fails(self):
        payload = {'username': 'noemailuser', 'password': 'StrongPass123!'}
        response = self.client.post(REGISTER_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)


class LoginTests(APITestCase):
    """Tests for POST /api/users/login/"""

    def setUp(self):
        self.user = create_user(
            username='loginuser',
            email='login@example.com',
            password='StrongPass123!',
        )

    def test_login_with_valid_credentials_returns_tokens(self):
        payload = {'username': 'loginuser', 'password': 'StrongPass123!'}
        response = self.client.post(LOGIN_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_login_with_wrong_password_fails(self):
        payload = {'username': 'loginuser', 'password': 'WrongPassword!'}
        response = self.client.post(LOGIN_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_with_nonexistent_user_fails(self):
        payload = {'username': 'ghost', 'password': 'StrongPass123!'}
        response = self.client.post(LOGIN_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_missing_fields_fails(self):
        response = self.client.post(LOGIN_URL, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class TokenRefreshTests(APITestCase):
    """Tests for POST /api/users/login/refresh/"""

    def setUp(self):
        self.user = create_user(
            username='refreshuser',
            email='refresh@example.com',
            password='StrongPass123!',
        )
        login_response = self.client.post(
            LOGIN_URL,
            {'username': 'refreshuser', 'password': 'StrongPass123!'},
            format='json',
        )
        self.refresh_token = login_response.data['refresh']
        self.access_token = login_response.data['access']

    def test_refresh_with_valid_token_returns_new_access(self):
        response = self.client.post(
            REFRESH_URL, {'refresh': self.refresh_token}, format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)

    def test_refresh_with_invalid_token_fails(self):
        response = self.client.post(
            REFRESH_URL, {'refresh': 'not.a.valid.token'}, format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_missing_token_fails(self):
        response = self.client.post(REFRESH_URL, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class UserProfileTests(APITestCase):
    """Tests for GET/PATCH /api/users/me/"""

    def setUp(self):
        self.user = create_user(
            username='profileuser',
            email='profile@example.com',
            password='StrongPass123!',
        )
        login_response = self.client.post(
            LOGIN_URL,
            {'username': 'profileuser', 'password': 'StrongPass123!'},
            format='json',
        )
        self.access_token = login_response.data['access']

    def _auth_header(self):
        return {'HTTP_AUTHORIZATION': f'Bearer {self.access_token}'}

    # --- GET profile ---

    def test_get_profile_authenticated_returns_user_data(self):
        response = self.client.get(ME_URL, **self._auth_header())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['username'], 'profileuser')
        self.assertEqual(response.data['email'], 'profile@example.com')
        self.assertNotIn('password', response.data)

    def test_get_profile_unauthenticated_returns_401(self):
        response = self.client.get(ME_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # --- PATCH profile ---

    def test_update_profile_email(self):
        payload = {'email': 'updated@example.com'}
        response = self.client.patch(ME_URL, payload, format='json', **self._auth_header())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'updated@example.com')

    def test_update_profile_username(self):
        payload = {'username': 'updatedusername'}
        response = self.client.patch(ME_URL, payload, format='json', **self._auth_header())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'updatedusername')

    def test_update_profile_unauthenticated_returns_401(self):
        payload = {'email': 'hacker@example.com'}
        response = self.client.patch(ME_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_update_profile_does_not_expose_password(self):
        payload = {'email': 'safe@example.com'}
        response = self.client.patch(ME_URL, payload, format='json', **self._auth_header())
        self.assertNotIn('password', response.data)