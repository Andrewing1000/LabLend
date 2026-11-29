/// Evento de una bitácora: la de seguridad (D28) o la de aplicación (D34).
/// Solo lectura: el servidor no permite modificar ni eliminar eventos.
class SecurityEvent {
  /// Tipos de evento de la bitácora de seguridad y su nombre para mostrar.
  static const Map<String, String> types = {
    'inicio_sesion': 'Inicio de sesión',
    'inicio_sesion_fallido': 'Inicio de sesión fallido',
    'inicio_sesion_limitado': 'Inicio de sesión rechazado por el límite de intentos',
    'cierre_sesion': 'Cierre de sesión',
    'cuenta_creada': 'Cuenta creada',
    'cuenta_modificada': 'Cuenta modificada por el administrador',
    'perfil_modificado': 'Perfil propio modificado',
    'contrasena_propia_cambiada': 'Contraseña propia cambiada',
    'contrasena_actual_incorrecta':
        'Contraseña actual incorrecta al cambiar la contraseña',
    'enlace_restablecimiento_generado': 'Enlace de restablecimiento generado',
    'contrasena_restablecida': 'Contraseña restablecida con un enlace',
    'contrasena_vencida': 'Inicio de sesión con la contraseña vencida',
    'enlace_activacion_generado': 'Enlace de activación generado',
    'cuenta_activada': 'Cuenta activada con un enlace',
    'cuenta_bloqueada': 'Cuenta bloqueada por intentos fallidos',
    'cuenta_desbloqueada': 'Cuenta desbloqueada con un enlace',
    'acceso_denegado': 'Acción rechazada',
    'rol_creado': 'Rol creado',
    'rol_modificado': 'Rol modificado',
    'rol_eliminado': 'Rol eliminado',
    'parametros_modificados': 'Parámetros de seguridad modificados',
  };

  /// Tipos de evento de la bitácora de aplicación (D34): préstamos e
  /// inventario.
  static const Map<String, String> applicationTypes = {
    'prestamo_registrado': 'Préstamo registrado',
    'prestamo_devuelto': 'Préstamo devuelto',
    'equipo_creado': 'Equipo creado',
    'equipo_modificado': 'Equipo modificado',
    'equipo_eliminado': 'Equipo eliminado',
    'marca_creada': 'Marca creada',
    'marca_modificada': 'Marca modificada',
    'marca_eliminada': 'Marca eliminada',
    'categoria_creada': 'Categoría creada',
    'categoria_modificada': 'Categoría modificada',
    'categoria_eliminada': 'Categoría eliminada',
  };

  /// Nombre para mostrar de los campos que aparecen en el detalle.
  static const Map<String, String> _fieldNames = {
    'quantity': 'cantidad',
    'description': 'descripción',
    'serial_number': 'número de serie',
    'categories': 'categorías',
    'link': 'enlace',
    'fecha_devolucion': 'devolución',
  };

  final int id;
  final DateTime timestamp;
  final String eventType;
  final String label;
  final String actor;
  /// Cuenta afectada (bitácora de seguridad) o registro afectado: el
  /// préstamo, equipo, marca o categoría (bitácora de aplicación).
  final String target;
  /// target es un código de usuario, no el nombre de un registro.
  final bool targetIsAccount;
  final String? ip;
  final Map<String, dynamic> detail;

  SecurityEvent({
    required this.id,
    required this.timestamp,
    required this.eventType,
    required this.label,
    required this.actor,
    required this.target,
    required this.targetIsAccount,
    required this.ip,
    required this.detail,
  });

  factory SecurityEvent.fromJson(Map<String, dynamic> data) {
    final account = data.containsKey('target_username');
    return SecurityEvent(
      id: data['id'],
      timestamp: DateTime.parse(data['timestamp']).toLocal(),
      eventType: data['event_type'],
      label: data['event_label'] ?? data['event_type'],
      actor: data['actor_username'] ?? '',
      target: (account ? data['target_username'] : data['object_label']) ?? '',
      targetIsAccount: account,
      ip: data['ip'],
      detail: Map<String, dynamic>.from(data['detail'] ?? {}),
    );
  }

  static String _field(String name) => _fieldNames[name] ?? name;

  static String _value(dynamic value) {
    if (value is List) return value.isEmpty ? '—' : value.join(', ');
    if (value == null || value.toString().isEmpty) return '—';
    return value.toString();
  }

  /// Detalle en una línea legible, p. ej. "cantidad: de 1 a 4".
  String get detailText {
    final parts = <String>[];
    detail.forEach((key, value) {
      if (key == 'cambios' && value is Map) {
        value.forEach((field, change) {
          if (change is List && change.length == 2) {
            parts.add('${_field(field)}: de ${_value(change[0])} '
                'a ${_value(change[1])}');
          }
        });
      } else if (key == 'datos' && value is Map) {
        value.forEach((field, fieldValue) {
          if (fieldValue != null && _value(fieldValue) != '—') {
            parts.add('${_field(field)}: ${_value(fieldValue)}');
          }
        });
      } else if (key == 'contrasena_cambiada') {
        if (value == true) parts.add('contraseña cambiada');
      } else if (value != null && value.toString().isNotEmpty) {
        parts.add('${_field(key)}: ${_value(value)}');
      }
    });
    return parts.join(' · ');
  }
}
