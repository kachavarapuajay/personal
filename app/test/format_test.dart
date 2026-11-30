import 'package:flutter_test/flutter_test.dart';
import 'package:opentally/core/format.dart';

void main() {
  test('compact currency uses lakh and crore', () {
    expect(inrCompact(1500), '₹1.5 K');
    expect(inrCompact(250000), '₹2.50 L');
    expect(inrCompact(32500000), '₹3.25 Cr');
    expect(inrCompact(-250000), '-₹2.50 L');
  });

  test('inr uses Indian digit grouping', () {
    expect(inr(1234567), contains('12,34,567'));
  });

  test('financial year starts in April', () {
    expect(fyStart(DateTime(2025, 3, 15)), DateTime(2024, 4, 1));
    expect(fyStart(DateTime(2025, 4, 2)), DateTime(2025, 4, 1));
  });

  test('age labels follow the receivable buckets', () {
    expect(ageLabel(10), '0-30 d');
    expect(ageLabel(45), '31-60 d');
    expect(ageLabel(200), '90+ d');
  });

  test('daysAgo is human readable', () {
    expect(daysAgo(null), 'never');
    expect(daysAgo(0), 'today');
    expect(daysAgo(1), 'yesterday');
    expect(daysAgo(75), '2 months ago');
  });
}
