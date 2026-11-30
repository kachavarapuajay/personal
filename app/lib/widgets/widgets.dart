import 'dart:ui' show FontFeature;

import 'package:flutter/material.dart';

import '../core/api.dart';
import '../core/format.dart';

class KpiCard extends StatelessWidget {
  const KpiCard({
    super.key,
    required this.title,
    required this.value,
    this.subtitle,
    this.icon,
    this.tint,
    this.onTap,
    this.compact = true,
  });

  final String title;
  final String value;
  final String? subtitle;
  final IconData? icon;
  final Color? tint;
  final VoidCallback? onTap;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final color = tint ?? scheme.primary;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                children: [
                  if (icon != null) ...[
                    Icon(icon, size: 16, color: color),
                    const SizedBox(width: 6),
                  ],
                  Expanded(
                    child: Text(
                      title,
                      style: TextStyle(
                        fontSize: 12,
                        color: scheme.onSurfaceVariant,
                        fontWeight: FontWeight.w500,
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              FittedBox(
                fit: BoxFit.scaleDown,
                alignment: Alignment.centerLeft,
                child: Text(
                  value,
                  style: TextStyle(
                    fontSize: compact ? 20 : 26,
                    fontWeight: FontWeight.w700,
                    letterSpacing: -0.3,
                  ),
                ),
              ),
              if (subtitle != null) ...[
                const SizedBox(height: 4),
                Text(
                  subtitle!,
                  style: TextStyle(fontSize: 11, color: scheme.onSurfaceVariant),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class SectionCard extends StatelessWidget {
  const SectionCard({
    super.key,
    required this.title,
    required this.child,
    this.action,
    this.subtitle,
  });

  final String title;
  final Widget child;
  final Widget? action;
  final String? subtitle;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 14, 16, 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(title,
                          style: const TextStyle(
                              fontSize: 15, fontWeight: FontWeight.w600)),
                      if (subtitle != null)
                        Padding(
                          padding: const EdgeInsets.only(top: 2),
                          child: Text(subtitle!,
                              style: TextStyle(
                                  fontSize: 11,
                                  color:
                                      Theme.of(context).colorScheme.onSurfaceVariant)),
                        ),
                    ],
                  ),
                ),
                if (action != null) action!,
              ],
            ),
            const SizedBox(height: 10),
            child,
            const SizedBox(height: 6),
          ],
        ),
      ),
    );
  }
}

/// Lightweight bar chart — no chart dependency, no surprises.
class MiniBarChart extends StatelessWidget {
  const MiniBarChart({
    super.key,
    required this.values,
    this.labels = const [],
    this.height = 120,
    this.color,
  });

  final List<double> values;
  final List<String> labels;
  final double height;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    if (values.isEmpty) {
      return SizedBox(
        height: height,
        child: Center(
          child: Text('No data for this period',
              style: TextStyle(color: scheme.onSurfaceVariant, fontSize: 12)),
        ),
      );
    }
    final maxValue = values.reduce((a, b) => a > b ? a : b);
    final barColor = color ?? scheme.primary;
    return SizedBox(
      height: height,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.end,
        children: List.generate(values.length, (i) {
          final ratio = maxValue <= 0 ? 0.0 : (values[i] / maxValue).clamp(0.0, 1.0);
          return Expanded(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 2),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  Expanded(
                    child: Align(
                      alignment: Alignment.bottomCenter,
                      child: FractionallySizedBox(
                        heightFactor: ratio == 0 ? 0.02 : ratio,
                        widthFactor: 0.7,
                        child: Container(
                          decoration: BoxDecoration(
                            color: barColor.withOpacity(0.85),
                            borderRadius: const BorderRadius.vertical(
                                top: Radius.circular(4)),
                          ),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 4),
                  if (i < labels.length)
                    Text(
                      labels[i],
                      style: TextStyle(
                          fontSize: 9, color: scheme.onSurfaceVariant),
                      maxLines: 1,
                    ),
                ],
              ),
            ),
          );
        }),
      ),
    );
  }
}

class Pill extends StatelessWidget {
  const Pill({super.key, required this.text, this.color, this.icon});

  final String text;
  final Color? color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final base = color ?? scheme.primary;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: base.withOpacity(0.12),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 12, color: base),
            const SizedBox(width: 3),
          ],
          Text(text,
              style: TextStyle(
                  fontSize: 11, color: base, fontWeight: FontWeight.w600)),
        ],
      ),
    );
  }
}

class AmountText extends StatelessWidget {
  const AmountText(this.value, {super.key, this.size = 15, this.strong = false});

  final double value;
  final double size;
  final bool strong;

