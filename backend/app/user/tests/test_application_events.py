"""
Tests for the application log (D34): loans and inventory changes.
"""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from core.models import ApplicationEvent, Role, logIn
from core.rbac import LAB_ADMIN
from item.models import Brand, Category, Item
from loan.models import Prestamo

PASSWORD = 'Testpass123#Testpass123#'
APP_EVENTS_URL = reverse('user:app-events')
LOANS_URL = reverse('prestamo-list')

Users = get_user_model().objects


def client_for(user):
    client = APIClient()
    client.force_authenticate(user=user)
    logIn(user)
    return client


def last_event(event_type):
    return ApplicationEvent.objects.filter(event_type=event_type).first()


class ApplicationEventTests(TestCase):
    """Test loans and inventory changes leave one event each."""

    def setUp(self):
        self.lab_admin = Users.create_lab_admin(
            email='lab@example.com', password=PASSWORD,
            nombres='Luis', apellido_paterno='Mamani')
        self.assistant = Users.create_lab_assistant(
            email='ast@example.com', password=PASSWORD,
            nombres='Ana', apellido_paterno='López')
        self.admin_client = client_for(self.lab_admin)
        self.brand = Brand.objects.create(marca='Fluke')
        self.item = Item.objects.create(nombre='Multímetro', marca=self.brand,
                                        quantity=3)

    def create_loan(self, client, quantity=1):
        return client.post(LOANS_URL, {
            'fecha_devolucion':
                (timezone.now() + timedelta(days=7)).isoformat(),
            'items': [{'item_id': self.item.id, 'cantidad': quantity}],
        }, format='json')

    def test_loan_created_recorded(self):
        """Test a loan records who made it, what and until when."""
        res = self.create_loan(client_for(self.assistant), quantity=2)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        event = last_event(ApplicationEvent.LOAN_CREATED)
        self.assertEqual(event.actor_username, self.assistant.username)
        self.assertEqual(event.object_id, res.data['id'])
        self.assertEqual(event.object_label, f'Préstamo {res.data["id"]}')
        self.assertEqual(event.detail['usuario'], self.assistant.username)
        self.assertEqual(event.detail['equipos'], ['Multímetro (2)'])
        self.assertIn('fecha_devolucion', event.detail)

    def test_rejected_loan_not_recorded(self):
        """Test a loan the server rejects leaves no event."""
        res = self.create_loan(self.admin_client, quantity=10)

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(ApplicationEvent.objects.exists())

    def test_loan_returned_recorded_once(self):
        """Test returning a loan records who closed it, and closing it
        again does not add another event."""
        loan_id = self.create_loan(client_for(self.assistant)).data['id']
        url = reverse('prestamo-detail', args=[loan_id])

        self.admin_client.patch(url, {'devuelto': True}, format='json')
        self.admin_client.patch(url, {'devuelto': True}, format='json')

        events = ApplicationEvent.objects.filter(
            event_type=ApplicationEvent.LOAN_RETURNED)
        self.assertEqual(events.count(), 1)
        self.assertEqual(events[0].actor_username, self.lab_admin.username)
        self.assertEqual(events[0].detail['usuario'], self.assistant.username)

    def test_loan_rolled_back_if_event_fails(self):
        """Test a loan whose event cannot be saved is not kept either."""
        client = client_for(self.assistant)
        with patch('loan.views.record_app_event',
                   side_effect=RuntimeError('sin bitácora')):
            client.raise_request_exception = False
            res = self.create_loan(client)

        self.assertEqual(res.status_code,
                         status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertFalse(Prestamo.objects.exists())
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity_on_loan, 0)

    def test_item_created_updated_deleted_recorded(self):
        """Test the item events keep its data and the changed fields."""
        res = self.admin_client.post(reverse('item-list'), {
            'nombre': 'Osciloscopio', 'quantity': 1,
            'marca': {'marca': 'Fluke'}, 'categories': [],
        }, format='json')
        item_id = res.data['id']
        created = last_event(ApplicationEvent.ITEM_CREATED)
        self.assertEqual(created.object_label, 'Osciloscopio')
        self.assertEqual(created.detail['datos']['marca'], 'Fluke')

        url = reverse('item-detail', args=[item_id])
        self.admin_client.patch(url, {'quantity': 4}, format='json')
        updated = last_event(ApplicationEvent.ITEM_UPDATED)
        self.assertEqual(updated.detail['cambios'], {'quantity': [1, 4]})

        self.admin_client.delete(url)
        deleted = last_event(ApplicationEvent.ITEM_DELETED)
        self.assertEqual(deleted.object_id, item_id)
        self.assertEqual(deleted.object_label, 'Osciloscopio')
        self.assertFalse(Item.objects.filter(id=item_id).exists())

    def test_update_without_changes_not_recorded(self):
        """Test saving an item with the same values adds no event."""
        url = reverse('item-detail', args=[self.item.id])

        self.admin_client.patch(url, {'quantity': 3}, format='json')

        self.assertFalse(ApplicationEvent.objects.filter(
            event_type=ApplicationEvent.ITEM_UPDATED).exists())

    def test_brand_and_category_recorded(self):
        """Test brands and categories record their events."""
        self.admin_client.post(reverse('brand-list'), {'marca': 'Tektronix'})
        category = Category.objects.create(nombre='Medición')
        self.admin_client.patch(
            reverse('category-detail', args=[category.id]),
            {'nombre': 'Medición eléctrica'})
        self.admin_client.delete(reverse('brand-detail',
                                         args=[self.brand.id]))

        self.assertEqual(
            last_event(ApplicationEvent.BRAND_CREATED).object_label,
            'Tektronix')
        self.assertEqual(
            last_event(ApplicationEvent.CATEGORY_UPDATED).detail['cambios'],
            {'nombre': ['Medición', 'Medición eléctrica']})
        self.assertEqual(
            last_event(ApplicationEvent.BRAND_DELETED).object_label, 'Fluke')

    def test_events_cannot_be_modified_or_deleted(self):
        """Test the application log is append-only."""
        self.create_loan(self.admin_client)
        event = ApplicationEvent.objects.first()

        with self.assertRaises(PermissionDenied):
            event.save()
        with self.assertRaises(PermissionDenied):
            event.delete()
        with self.assertRaises(PermissionDenied):
            ApplicationEvent.objects.all().update(object_label='x')
        with self.assertRaises(PermissionDenied):
            ApplicationEvent.objects.all().delete()


