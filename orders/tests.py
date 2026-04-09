from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from catalog.models import Category, Product
from inventory.models import Stock
from .models import Order, OrderItem, Coupon

User = get_user_model()

ORDERS_LIST_URL = reverse('order-list')


def order_detail_url(order_id):
    return reverse('order-detail', args=[order_id])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def create_user(**kwargs):
    defaults = {
        'username': 'orderuser',
        'email': 'orderuser@example.com',
        'password': 'StrongPass123!',
        'role': User.Role.CUSTOMER,
    }
    defaults.update(kwargs)
    password = defaults.pop('password')
    user = User(**defaults)
    user.set_password(password)
    user.save()
    return user


def get_access_token(client, username, password='StrongPass123!'):
    response = client.post(
        reverse('token_obtain_pair'),
        {'username': username, 'password': password},
        format='json',
    )
    return response.data['access']


def create_category(name='Electronics', slug='electronics'):
    return Category.objects.create(name=name, slug=slug)


def create_product(category, name='Laptop', slug='laptop', price='100.00'):
    product = Product.objects.create(
        category=category,
        name=name,
        slug=slug,
        description=f'Description for {name}',
        price=Decimal(price),
        is_active=True,
    )
    Stock.objects.create(product=product, quantity=10)
    return product


def create_coupon(
    code='SAVE10',
    discount_percentage='10.00',
    active=True,
    max_uses=100,
    current_uses=0,
    valid_from=None,
    valid_to=None,
):
    now = timezone.now()
    return Coupon.objects.create(
        code=code,
        discount_percentage=Decimal(discount_percentage),
        active=active,
        max_uses=max_uses,
        current_uses=current_uses,
        valid_from=valid_from or now - timedelta(days=1),
        valid_to=valid_to or now + timedelta(days=30),
    )


# ---------------------------------------------------------------------------
# Order Creation Tests
# ---------------------------------------------------------------------------

