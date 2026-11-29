"""
Tests for the security parameters the security admin changes from the
app (D33)
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from core.models import PasswordLink, SecurityEvent, SecurityParameters, logIn

PARAMETERS_URL = reverse('user:security-parameters')
POLICY_URL = reverse('user:password-policy')
TOKEN_URL = reverse('user:token')
RESET_LINK_URL = reverse('user:reset-link')
PASSWORD = 'Testpass123#Testpass123#'
WRONG_PASSWORD = 'TestBadd123#Testpass123#'

Users = get_user_model().objects

DEFAULTS = {
    'password_max_age_days': 90,
    'password_expiry_warning_days': 7,
    'password_history_count': 5,
    'password_min_letters': 12,
    'password_min_lowercase': 1,
    'password_min_uppercase': 1,
    'password_min_digits': 1,
    'password_min_special': 1,
    'password_link_hours': 24,
    'login_max_failed_attempts': 3,
    'login_attempts_per_minute': 3,
    'current_password_attempts_per_minute': 3,
    'session_minutes': 15,
}


def client_for(user):
    client = APIClient()
    client.force_authenticate(user=user)
    logIn(user)
    return client


def set_parameters(**values):
    SecurityParameters.objects.update_or_create(pk=1, defaults=values)


class SecurityParametersApiTests(TestCase):
    """Test the security admin sees and changes the parameters."""

    def setUp(self):
        self.security_admin = Users.create_security_admin(
            email='seg@example.com', password=PASSWORD,
            nombres='Seg', apellido_paterno='Admin')
        self.client = client_for(self.security_admin)

    def test_defaults_are_the_policy(self):
        """Test the parameters start with the values the policy requires,
        with the range of each one."""
        res = self.client.get(PARAMETERS_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        for name, value in DEFAULTS.items():
            self.assertEqual(res.data[name], value, name)
        self.assertEqual(res.data['limits']['password_max_age_days'],
                         {'label': 'Vigencia de la contraseña (días)',
                          'min': 30, 'max': 365})
        self.assertEqual(set(res.data['limits']), set(DEFAULTS))

    def test_only_security_admin(self):
        """Test lab roles and anonymous users cannot see nor change the
        parameters."""
        lab_admin = Users.create_lab_admin(
            email='lab@example.com', password=PASSWORD,
            nombres='Luis', apellido_paterno='Mamani')
        assistant = Users.create_lab_assistant(
            email='ast@example.com', password=PASSWORD,
            nombres='Ana', apellido_paterno='Quispe')
        for client in (client_for(lab_admin), client_for(assistant),
                       APIClient()):
            with self.subTest(client=client):
                self.assertEqual(client.get(PARAMETERS_URL).status_code,
                                 status.HTTP_403_FORBIDDEN)
                res = client.patch(PARAMETERS_URL,
                                   {'password_max_age_days': 30})
                self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(SecurityParameters.load().password_max_age_days, 90)

    def test_change_recorded(self):
        """Test a change is saved with who made it, and the security log
        keeps the previous and the new values."""
        res = self.client.patch(PARAMETERS_URL, {
            'password_max_age_days': 60, 'login_max_failed_attempts': 5,
            'session_minutes': 15}, format='json')

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['password_max_age_days'], 60)
        self.assertEqual(res.data['updated_by'], self.security_admin.username)
        self.assertIn('limits', res.data)
        event = SecurityEvent.objects.get(
            event_type=SecurityEvent.PARAMETERS_UPDATED)
        self.assertEqual(event.actor, self.security_admin)
        self.assertEqual(event.detail['cambios'], {
            'password_max_age_days': [90, 60],
            'login_max_failed_attempts': [3, 5]})

    def test_no_event_without_changes(self):
        """Test saving the same values leaves no event."""
        self.client.patch(PARAMETERS_URL, {'session_minutes': 15})

        self.assertFalse(SecurityEvent.objects.filter(
            event_type=SecurityEvent.PARAMETERS_UPDATED).exists())

    def test_values_out_of_range_rejected(self):
        """Test the minimums keep the policy from being weakened, and the
        maximums reject absurd values."""
        for name, value in [('password_min_letters', 8),
                            ('password_history_count', 1),
                            ('password_max_age_days', 400),
                            ('login_max_failed_attempts', 0),
                            ('login_max_failed_attempts', 50),
                            ('session_minutes', 1),
                            ('password_link_hours', 200)]:
            with self.subTest(name=name, value=value):
                res = self.client.patch(PARAMETERS_URL, {name: value})

                self.assertEqual(res.status_code,
                                 status.HTTP_400_BAD_REQUEST)
                self.assertIn(name, res.data)
        self.assertEqual(
            {name: getattr(SecurityParameters.load(), name)
             for name in DEFAULTS}, DEFAULTS)

    def test_warning_before_expiry(self):
        """Test the expiry warning must come before the expiry."""
        res = self.client.patch(PARAMETERS_URL, {
            'password_max_age_days': 30,
            'password_expiry_warning_days': 30})

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password_expiry_warning_days', res.data)

    def test_letters_cover_lowercase_and_uppercase(self):
        """Test the minimum of letters is at least lowercase plus
        uppercase."""
        res = self.client.patch(PARAMETERS_URL, {
            'password_min_lowercase': 10, 'password_min_uppercase': 10})

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password_min_letters', res.data)

    def test_full_replace_not_allowed(self):
        """Test only PATCH changes the parameters."""
        res = self.client.put(PARAMETERS_URL, DEFAULTS)

        self.assertEqual(res.status_code,
                         status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_parameters_cannot_be_deleted(self):
        """Test the row cannot be deleted, not even from the server."""
        with self.assertRaises(PermissionDenied):
            SecurityParameters.load().delete()

    def test_single_row(self):
        """Test saving always writes the same row."""
        SecurityParameters(session_minutes=30).save()

        self.assertEqual(SecurityParameters.objects.count(), 1)
        self.assertEqual(SecurityParameters.load().session_minutes, 30)


class PasswordPolicyApiTests(TestCase):
    """Test anyone sees the parameters the app shows on its pages."""

    def test_public_policy(self):
        """Test the policy needs no session and leaves out the
        per-minute limits."""
        set_parameters(password_min_letters=16)

        res = APIClient().get(POLICY_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['password_min_letters'], 16)
        self.assertNotIn('login_attempts_per_minute', res.data)
        self.assertNotIn('current_password_attempts_per_minute', res.data)

    def test_policy_allowed_with_expired_password(self):
        """Test the password change screen can read the policy while the
        password is expired."""
        user = Users.create_lab_assistant(
            email='ast@example.com', password=PASSWORD,
            nombres='Ana', apellido_paterno='Quispe')
        Users.filter(pk=user.pk).update(
            password_changed_at=timezone.now() - timedelta(days=100))
        client = APIClient()
        client.post(TOKEN_URL, {'username': user.username,
                                'password': PASSWORD})

        self.assertEqual(client.get(POLICY_URL).status_code,
                         status.HTTP_200_OK)


class ParametersAppliedTests(TestCase):
    """Test each parameter changes what the system does, at once."""

    def setUp(self):
        cache.clear()
        self.security_admin = Users.create_security_admin(
            email='seg@example.com', password=PASSWORD,
            nombres='Seg', apellido_paterno='Admin')
        self.user = Users.create_lab_assistant(
            email='ast@example.com', password=PASSWORD,
            nombres='Ana', apellido_paterno='Quispe')

    def login(self, password, client=None):
        return (client or APIClient()).post(TOKEN_URL, {
            'username': self.user.username, 'password': password})

    def test_password_max_age(self):
        """Test the validity moves the expiry of existing passwords."""
        Users.filter(pk=self.user.pk).update(
            password_changed_at=timezone.now() - timedelta(days=40))
        self.user.refresh_from_db()
        self.assertFalse(self.user.password_expired)

        set_parameters(password_max_age_days=30)

        self.assertTrue(self.user.password_expired)
        self.assertEqual(self.user.password_expires_at,
                         self.user.password_changed_at + timedelta(days=30))

    def test_password_min_letters(self):
        """Test the minimum of letters applies to the next password."""
        password = 'Abcdefghijkl#1234'  # 12 letras
        validate_password(password, user=self.user)

        set_parameters(password_min_letters=16)

        with self.assertRaises(ValidationError) as raised:
            validate_password(password, user=self.user)
        self.assertIn('16', str(raised.exception))

    def test_password_character_classes(self):
        """Test the minimums of digits and special characters."""
        set_parameters(password_min_digits=3, password_min_special=2)

        with self.assertRaises(ValidationError):
            validate_password('Abcdefghijkl#12', user=self.user)
        validate_password('Abcdefghijkl#$123', user=self.user)

    def test_password_history_count(self):
        """Test the message says how many previous passwords are
        rejected."""
        set_parameters(password_history_count=8)

        with self.assertRaises(ValidationError) as raised:
            validate_password(PASSWORD, user=self.user)
        self.assertIn('ni a las 7 anteriores', str(raised.exception))

    def test_failed_attempts_before_lock(self):
        """Test the account locks after the configured attempts."""
        set_parameters(login_max_failed_attempts=5)

        for _ in range(4):
            cache.clear()
            self.login(WRONG_PASSWORD)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_locked)

        cache.clear()
        self.login(WRONG_PASSWORD)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_locked)

    def test_login_attempts_per_minute(self):
        """Test the per-minute login limit."""
        set_parameters(login_attempts_per_minute=1,
                       login_max_failed_attempts=10)

        self.assertEqual(self.login(WRONG_PASSWORD).status_code,
                         status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.login(WRONG_PASSWORD).status_code,
                         status.HTTP_429_TOO_MANY_REQUESTS)

    def test_session_minutes(self):
        """Test a new session lasts the configured minutes."""
        set_parameters(session_minutes=30)
        client = APIClient()

        self.assertEqual(self.login(PASSWORD, client).status_code,
                         status.HTTP_200_OK)
        self.assertEqual(client.session.get_expiry_age(), 30 * 60)

    def test_link_hours(self):
        """Test a new link lasts the configured hours, and the email says
        so."""
        set_parameters(password_link_hours=2)

        client_for(self.security_admin).post(RESET_LINK_URL,
                                             {'email': self.user.email})

        link = PasswordLink.objects.get(user=self.user)
        self.assertAlmostEqual(link.expires_at,
                               timezone.now() + timedelta(hours=2),
                               delta=timedelta(minutes=1))
        self.assertIn('vence en 2 horas', mail.outbox[-1].body)