class ApplicationEventsApiTests(TestCase):
    """Test who can read the application log and its filters."""

    def setUp(self):
        self.lab_admin = Users.create_lab_admin(
            email='lab@example.com', password=PASSWORD,
            nombres='Luis', apellido_paterno='Mamani')
        self.assistant = Users.create_lab_assistant(
            email='ast@example.com', password=PASSWORD,
            nombres='Ana', apellido_paterno='López')
        self.security_admin = Users.create_security_admin(
            email='seg@example.com', password=PASSWORD,
            nombres='Juan', apellido_paterno='Pérez')
        client = client_for(self.lab_admin)
        client.post(reverse('brand-list'), {'marca': 'Fluke'})
        client.post(reverse('category-list'), {'nombre': 'Medición'})

    def test_lab_admin_reads_the_log(self):
        """Test the laboratory admin sees the events, newest first."""
        res = client_for(self.lab_admin).get(APP_EVENTS_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        types = [event['event_type'] for event in res.data['results']]
        self.assertEqual(types, [ApplicationEvent.CATEGORY_CREATED,
                                 ApplicationEvent.BRAND_CREATED])
        self.assertEqual(res.data['results'][0]['event_label'],
                         'Categoría creada')

    def test_filter_by_type_and_text(self):
        """Test the log filters by event type and by object name."""
        client = client_for(self.lab_admin)

        by_type = client.get(APP_EVENTS_URL,
                             {'tipo': ApplicationEvent.BRAND_CREATED})
        by_text = client.get(APP_EVENTS_URL, {'buscar': 'medic'})
        by_user = client.get(APP_EVENTS_URL,
                             {'buscar': self.lab_admin.username.upper()})

        self.assertEqual(len(by_type.data['results']), 1)
        self.assertEqual(by_text.data['results'][0]['object_label'],
                         'Medición')
        self.assertEqual(len(by_user.data['results']), 2)

    def test_assistant_and_security_admin_cannot_read(self):
        """Test roles without the permission get 403 (segregation, D18)."""
        for user in (self.assistant, self.security_admin):
            res = client_for(user).get(APP_EVENTS_URL)
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_lab_admin_role_has_the_permission(self):
        """Test the default laboratory admin role includes the log."""
        role = Role.objects.get(name=LAB_ADMIN)

        self.assertTrue(role.permissions.filter(
            codename='ver_bitacora_aplicacion').exists())

    def test_log_is_read_only(self):
        """Test there is no way to add, change or delete events by API."""
        client = client_for(self.lab_admin)

        for method in (client.post, client.put, client.patch, client.delete):
            res = method(APP_EVENTS_URL, {})
            self.assertEqual(res.status_code,
                             status.HTTP_405_METHOD_NOT_ALLOWED)