  @override
  Widget build(BuildContext context) {
    final negative = value < 0;
    return Text(
      inr(value),
      style: TextStyle(
        fontSize: size,
        fontWeight: strong ? FontWeight.w700 : FontWeight.w500,
        color: negative ? const Color(0xFFB91C1C) : null,
        fontFeatures: const [FontFeature.tabularFigures()],
      ),
    );
  }
}

class EmptyState extends StatelessWidget {
  const EmptyState({
    super.key,
    required this.title,
    this.message,
    this.icon = Icons.inbox_outlined,
    this.action,
  });

  final String title;
  final String? message;
  final IconData icon;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 40, color: scheme.outline),
            const SizedBox(height: 12),
            Text(title,
                textAlign: TextAlign.center,
                style: const TextStyle(fontWeight: FontWeight.w600)),
            if (message != null) ...[
              const SizedBox(height: 6),
              Text(message!,
                  textAlign: TextAlign.center,
                  style: TextStyle(color: scheme.onSurfaceVariant, fontSize: 12)),
            ],
            if (action != null) ...[const SizedBox(height: 16), action!],
          ],
        ),
      ),
    );
  }
}

class ErrorView extends StatelessWidget {
  const ErrorView({super.key, required this.message, this.onRetry});

  final String message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return EmptyState(
      icon: Icons.cloud_off_outlined,
      title: 'Could not load this',
      message: message,
      action: onRetry == null
          ? null
          : FilledButton.tonal(onPressed: onRetry, child: const Text('Try again')),
    );
  }
}

class FutureView<T> extends StatelessWidget {
  const FutureView({
    super.key,
    required this.future,
    required this.builder,
    this.onRetry,
  });

  final Future<T> future;
  final Widget Function(T data) builder;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<T>(
      future: future,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) {
          return const Center(
              child: Padding(
            padding: EdgeInsets.all(32),
            child: CircularProgressIndicator(strokeWidth: 2.5),
          ));
        }
        if (snapshot.hasError) {
          return ErrorView(message: '${snapshot.error}', onRetry: onRetry);
        }
        if (!snapshot.hasData) {
          return const EmptyState(title: 'Nothing to show');
        }
        return builder(snapshot.data as T);
      },
    );
  }
}

class LabeledRow extends StatelessWidget {
  const LabeledRow({
    super.key,
    required this.label,
    required this.value,
    this.icon,
    this.onTap,
    this.valueColor,
  });

  final String label;
  final String value;
  final IconData? icon;
  final VoidCallback? onTap;
  final Color? valueColor;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 9),
        child: Row(
          children: [
            if (icon != null) ...[
              Icon(icon, size: 16, color: Theme.of(context).colorScheme.outline),
              const SizedBox(width: 8),
            ],
            Expanded(child: Text(label, style: const TextStyle(fontSize: 13))),
            Text(value,
                style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    color: valueColor)),
            if (onTap != null)
              const Icon(Icons.chevron_right, size: 16, color: Colors.grey),
          ],
        ),
      ),
    );
  }
}


/// Shown when the app is running from cached data or has entries waiting.
class OfflineBanner extends StatelessWidget {
  const OfflineBanner({super.key, required this.status, required this.onRetry});

  final OfflineStatus status;
  final VoidCallback onRetry;

  String get _label {
    final parts = <String>[];
    if (status.offline) {
      final at = status.cachedAt;
      final when = at == null
          ? 'no connection'
          : 'showing data from ${at.hour.toString().padLeft(2, '0')}:${at.minute.toString().padLeft(2, '0')}';
      parts.add('Offline · $when');
    }
    if (status.hasPending) {
      parts.add('${status.pending} ${status.pending == 1 ? 'entry' : 'entries'} waiting to send');
    }
    return parts.join(' · ');
  }

  @override
  Widget build(BuildContext context) {
    if (!status.offline && !status.hasPending) return const SizedBox.shrink();
    final tint = status.offline ? const Color(0xFFB45309) : const Color(0xFF0369A1);
    return Material(
      color: tint.withOpacity(0.10),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(14, 6, 6, 6),
        child: Row(
          children: [
            Icon(status.offline ? Icons.cloud_off : Icons.cloud_upload, size: 15, color: tint),
            const SizedBox(width: 8),
            Expanded(
              child: Text(_label,
                  style: TextStyle(fontSize: 11, color: tint, fontWeight: FontWeight.w500)),
            ),
            TextButton(
              onPressed: onRetry,
              style: TextButton.styleFrom(
                  visualDensity: VisualDensity.compact,
                  padding: const EdgeInsets.symmetric(horizontal: 8)),
              child: const Text('Retry', style: TextStyle(fontSize: 11)),
            ),
          ],
        ),
      ),
    );
  }
}
