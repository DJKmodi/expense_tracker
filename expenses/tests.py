import re
from urllib.parse import urlsplit

from django.test import TestCase, Client
from django.test.utils import override_settings
from django.core import mail
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from expenses.models import Category, Expense, Income

class ExpenseTrackerTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='password123', first_name='Dhairya')
        self.category = Category.objects.create(name='Food', icon='fas fa-utensils')
        self.client = Client()

    def test_model_creation(self):
        expense = Expense.objects.create(
            user=self.user,
            title='Lunch',
            amount=25.50,
            category=self.category,
            date=timezone.now().date()
        )
        income = Income.objects.create(
            user=self.user,
            source='Salary',
            amount=1000.00,
            date=timezone.now().date()
        )
        self.assertEqual(str(expense), 'Lunch - ₹25.5')
        self.assertEqual(str(income), 'Salary - ₹1000.0')


    def test_dashboard_access_authenticated(self):
        self.client.login(username='testuser', password='password123')
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Welcome, Dhairya')

    def test_expense_crud(self):
        self.client.login(username='testuser', password='password123')
        
        # Create expense
        response = self.client.post(reverse('expense_add'), {
            'title': 'Dinner',
            'amount': '45.00',
            'date': timezone.now().date().strftime('%Y-%m-%d'),
            'category': self.category.id,
            'description': 'Team dinner'
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Expense.objects.filter(title='Dinner').exists())

        expense = Expense.objects.get(title='Dinner')
        
        # View expense detail
        detail_response = self.client.get(reverse('expense_detail', args=[expense.id]))
        self.assertEqual(detail_response.status_code, 200)

        # Edit expense
        edit_response = self.client.post(reverse('expense_edit', args=[expense.id]), {
            'title': 'Fancy Dinner',
            'amount': '60.00',
            'date': timezone.now().date().strftime('%Y-%m-%d'),
            'category': self.category.id,
            'description': 'Updated description'
        })
        self.assertEqual(edit_response.status_code, 302)
        expense.refresh_from_db()
        self.assertEqual(expense.title, 'Fancy Dinner')

        # Delete expense
        delete_response = self.client.post(reverse('expense_delete', args=[expense.id]))
        self.assertEqual(delete_response.status_code, 302)
        self.assertFalse(Expense.objects.filter(title='Fancy Dinner').exists())

    def test_search_and_filter(self):
        self.client.login(username='testuser', password='password123')
        Expense.objects.create(user=self.user, title='Groceries', amount=100, date=timezone.now().date(), category=self.category)
        
        # Search query
        res = self.client.get(reverse('expenses') + '?q=Groceries')
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Groceries')

        # Period filter
        res_filter = self.client.get(reverse('expenses') + '?period=today')
        self.assertEqual(res_filter.status_code, 200)
        self.assertContains(res_filter, 'Groceries')

    def test_chart_api(self):
        self.client.login(username='testuser', password='password123')
        response = self.client.get(reverse('chart_data_api'))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('pie', data)
        self.assertIn('bar', data)
        self.assertIn('line', data)

    def test_greeting_emails(self):
        from django.core import mail
        # Registration email
        response = self.client.post(reverse('register'), {
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!'
        })
        self.assertEqual(response.status_code, 302)
        # Outbox should have emails sent (welcome + login)
        self.assertTrue(len(mail.outbox) >= 1)
        self.assertIn("Welcome to Expenza", mail.outbox[0].subject)

    def test_cross_user_expense_access_is_denied(self):
        other = User.objects.create_user(username='otheruser', password='password123')
        expense = Expense.objects.create(
            user=other,
            title='Private expense',
            amount=50,
            date=timezone.now().date(),
            category=self.category,
        )
        self.client.login(username='testuser', password='password123')

        self.assertEqual(self.client.get(reverse('expense_detail', args=[expense.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse('expense_edit', args=[expense.id])).status_code, 404)
        self.assertEqual(self.client.post(reverse('expense_delete', args=[expense.id])).status_code, 404)
        self.assertNotContains(self.client.get(reverse('expenses')), 'Private expense')

    def test_staff_routes_require_staff_user(self):
        self.client.login(username='testuser', password='password123')
        self.assertNotEqual(self.client.get(reverse('admin_dashboard')).status_code, 200)

    def test_chart_api_requires_authentication(self):
        response = self.client.get(reverse('chart_data_api'))
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()['error'], 'Authentication required.')

    def test_income_list_is_paginated_and_user_scoped(self):
        other = User.objects.create_user(username='seconduser', password='password123')
        for index in range(30):
            Income.objects.create(
                user=self.user,
                source=f'Salary {index}',
                amount=100 + index,
                date=timezone.now().date(),
            )
        Income.objects.create(
            user=other,
            source='Other income',
            amount=999,
            date=timezone.now().date(),
        )
        self.client.login(username='testuser', password='password123')

        response = self.client.get(reverse('incomes'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['incomes']), 25)
        self.assertNotContains(response, 'Other income')

    def test_amount_must_be_positive(self):
        self.client.login(username='testuser', password='password123')
        response = self.client.post(reverse('expense_add'), {
            'title': 'Invalid',
            'amount': '-1.00',
            'date': timezone.now().date().strftime('%Y-%m-%d'),
            'category': self.category.id,
            'description': '',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Expense.objects.filter(title='Invalid').exists())

    def test_password_reset_email_completes_password_change(self):
        self.user.email = 'testuser@example.com'
        self.user.save(update_fields=['email'])

        with override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'):
            response = self.client.post(reverse('account_reset_password'), {
                'email': self.user.email,
            })
            self.assertRedirects(response, reverse('account_reset_password_done'))
            self.assertEqual(len(mail.outbox), 1)

            reset_url = re.search(r'https?://\S+', mail.outbox[0].body).group(0)
            reset_path = urlsplit(reset_url).path
            reset_response = self.client.get(reset_path, follow=True)
            self.assertEqual(reset_response.status_code, 200)
            self.assertContains(reset_response, 'Choose a New Password')
            action_url = reset_response.context['action_url']

            change_response = self.client.post(urlsplit(action_url).path, {
                'password1': 'NewStrongPass123!',
                'password2': 'NewStrongPass123!',
            }, follow=True)

        self.assertEqual(change_response.status_code, 200)
        self.assertTrue(self.client.login(username='testuser', password='NewStrongPass123!'))

    @override_settings(
        GOOGLE_OAUTH_CONFIGURED=True,
        SOCIALACCOUNT_PROVIDERS={
            'google': {
                'APP': {
                    'client_id': 'test-client.apps.googleusercontent.com',
                    'secret': 'test-client-secret',
                },
                'SCOPE': ['openid', 'profile', 'email'],
            },
        },
    )
    def test_google_login_starts_oauth_and_github_is_removed(self):
        login_page = self.client.get(reverse('login'))
        register_page = self.client.get(reverse('register'))

        self.assertContains(login_page, 'Continue with Google')
        self.assertContains(register_page, 'Sign up with Google')
        self.assertNotContains(login_page, 'GitHub')
        self.assertNotContains(register_page, 'GitHub')

        oauth_response = self.client.get(reverse('google_login'))
        self.assertEqual(oauth_response.status_code, 302)
        self.assertIn('accounts.google.com', oauth_response['Location'])

    def test_google_signin_is_hidden_without_credentials(self):
        login_page = self.client.get(reverse('login'))

        self.assertContains(login_page, 'Google sign-in is unavailable')
        self.assertNotContains(login_page, 'href="/accounts/google/login/"')

