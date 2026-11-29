# views.py
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets, status, generics
from .models import Brand, Category, Item
from .serializers import BrandSerializer, CategorySerializer, ItemSerializer, ItemImageSerializer
from .filters import ItemFilter

from django.db import transaction
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import permissions

from core.audit import changes, record_app_event, snapshot
from core.models import ApplicationEvent


class InventoryLogMixin:
    """Records every change to the inventory in the application log (D34).

    The change and its event are saved together: if the event cannot be
    recorded, the change is undone too.
    """

    created_event = updated_event = deleted_event = None
    # Campos cuyo valor anterior y nuevo se guardan al modificar.
    logged_fields = []

    @transaction.atomic
    def perform_create(self, serializer):
        instance = serializer.save()
        record_app_event(self.created_event, self.request, instance,
                         datos=snapshot(instance, self.logged_fields))

    @transaction.atomic
    def perform_update(self, serializer):
        before = snapshot(serializer.instance, self.logged_fields)
        instance = serializer.save()
        changed = changes(before, snapshot(instance, self.logged_fields))
        if changed:
            record_app_event(self.updated_event, self.request, instance,
                             cambios=changed)

    @transaction.atomic
    def perform_destroy(self, instance):
        record_app_event(self.deleted_event, self.request, instance,
                         datos=snapshot(instance, self.logged_fields))
        instance.delete()


class BrandViewSet(InventoryLogMixin, viewsets.ModelViewSet):
    required_permission = 'gestionar_inventario'
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer
    created_event = ApplicationEvent.BRAND_CREATED
    updated_event = ApplicationEvent.BRAND_UPDATED
    deleted_event = ApplicationEvent.BRAND_DELETED
    logged_fields = ['marca']


class CategoryViewSet(InventoryLogMixin, viewsets.ModelViewSet):
    required_permission = 'gestionar_inventario'
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    created_event = ApplicationEvent.CATEGORY_CREATED
    updated_event = ApplicationEvent.CATEGORY_UPDATED
    deleted_event = ApplicationEvent.CATEGORY_DELETED
    logged_fields = ['nombre', 'description']


class ItemViewSet(InventoryLogMixin, viewsets.ModelViewSet):
    required_permission = 'gestionar_inventario'
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filterset_class = ItemFilter
    created_event = ApplicationEvent.ITEM_CREATED
    updated_event = ApplicationEvent.ITEM_UPDATED
    deleted_event = ApplicationEvent.ITEM_DELETED
    # quantity_on_loan no: la cambian los préstamos, que tienen su evento.
    logged_fields = ['nombre', 'description', 'link', 'marca', 'categories',
                     'serial_number', 'quantity']


    def get_serializer_class(self):
        if self.action == 'upload_image':
            return ItemImageSerializer
        return self.serializer_class

    def destroy(self, request, *args, **kwargs):
        # Borrar un equipo prestado borraba también esas líneas de los
        # préstamos en curso: se perdía qué tiene cada persona.
        item = self.get_object()
        if item.prestamoitem_set.filter(prestamo__devuelto=False).exists():
            return Response(
                {'detail': 'El equipo tiene préstamos en curso; '
                           'se puede eliminar cuando se devuelvan.'},
                status=status.HTTP_400_BAD_REQUEST)
        return super().destroy(request, *args, **kwargs)

    @action(methods=['POST'], detail=True, url_path='upload-image')
    def upload_image(self, request, pk = None):
        item = self.get_object()
        serializer = self.get_serializer(item, data = request.data)

        if serializer.is_valid():
            with transaction.atomic():
                serializer.save()
                record_app_event(ApplicationEvent.ITEM_UPDATED, request,
                                 item, imagen='reemplazada')
            return Response(serializer.data, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# Catálogo público: lo consulta cualquiera, incluso sin sesión.

class ListBrandsView(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer


class ListCategoriesView(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class ListItemsView(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filterset_class = ItemFilter
