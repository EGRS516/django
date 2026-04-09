from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from inventory.models import Stock
from .models import Category, Product

User = get_user_model()

CATEGORIES_LIST_URL = reverse('category-list')
PRODUCTS_LIST_URL = reverse('product-list')


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def create_user(**kwargs):
    defaults = {
        'username': 'cataloguser',
        'email': 'cataloguser@example.com',
        'password': 'StrongPass123!',
        'role': User.Role.CUSTOMER,
    }
    defaults.update(kwargs)
    password = defaults.pop('password')
    user = User(**defaults)
    user.set_password(password)
    user.save()
    return user


def get_tokens_for_user(client, username, password='StrongPass123!'):
    """Return JWT access token for the given credentials."""
    response = client.post(
        reverse('token_obtain_pair'),
        {'username': username, 'password': password},
        format='json',
    )
    return response.data['access']


def create_category(name='Electronics', slug='electronics'):
    return Category.objects.create(name=name, slug=slug)


def create_product(category, name='Laptop', slug='laptop', price='999.99', is_active=True):
    product = Product.objects.create(
        category=category,
        name=name,
        slug=slug,
        description=f'Description for {name}',
        price=Decimal(price),
        is_active=is_active,
    )
    Stock.objects.create(product=product, quantity=50)
    return product


# ---------------------------------------------------------------------------
# Category Tests
# ---------------------------------------------------------------------------