class OrderCreateTests(APITestCase):
    """POST /api/orders/ — authenticated customers can create orders."""

    def setUp(self):
        self.customer = create_user(
            username='buyer',
            email='buyer@example.com',
            role=User.Role.CUSTOMER,
        )
        self.token = get_access_token(self.client, 'buyer')
        self.cat = create_category()
        self.product_a = create_product(self.cat, name='Widget A', slug='widget-a', price='50.00')
        self.product_b = create_product(self.cat, name='Widget B', slug='widget-b', price='30.00')

    def _auth(self):
        return {'HTTP_AUTHORIZATION': f'Bearer {self.token}'}

    def _checkout(self, items, coupon_code=None):
        payload = {'items': items}
        if coupon_code:
            payload['coupon_code'] = coupon_code
        return self.client.post(ORDERS_LIST_URL, payload, format='json', **self._auth())

    # --- Happy path ---

    def test_create_order_with_single_item_returns_201(self):
        response = self._checkout([{'product_id': self.product_a.id, 'quantity': 2}])
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_create_order_calculates_total_correctly(self):
        """2 × $50 + 1 × $30 = $130.00"""
        response = self._checkout([
            {'product_id': self.product_a.id, 'quantity': 2},
            {'product_id': self.product_b.id, 'quantity': 1},
        ])
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(response.data['total_amount']), Decimal('130.00'))

    def test_create_order_decreases_stock(self):
        initial_qty = Stock.objects.get(product=self.product_a).quantity
        self._checkout([{'product_id': self.product_a.id, 'quantity': 3}])
        updated_qty = Stock.objects.get(product=self.product_a).quantity
        self.assertEqual(updated_qty, initial_qty - 3)

    def test_create_order_sets_status_to_completed(self):
        response = self._checkout([{'product_id': self.product_a.id, 'quantity': 1}])
        self.assertEqual(response.data['status'], Order.Status.COMPLETED)

    def test_create_order_creates_order_items_in_db(self):
        self._checkout([
            {'product_id': self.product_a.id, 'quantity': 2},
            {'product_id': self.product_b.id, 'quantity': 1},
        ])
        order = Order.objects.get(user=self.customer)
        self.assertEqual(order.items.count(), 2)

    def test_create_order_records_price_at_purchase(self):
        self._checkout([{'product_id': self.product_a.id, 'quantity': 1}])
        item = OrderItem.objects.get(product=self.product_a)
        self.assertEqual(item.price_at_purchase, self.product_a.price)

    def test_unauthenticated_cannot_create_order(self):
        payload = {'items': [{'product_id': self.product_a.id, 'quantity': 1}]}
        response = self.client.post(ORDERS_LIST_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # --- Invalid product ---

    def test_create_order_with_invalid_product_id_returns_400(self):
        response = self._checkout([{'product_id': 99999, 'quantity': 1}])
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('detail', response.data)

    def test_create_order_with_invalid_product_does_not_create_order(self):
        self._checkout([{'product_id': 99999, 'quantity': 1}])
        self.assertFalse(Order.objects.filter(user=self.customer).exists())

    # --- Insufficient stock ---

    def test_create_order_with_insufficient_stock_returns_400(self):
        # Stock is 10; request 999
        response = self._checkout([{'product_id': self.product_a.id, 'quantity': 999}])
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('detail', response.data)

    def test_create_order_with_insufficient_stock_does_not_decrease_stock(self):
        initial_qty = Stock.objects.get(product=self.product_a).quantity
        self._checkout([{'product_id': self.product_a.id, 'quantity': 999}])
        current_qty = Stock.objects.get(product=self.product_a).quantity
        self.assertEqual(current_qty, initial_qty)

    def test_create_order_with_zero_stock_returns_400(self):
        Stock.objects.filter(product=self.product_a).update(quantity=0)
        response = self._checkout([{'product_id': self.product_a.id, 'quantity': 1}])
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------
# Coupon Tests
# ---------------------------------------------------------------------------

class OrderCouponTests(APITestCase):
    """Tests for coupon application during checkout."""

    def setUp(self):
        self.customer = create_user(
            username='couponbuyer',
            email='couponbuyer@example.com',
            role=User.Role.CUSTOMER,
        )
        self.token = get_access_token(self.client, 'couponbuyer')
        self.cat = create_category(name='Gadgets', slug='gadgets')
        self.product = create_product(self.cat, name='Gadget', slug='gadget', price='200.00')

    def _auth(self):
        return {'HTTP_AUTHORIZATION': f'Bearer {self.token}'}

    def _checkout(self, items, coupon_code=None):
        payload = {'items': items}
        if coupon_code:
            payload['coupon_code'] = coupon_code
        return self.client.post(ORDERS_LIST_URL, payload, format='json', **self._auth())

    def test_valid_coupon_applies_discount_to_total(self):
        """10% off $200 = $180.00"""
        create_coupon(code='SAVE10', discount_percentage='10.00')
        response = self._checkout(
            [{'product_id': self.product.id, 'quantity': 1}],
            coupon_code='SAVE10',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(response.data['total_amount']), Decimal('180.00'))

    def test_valid_coupon_increments_current_uses(self):
        coupon = create_coupon(code='TRACK10', discount_percentage='10.00', current_uses=0)
        self._checkout(
            [{'product_id': self.product.id, 'quantity': 1}],
            coupon_code='TRACK10',
        )
        coupon.refresh_from_db()
        self.assertEqual(coupon.current_uses, 1)

    def test_invalid_coupon_code_returns_400(self):
        response = self._checkout(
            [{'product_id': self.product.id, 'quantity': 1}],
            coupon_code='DOESNOTEXIST',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('detail', response.data)

    def test_expired_coupon_returns_400(self):
        now = timezone.now()
        create_coupon(
            code='EXPIRED',
            discount_percentage='10.00',
            valid_from=now - timedelta(days=10),
            valid_to=now - timedelta(days=1),  # already expired
        )
        response = self._checkout(
            [{'product_id': self.product.id, 'quantity': 1}],
            coupon_code='EXPIRED',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_inactive_coupon_returns_400(self):
        create_coupon(code='INACTIVE', discount_percentage='10.00', active=False)
        response = self._checkout(
            [{'product_id': self.product.id, 'quantity': 1}],
            coupon_code='INACTIVE',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_exhausted_coupon_returns_400(self):
        """Coupon that has reached its max_uses limit."""
        create_coupon(
            code='MAXED',
            discount_percentage='10.00',
            max_uses=5,
            current_uses=5,  # already at limit
        )
        response = self._checkout(
            [{'product_id': self.product.id, 'quantity': 1}],
            coupon_code='MAXED',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_order_without_coupon_has_full_price(self):
        response = self._checkout([{'product_id': self.product.id, 'quantity': 1}])
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(response.data['total_amount']), Decimal('200.00'))


# ---------------------------------------------------------------------------
# Order List & Detail Tests
# ---------------------------------------------------------------------------

class OrderListTests(APITestCase):
    """GET /api/orders/ — customers see only their own; managers see all."""

    def setUp(self):
        self.cat = create_category(name='Stuff', slug='stuff')
        self.product = create_product(self.cat, name='Thing', slug='thing', price='10.00')

        # Two customers
        self.customer1 = create_user(
            username='customer1',
            email='c1@example.com',
            role=User.Role.CUSTOMER,
        )
        self.customer2 = create_user(
            username='customer2',
            email='c2@example.com',
            role=User.Role.CUSTOMER,
        )
        # One manager
        self.manager = create_user(
            username='manager1',
            email='mgr@example.com',
            role=User.Role.MANAGER,
        )

        self.token_c1 = get_access_token(self.client, 'customer1')
        self.token_c2 = get_access_token(self.client, 'customer2')
        self.token_mgr = get_access_token(self.client, 'manager1')

        # Create one order per customer via the API so stock is handled correctly
        self._place_order(self.token_c1)
        self._place_order(self.token_c2)

    def _place_order(self, token):
        self.client.post(
            ORDERS_LIST_URL,
            {'items': [{'product_id': self.product.id, 'quantity': 1}]},
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        # Replenish stock so subsequent orders don't fail
        Stock.objects.filter(product=self.product).update(quantity=10)

    def _auth(self, token):
        return {'HTTP_AUTHORIZATION': f'Bearer {token}'}

    def test_customer_sees_only_own_orders(self):
        response = self.client.get(ORDERS_LIST_URL, **self._auth(self.token_c1))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data.get('results', response.data)
        order_user_ids = [o['user'] for o in results]
        self.assertTrue(all(uid == self.customer1.id for uid in order_user_ids))
        self.assertEqual(len(results), 1)

    def test_manager_sees_all_orders(self):
        response = self.client.get(ORDERS_LIST_URL, **self._auth(self.token_mgr))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data.get('results', response.data)
        self.assertEqual(len(results), 2)

    def test_unauthenticated_cannot_list_orders(self):
        response = self.client.get(ORDERS_LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_customer_cannot_see_other_customers_orders(self):
        response = self.client.get(ORDERS_LIST_URL, **self._auth(self.token_c1))
        results = response.data.get('results', response.data)
        order_user_ids = [o['user'] for o in results]
        self.assertNotIn(self.customer2.id, order_user_ids)


class OrderDetailTests(APITestCase):
    """GET /api/orders/{id}/ — retrieve a single order."""

    def setUp(self):
        self.cat = create_category(name='Detail', slug='detail')
        self.product = create_product(self.cat, name='DetailProd', slug='detail-prod', price='75.00')

        self.customer = create_user(
            username='detailcustomer',
            email='detail@example.com',
            role=User.Role.CUSTOMER,
        )
        self.other_customer = create_user(
            username='othercustomer',
            email='other@example.com',
            role=User.Role.CUSTOMER,
        )
        self.manager = create_user(
            username='detailmanager',
            email='detailmgr@example.com',
            role=User.Role.MANAGER,
        )

        self.token = get_access_token(self.client, 'detailcustomer')
        self.other_token = get_access_token(self.client, 'othercustomer')
        self.mgr_token = get_access_token(self.client, 'detailmanager')

        # Place an order as the main customer
        response = self.client.post(
            ORDERS_LIST_URL,
            {'items': [{'product_id': self.product.id, 'quantity': 2}]},
            format='json',
            HTTP_AUTHORIZATION=f'Bearer {self.token}',
        )
        self.order_id = response.data['id']

    def _auth(self, token):
        return {'HTTP_AUTHORIZATION': f'Bearer {token}'}

    def test_owner_can_retrieve_own_order(self):
        url = order_detail_url(self.order_id)
        response = self.client.get(url, **self._auth(self.token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.order_id)

    def test_order_detail_contains_expected_fields(self):
        url = order_detail_url(self.order_id)
        response = self.client.get(url, **self._auth(self.token))
        for field in ('id', 'user', 'status', 'total_amount', 'created_at'):
            self.assertIn(field, response.data)

    def test_order_detail_total_is_correct(self):
        """2 × $75 = $150.00"""
        url = order_detail_url(self.order_id)
        response = self.client.get(url, **self._auth(self.token))
        self.assertEqual(Decimal(response.data['total_amount']), Decimal('150.00'))

    def test_manager_can_retrieve_any_order(self):
        url = order_detail_url(self.order_id)
        response = self.client.get(url, **self._auth(self.mgr_token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_other_customer_cannot_retrieve_order(self):
        """A different customer should get 404 (not in their queryset)."""
        url = order_detail_url(self.order_id)
        response = self.client.get(url, **self._auth(self.other_token))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_cannot_retrieve_order(self):
        url = order_detail_url(self.order_id)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)