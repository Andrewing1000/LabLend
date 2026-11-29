import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:frontend/models/SecurityParameters.dart';
import 'package:frontend/models/Session.dart';
import 'package:frontend/screens/PageBase.dart';
import 'package:frontend/screens/create_user.dart' show PageHeader;
import 'package:frontend/themes/AppTheme.dart';
import 'package:frontend/widgets/state_message.dart';
import 'package:frontend/widgets/user_form.dart' show FormSection;

/// Parámetros de seguridad que el administrador de seguridad configura
/// (D33): vencimiento e historial de las contraseñas, reglas de
/// complejidad, vigencia de los enlaces, bloqueo y sesiones. El servidor
/// valida el rango de cada uno y registra cada cambio en la bitácora.
class SecurityParametersPage extends PageBase {
  SecurityParametersPage({super.key});

  @override
  State<SecurityParametersPage> createState() => _SecurityParametersPageState();

  @override
  Future<PageBase> onDispose() async => this;

  @override
  Future<PageBase> onSet() async => this;
}

/// Grupos de la pantalla: título, explicación y parámetros que incluye.
const _groups = [
  (
    title: 'Vencimiento e historial',
    help: 'Cuánto dura cada contraseña y cuántas anteriores no se pueden repetir.',
    keys: [
      'password_max_age_days',
      'password_expiry_warning_days',
      'password_history_count',
    ],
  ),
  (
    title: 'Complejidad',
    help: 'Lo que debe tener cada contraseña nueva. Se aplica desde el próximo cambio.',
    keys: [
      'password_min_letters',
      'password_min_lowercase',
      'password_min_uppercase',
      'password_min_digits',
      'password_min_special',
    ],
  ),
  (
    title: 'Enlaces, bloqueo y sesiones',
    help: 'Los enlaces y las sesiones ya abiertas conservan la duración con la que se crearon.',
    keys: [
      'password_link_hours',
      'login_max_failed_attempts',
      'login_attempts_per_minute',
      'current_password_attempts_per_minute',
      'session_minutes',
    ],
  ),
];

class _SecurityParametersPageState extends State<SecurityParametersPage> {
  SecurityParameters? parameters;
  bool loading = true;
  bool saving = false;
  final Map<String, TextEditingController> controllers = {};
  Map<String, String> errors = {};

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    for (final controller in controllers.values) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _load() async {
    setState(() => loading = true);
    final result = await SessionManager.userManager.getSecurityParameters();
    if (!mounted) return;
    setState(() {
      loading = false;
      if (result != null) _show(result);
    });
  }

  void _show(SecurityParameters result) {
    parameters = result;
    errors = {};
    for (final parameter in result.parameters.values) {
      final controller =
          controllers.putIfAbsent(parameter.key, () => TextEditingController());
      controller.text = '${parameter.value}';
    }
  }

  /// Parámetros cuyo valor escrito difiere del guardado.
  Map<String, int?> get _changes {
    final changes = <String, int?>{};
    for (final parameter in parameters!.parameters.values) {
      final typed = int.tryParse(controllers[parameter.key]!.text.trim());
      if (typed != parameter.value) changes[parameter.key] = typed;
    }
    return changes;
  }

  /// Revisa en el cliente que cada valor esté en su rango; el servidor lo
  /// vuelve a revisar, junto con las reglas entre parámetros.
  bool _validate(Map<String, int?> changes) {
    final found = <String, String>{};
    changes.forEach((key, value) {
      final parameter = parameters![key]!;
      if (value == null) {
        found[key] = 'Escriba un número';
      } else if (value < parameter.min || value > parameter.max) {
        found[key] = 'Debe estar entre ${parameter.min} y ${parameter.max}';
      }
    });
    setState(() => errors = found);
    return found.isEmpty;
  }

  Future<void> _save() async {
    final changes = _changes;
    if (changes.isEmpty || !_validate(changes)) return;

    final summary = changes.entries
        .map((e) => '• ${parameters![e.key]!.label}: de '
            '${parameters![e.key]!.value} a ${e.value}')
        .join('\n');
    final confirmed = await SessionManager().confirmNotification(
        message: 'Se cambiarán estos parámetros de seguridad y el cambio '
            'quedará en la bitácora:\n$summary');
    if (!confirmed) return;

    setState(() => saving = true);
    final result = await SessionManager.userManager
        .updateSecurityParameters(changes.cast<String, int>());
    if (!mounted) return;
    setState(() {
      saving = false;
      if (result.parameters != null) {
        _show(result.parameters!);
        SessionManager().notification(notification: 'Parámetros guardados');
      } else if (result.errors != null) {
        errors = {
          for (final entry in result.errors!.entries)
            entry.key: entry.value is List
                ? (entry.value as List).join(' ')
                : '${entry.value}',
        };
      }
    });
  }

  void _discard() => setState(() => _show(parameters!));

