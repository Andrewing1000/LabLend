from django.db import transaction
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from loan.models import Prestamo
from loan.serializers import SEE_ALL_LOANS, PrestamoSerializer
from core.audit import record_app_event
from core.models import ApplicationEvent
from core.permissions import has_permission

from loan.filters import PrestamoFilter


def loan_detail(prestamo):
    """What the application log (D34) keeps of a loan: whose it is, what
    was lent and until when."""
    return {
        'usuario': prestamo.usuario.username,
        'equipos': [f'{line.item.nombre} ({line.cantidad})'
                    for line in prestamo.prestamoitem_set.select_related(
                        'item')],
        'fecha_devolucion': prestamo.fecha_devolucion.date().isoformat(),
    }


class PrestamoViewSet(viewsets.ModelViewSet):
    # Solo los roles del laboratorio prestan equipos: el administrador de
    # seguridad gestiona cuentas, no préstamos (D18).
    required_permission = 'registrar_prestamos'
    queryset = Prestamo.objects.all()
    serializer_class = PrestamoSerializer
    filterset_class = PrestamoFilter
    # Los préstamos son el historial del laboratorio: no se borran (borrar
    # uno dejaba sus unidades reservadas para siempre).
    http_method_names = ['get', 'post', 'put', 'patch', 'head', 'options']

    # El préstamo y su evento se guardan juntos: si el registro falla, el
    # préstamo no queda sin rastro (D34).
    @transaction.atomic
    def perform_create(self, serializer):
        prestamo = serializer.save()
        record_app_event(ApplicationEvent.LOAN_CREATED, self.request,
                         prestamo, label=f'Préstamo {prestamo.pk}',
                         **loan_detail(prestamo))

    @transaction.atomic
    def perform_update(self, serializer):
        was_returned = serializer.instance.devuelto
        prestamo = serializer.save()
        if prestamo.devuelto and not was_returned:
            record_app_event(ApplicationEvent.LOAN_RETURNED, self.request,
                             prestamo, label=f'Préstamo {prestamo.pk}',
                             **loan_detail(prestamo))

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def get_object(self):
        instance = super().get_object()
        if instance.usuario != self.request.user \
                and not has_permission(self.request, SEE_ALL_LOANS):
            raise PermissionDenied("No tiene permiso para ver este préstamo.")

        return instance

    def get_queryset(self):
        queryset = super().get_queryset()
        if not has_permission(self.request, SEE_ALL_LOANS):
            return queryset.filter(usuario=self.request.user).order_by('fecha_devolucion')
        return queryset

