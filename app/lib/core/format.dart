import 'package:intl/intl.dart';

final NumberFormat _inr = NumberFormat.currency(
  locale: 'en_IN',
  symbol: '₹',
  decimalDigits: 0,
);
final NumberFormat _inrPaise = NumberFormat.currency(
  locale: 'en_IN',
  symbol: '₹',
  decimalDigits: 2,
);
final DateFormat _dayMonth = DateFormat('d MMM');
final DateFormat _full = DateFormat('d MMM yyyy');
final DateFormat _apiDate = DateFormat('yyyy-MM-dd');

/// ₹1,23,456 — Indian grouping. Small paise amounts keep two decimals.
String inr(num value, {bool paise = false}) {
  final v = value.toDouble();
  if (!paise && v == v.roundToDouble()) return _inr.format(v);
  return paise ? _inrPaise.format(v) : _inr.format(v);
}

/// ₹1.2 L / ₹3.4 Cr for tight spaces like KPI cards.
String inrCompact(num value) {
  final v = value.toDouble();
  final sign = v < 0 ? '-' : '';
  final a = v.abs();
  if (a >= 10000000) return '$sign₹${(a / 10000000).toStringAsFixed(2)} Cr';
  if (a >= 100000) return '$sign₹${(a / 100000).toStringAsFixed(2)} L';
  if (a >= 1000) return '$sign₹${(a / 1000).toStringAsFixed(1)} K';
  return '$sign₹${a.toStringAsFixed(0)}';
}

String shortDate(DateTime date) => _dayMonth.format(date);
String fullDate(DateTime date) => _full.format(date);
String apiDate(DateTime date) => _apiDate.format(date);

DateTime? parseDate(String? value) =>
    value == null ? null : DateTime.tryParse(value);

/// "5 days ago" style label used for last-sale and ageing.
String daysAgo(int? days) {
  if (days == null) return 'never';
  if (days <= 0) return 'today';
  if (days == 1) return 'yesterday';
  if (days < 30) return '$days days ago';
  final months = (days / 30).floor();
  return months == 1 ? '1 month ago' : '$months months ago';
}

String ageLabel(int days) {
  if (days <= 30) return '0-30 d';
  if (days <= 60) return '31-60 d';
  if (days <= 90) return '61-90 d';
  return '90+ d';
}

DateTime fyStart([DateTime? now]) {
  final today = now ?? DateTime.now();
  return today.month >= 4
      ? DateTime(today.year, 4, 1)
      : DateTime(today.year - 1, 4, 1);
}

String periodLabel(DateTime from, DateTime to) =>
    '${shortDate(from)} – ${shortDate(to)}';