  @override
  Widget build(BuildContext context) {
    final compact = AppBreakpoints.isCompact(context);
    return SingleChildScrollView(
      padding: EdgeInsets.all(compact ? AppSpacing.lg : AppSpacing.xxl),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 760),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const PageHeader(
                icon: Icons.tune,
                title: 'Parámetros de seguridad',
                subtitle: 'Contraseñas, bloqueo y sesiones. Los valores mínimos '
                    'impiden configurar una política más débil que la exigida.',
              ),
              if (loading)
                const Padding(
                  padding: EdgeInsets.all(AppSpacing.xxl),
                  child: Center(child: CircularProgressIndicator()),
                )
              else if (parameters == null)
                StateMessage.error(onAction: _load)
              else
                ..._form(compact),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _form(bool compact) {
    final hasChanges = _changes.isNotEmpty;
    return [
      for (final group in _groups)
        FormSection(
          title: group.title,
          children: [
            Text(group.help,
                style: TextStyle(fontSize: 13, height: 1.5, color: AppColors.textSecondary)),
            const SizedBox(height: AppSpacing.lg),
            for (final key in group.keys)
              if (parameters![key] != null)
                _ParameterRow(
                  parameter: parameters![key]!,
                  controller: controllers[key]!,
                  error: errors[key],
                  compact: compact,
                  onChanged: () => setState(() => errors.remove(key)),
                ),
          ],
        ),
      if (errors.containsKey('non_field_errors'))
        Padding(
          padding: const EdgeInsets.only(bottom: AppSpacing.md),
          child: Text(errors['non_field_errors']!,
              style: TextStyle(color: AppColors.error)),
        ),
      if (parameters!.updatedBy != null && parameters!.updatedAt != null)
        Padding(
          padding: const EdgeInsets.only(bottom: AppSpacing.lg),
          child: Text(
            'Última modificación: ${_date(parameters!.updatedAt!)}, por '
            '${parameters!.updatedBy}.',
            style: TextStyle(fontSize: 12, color: AppColors.textMuted),
          ),
        ),
      Wrap(
        alignment: WrapAlignment.end,
        spacing: AppSpacing.md,
        runSpacing: AppSpacing.md,
        children: [
          OutlinedButton(
            onPressed: saving || !hasChanges ? null : _discard,
            style: OutlinedButton.styleFrom(minimumSize: const Size(140, 48)),
            child: const Text('Descartar cambios'),
          ),
          FilledButton.icon(
            onPressed: saving || !hasChanges ? null : _save,
            style: FilledButton.styleFrom(minimumSize: const Size(180, 48)),
            icon: saving
                ? SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2, color: AppColors.onPrimary),
                  )
                : const Icon(Icons.save_outlined, size: 18),
            label: const Text('Guardar cambios'),
          ),
        ],
      ),
      const SizedBox(height: AppSpacing.xl),
    ];
  }

  String _date(DateTime date) {
    String two(int n) => n.toString().padLeft(2, '0');
    return '${two(date.day)}/${two(date.month)}/${date.year} '
        '${two(date.hour)}:${two(date.minute)}';
  }
}

/// Un parámetro: su nombre, el rango permitido y el campo numérico.
class _ParameterRow extends StatelessWidget {
  final SecurityParameter parameter;
  final TextEditingController controller;
  final String? error;
  final bool compact;
  final VoidCallback onChanged;

  const _ParameterRow({
    required this.parameter,
    required this.controller,
    required this.error,
    required this.compact,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    final changed = int.tryParse(controller.text.trim()) != parameter.value;
    final label = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(parameter.label,
            style: TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: AppColors.textPrimary)),
        const SizedBox(height: 2),
        Text(
          changed
              ? 'Entre ${parameter.min} y ${parameter.max} · guardado: ${parameter.value}'
              : 'Entre ${parameter.min} y ${parameter.max}',
          style: TextStyle(fontSize: 12, color: changed ? AppColors.primary : AppColors.textMuted),
        ),
      ],
    );
    final field = SizedBox(
      width: compact ? double.infinity : 140,
      child: TextField(
        controller: controller,
        keyboardType: TextInputType.number,
        inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(3)],
        textAlign: compact ? TextAlign.start : TextAlign.end,
        onChanged: (_) => onChanged(),
        decoration: InputDecoration(
          isDense: true,
          // El campo se marca en rojo; el mensaje va debajo de la fila, a lo
          // ancho, porque el del servidor puede ser largo.
          error: error == null ? null : const SizedBox.shrink(),
        ),
      ),
    );

    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.lg),
      child: Semantics(
        label: parameter.label,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            compact
                ? Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [label, const SizedBox(height: AppSpacing.sm), field],
                  )
                : Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(child: label),
                      const SizedBox(width: AppSpacing.lg),
                      field,
                    ],
                  ),
            if (error != null) ...[
              const SizedBox(height: AppSpacing.xs),
              Text(error!,
                  textAlign: compact ? TextAlign.start : TextAlign.end,
                  style: TextStyle(fontSize: 12, height: 1.4, color: AppColors.error)),
            ],
          ],
        ),
      ),
    );
  }
}