class CategoryListTests(APITestCase):
    """GET /api/catalog/categories/ — no authentication required."""

    def setUp(self):
        self.cat1 = create_category(name='Electronics', slug='electronics')
        self.cat2 = create_category(name='Books', slug='books')

    def test_list_categories_unauthenticated(self):
        response = self.client.get(CATEGORIES_LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_list_categories_returns_all_categories(self):
        response = self.client.get(CATEGORIES_LIST_URL)
        # Paginated response uses 'results' key
        results = response.data.get('results', response.data)
        names = [c['name'] for c in results]
        self.assertIn('Electronics', names)
        self.assertIn('Books', names)

    def test_list_categories_contains_expected_fields(self):
        response = self.client.get(CATEGORIES_LIST_URL)
        results = response.data.get('results', response.data)
        first = results[0]
        self.assertIn('id', first)
        self.assertIn('name', first)
        self.assertIn('slug', first)


class CategoryCreateTests(APITestCase):
    """POST /api/catalog/categories/ — admin only."""

    def setUp(self):
        self.admin = create_user(
            username='admincat',
            email='admincat@example.com',
            role=User.Role.ADMIN,
        )
        self.customer = create_user(
            username='customercat',
            email='customercat@example.com',
            role=User.Role.CUSTOMER,
        )
        self.admin_token = get_tokens_for_user(self.client, 'admincat')
        self.customer_token = get_tokens_for_user(self.client, 'customercat')

    def _auth(self, token):
        return {'HTTP_AUTHORIZATION': f'Bearer {token}'}

    def test_admin_can_create_category(self):
        payload = {'name': 'Clothing', 'slug': 'clothing'}
        response = self.client.post(
            CATEGORIES_LIST_URL, payload, format='json', **self._auth(self.admin_token)
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Category.objects.filter(slug='clothing').exists())

    def test_customer_cannot_create_category(self):
        payload = {'name': 'Forbidden', 'slug': 'forbidden'}
        response = self.client.post(
            CATEGORIES_LIST_URL, payload, format='json', **self._auth(self.customer_token)
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_cannot_create_category(self):
        payload = {'name': 'Anon', 'slug': 'anon'}
        response = self.client.post(CATEGORIES_LIST_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_category_with_duplicate_slug_fails(self):
        create_category(name='Existing', slug='existing')
        payload = {'name': 'Another', 'slug': 'existing'}
        response = self.client.post(
            CATEGORIES_LIST_URL, payload, format='json', **self._auth(self.admin_token)
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------
# Product Tests
# ---------------------------------------------------------------------------

class ProductListTests(APITestCase):
    """GET /api/catalog/products/ — no authentication required."""

    def setUp(self):
        self.cat = create_category()
        self.p1 = create_product(self.cat, name='Laptop', slug='laptop', price='999.99')
        self.p2 = create_product(self.cat, name='Mouse', slug='mouse', price='29.99')
        self.p3 = create_product(self.cat, name='Keyboard', slug='keyboard', price='79.99')

    def test_list_products_unauthenticated(self):
        response = self.client.get(PRODUCTS_LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_list_products_returns_all_active_products(self):
        response = self.client.get(PRODUCTS_LIST_URL)
        results = response.data.get('results', response.data)
        self.assertEqual(len(results), 3)

    def test_list_products_contains_expected_fields(self):
        response = self.client.get(PRODUCTS_LIST_URL)
        results = response.data.get('results', response.data)
        first = results[0]
        for field in ('id', 'name', 'slug', 'price', 'category', 'is_active'):
            self.assertIn(field, first)


class ProductCreateTests(APITestCase):
    """POST /api/catalog/products/ — admin only."""

    def setUp(self):
        self.cat = create_category()
        self.admin = create_user(
            username='adminprod',
            email='adminprod@example.com',
            role=User.Role.ADMIN,
        )
        self.customer = create_user(
            username='customerprod',
            email='customerprod@example.com',
            role=User.Role.CUSTOMER,
        )
        self.admin_token = get_tokens_for_user(self.client, 'adminprod')
        self.customer_token = get_tokens_for_user(self.client, 'customerprod')

    def _auth(self, token):
        return {'HTTP_AUTHORIZATION': f'Bearer {token}'}

    def _product_payload(self, slug='new-product'):
        return {
            'category_id': self.cat.id,
            'name': 'New Product',
            'slug': slug,
            'description': 'A brand new product',
            'price': '49.99',
            'is_active': True,
        }

    def test_admin_can_create_product(self):
        response = self.client.post(
            PRODUCTS_LIST_URL,
            self._product_payload(),
            format='json',
            **self._auth(self.admin_token),
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Product.objects.filter(slug='new-product').exists())

    def test_customer_cannot_create_product(self):
        response = self.client.post(
            PRODUCTS_LIST_URL,
            self._product_payload(slug='forbidden-product'),
            format='json',
            **self._auth(self.customer_token),
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_cannot_create_product(self):
        response = self.client.post(
            PRODUCTS_LIST_URL, self._product_payload(slug='anon-product'), format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ProductFilterTests(APITestCase):
    """Filtering products by price range and category slug."""

    def setUp(self):
        self.cat_electronics = create_category(name='Electronics', slug='electronics')
        self.cat_books = create_category(name='Books', slug='books')

        self.laptop = create_product(
            self.cat_electronics, name='Laptop', slug='laptop', price='999.99'
        )
        self.mouse = create_product(
            self.cat_electronics, name='Mouse', slug='mouse', price='29.99'
        )
        self.python_book = create_product(
            self.cat_books, name='Python Book', slug='python-book', price='49.99'
        )

    def test_filter_by_min_price(self):
        response = self.client.get(PRODUCTS_LIST_URL, {'min_price': '50'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data.get('results', response.data)
        prices = [Decimal(p['price']) for p in results]
        self.assertTrue(all(p >= Decimal('50') for p in prices))
        self.assertEqual(len(results), 1)  # Only Laptop

    def test_filter_by_max_price(self):
        response = self.client.get(PRODUCTS_LIST_URL, {'max_price': '50'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data.get('results', response.data)
        prices = [Decimal(p['price']) for p in results]
        self.assertTrue(all(p <= Decimal('50') for p in prices))
        self.assertEqual(len(results), 2)  # Mouse + Python Book

    def test_filter_by_price_range(self):
        response = self.client.get(PRODUCTS_LIST_URL, {'min_price': '25', 'max_price': '60'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data.get('results', response.data)
        self.assertEqual(len(results), 2)  # Mouse + Python Book

    def test_filter_by_category_slug(self):
        response = self.client.get(PRODUCTS_LIST_URL, {'category_slug': 'electronics'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data.get('results', response.data)
        self.assertEqual(len(results), 2)
        names = [p['name'] for p in results]
        self.assertIn('Laptop', names)
        self.assertIn('Mouse', names)
        self.assertNotIn('Python Book', names)

    def test_filter_by_nonexistent_category_slug_returns_empty(self):
        response = self.client.get(PRODUCTS_LIST_URL, {'category_slug': 'nonexistent'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data.get('results', response.data)
        self.assertEqual(len(results), 0)


class ProductSearchTests(APITestCase):
    """
    Full-text search via ?search= query param.

    NOTE: Full-text search relies on PostgreSQL's SearchVector. The search_vector
    field is populated by a post_save signal that runs UPDATE after INSERT, so
    the vector is available immediately in the same test transaction.
    If running against SQLite (e.g. CI without Postgres), these tests will be
    skipped automatically via the skipUnlessDBFeature decorator.
    """

    def setUp(self):
        from django.db import connection
        # Skip gracefully when not running on PostgreSQL
        self._is_postgres = connection.vendor == 'postgresql'

        self.cat = create_category()
        self.laptop = create_product(
            self.cat, name='Gaming Laptop', slug='gaming-laptop', price='1299.99'
        )
        self.mouse = create_product(
            self.cat, name='Wireless Mouse', slug='wireless-mouse', price='39.99'
        )

    def test_search_returns_matching_products(self):
        if not self._is_postgres:
            self.skipTest('Full-text search requires PostgreSQL')
        response = self.client.get(PRODUCTS_LIST_URL, {'search': 'Laptop'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data.get('results', response.data)
        names = [p['name'] for p in results]
        self.assertIn('Gaming Laptop', names)

    def test_search_excludes_non_matching_products(self):
        if not self._is_postgres:
            self.skipTest('Full-text search requires PostgreSQL')
        response = self.client.get(PRODUCTS_LIST_URL, {'search': 'Laptop'})
        results = response.data.get('results', response.data)
        names = [p['name'] for p in results]
        self.assertNotIn('Wireless Mouse', names)

    def test_search_with_no_match_returns_empty(self):
        if not self._is_postgres:
            self.skipTest('Full-text search requires PostgreSQL')
        response = self.client.get(PRODUCTS_LIST_URL, {'search': 'Unicorn'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data.get('results', response.data)
        self.assertEqual(len(results), 0)