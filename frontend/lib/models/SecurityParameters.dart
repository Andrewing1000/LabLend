import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:frontend/models/Session.dart';

/// Política de contraseñas, bloqueo y sesiones que el administrador de
/// seguridad configura (D33). La aplicación la pide al servidor
/// (/user/password-policy/, público) y la usa en todos sus textos y reglas,
/// en lugar de tener los números escritos. Mientras no llega, se usan los
/// valores por omisión del servidor.
class PasswordPolicy {
  final int maxAgeDays;
  final int expiryWarningDays;
  final int historyCount;
  final int minLetters;
  final int minLowercase;
  final int minUppercase;
  final int minDigits;
  final int minSpecial;
  final int linkHours;
  final int maxFailedAttempts;
  final int sessionMinutes;

  const PasswordPolicy({
    this.maxAgeDays = 90,
    this.expiryWarningDays = 7,
    this.historyCount = 5,
    this.minLetters = 12,
    this.minLowercase = 1,
    this.minUppercase = 1,
    this.minDigits = 1,
    this.minSpecial = 1,
    this.linkHours = 24,
    this.maxFailedAttempts = 3,
    this.sessionMinutes = 15,
  });

  factory PasswordPolicy.fromJson(Map<String, dynamic> data) {
    const defaults = PasswordPolicy();
    int value(String key, int fallback) =>
        data[key] is int ? data[key] as int : fallback;
    return PasswordPolicy(
      maxAgeDays: value('password_max_age_days', defaults.maxAgeDays),
      expiryWarningDays:
          value('password_expiry_warning_days', defaults.expiryWarningDays),
      historyCount: value('password_history_count', defaults.historyCount),
      minLetters: value('password_min_letters', defaults.minLetters),
      minLowercase: value('password_min_lowercase', defaults.minLowercase),
      minUppercase: value('password_min_uppercase', defaults.minUppercase),
      minDigits: value('password_min_digits', defaults.minDigits),
      minSpecial: value('password_min_special', defaults.minSpecial),
      linkHours: value('password_link_hours', defaults.linkHours),
      maxFailedAttempts:
          value('login_max_failed_attempts', defaults.maxFailedAttempts),
      sessionMinutes: value('session_minutes', defaults.sessionMinutes),
    );
  }

  /// Mínimo real de caracteres: las letras más los números y los símbolos
  /// obligatorios.
  int get minLength => minLetters + minDigits + minSpecial;

  /// Contraseñas anteriores que no se pueden repetir, sin contar la actual.
  int get previousCount => historyCount - 1;

  /// "una letra mayúscula" o "3 letras mayúsculas", según n.
  static String count(int n, String one, String many) =>
      n == 1 ? one : '$n $many';

  /// La política vigente. Las pantallas la leen al dibujarse; quien
  /// necesite redibujarse cuando cambie puede escucharla.
  static final ValueNotifier<PasswordPolicy> current =
      ValueNotifier(const PasswordPolicy());

  /// Pide la política al servidor. Si falla, se conserva la anterior.
  static Future<void> refresh() async {
    try {
      final response =
          await SessionManager.httpHandler.getRequest('/user/password-policy/');
      if (response.data is Map<String, dynamic>) {
        current.value = PasswordPolicy.fromJson(response.data);
      }
    } on DioException catch (e) {
      if (kDebugMode) debugPrint('No se pudo leer la política: $e');
    }
  }
}

/// Un parámetro de seguridad con su rango permitido, tal como lo devuelve
/// el servidor (/user/security-parameters/).
class SecurityParameter {
  final String key;
  final String label;
  final int min;
  final int max;
  int value;

  SecurityParameter(
      {required this.key,
      required this.label,
      required this.min,
      required this.max,
      required this.value});
}

/// Los parámetros de seguridad completos, como los ve y cambia el
/// administrador de seguridad (D33).
class SecurityParameters {
  final Map<String, SecurityParameter> parameters;
  final DateTime? updatedAt;
  final String? updatedBy;

  SecurityParameters(
      {required this.parameters, this.updatedAt, this.updatedBy});

  factory SecurityParameters.fromJson(Map<String, dynamic> data) {
    final limits = (data['limits'] as Map).cast<String, dynamic>();
    final parameters = <String, SecurityParameter>{};
    for (final entry in limits.entries) {
      final limit = (entry.value as Map).cast<String, dynamic>();
      parameters[entry.key] = SecurityParameter(
        key: entry.key,
        label: limit['label'] as String,
        min: limit['min'] as int,
        max: limit['max'] as int,
        value: data[entry.key] as int,
      );
    }
    final updatedAt = data['updated_at'];
    return SecurityParameters(
      parameters: parameters,
      updatedAt:
          updatedAt is String ? DateTime.tryParse(updatedAt)?.toLocal() : null,
      updatedBy: data['updated_by'] as String?,
    );
  }

  SecurityParameter? operator [](String key) => parameters[key];
}

/// Resultado de guardar los parámetros: los guardados, los errores por
/// campo del servidor, o ninguno de los dos si la petición no se pudo hacer.
class ParametersSaveResult {
  final SecurityParameters? parameters;
  final Map<String, dynamic>? errors;

  const ParametersSaveResult({this.parameters, this.errors});
}
