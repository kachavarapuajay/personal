import 'package:flutter/material.dart';

import '../core/format.dart';
import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';
import 'outstanding_screen.dart';

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  Future<Dashboard>? _future;
  String _rangeKey = '';

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final state = AppScope.of(context);
    final key = '${state.from}|${state.to}';
    if (key != _rangeKey) {
      _rangeKey = key;
      _future = state.api
          .dashboard(apiDate(state.from), apiDate(state.to))
          .then((json) => Dashboard.fromJson(json));
    }
  }

  void _reload() {
    final state = AppScope.of(context);
    setState(() {
      _future = state.api
          .dashboard(apiDate(state.from), apiDate(state.to))
          .then((json) => Dashboard.fromJson(json));
    });
  }

  Future<void> _pickPeriod() async {
    final state = AppScope.of(context);
    final now = DateTime.now();
    final choice = await showModalBottomSheet<String>(
      context: context,
      showDragHandle: true,
      builder: (context) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              title: const Text('This month'),
              onTap: () => Navigator.pop(context, 'month'),
            ),
            ListTile(
              title: const Text('Last 30 days'),
              onTap: () => Navigator.pop(context, '30d'),
            ),
            ListTile(
              title: const Text('This financial year'),
              onTap: () => Navigator.pop(context, 'fy'),
            ),
            ListTile(
              title: const Text('Last financial year'),
              onTap: () => Navigator.pop(context, 'lastfy'),
            ),
            ListTile(
              title: const Text('Custom range…'),
              onTap: () => Navigator.pop(context, 'custom'),
            ),
            const SizedBox(height: 8),
          ],
        ),
      ),
    );
    if (choice == null) return;
    switch (choice) {
      case 'month':
        await state.setPeriod(DateTime(now.year, now.month, 1), now);
      case '30d':
        await state.setPeriod(now.subtract(const Duration(days: 30)), now);
      case 'fy':
        await state.setPeriod(fyStart(now), now);
      case 'lastfy':
        await state.setPeriod(
            DateTime(now.year - 1, 4, 1), DateTime(now.year, 3, 31));
      case 'custom':
        final picked = await showDateRangePicker(
          context: context,
          firstDate: DateTime(2015),
          lastDate: now,
          initialDateRange: DateTimeRange(start: state.from, end: state.to),
        );
        if (picked != null) await state.setPeriod(picked.start, picked.end);
    }
    _reload();
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    return FutureView<Dashboard>(
      future: _future!,
      onRetry: _reload,
      builder: (data) => RefreshIndicator(
        onRefresh: () async => _reload(),
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
          children: [
            InkWell(
              onTap: _pickPeriod,
              borderRadius: BorderRadius.circular(20),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Row(
                  children: [
                    const Icon(Icons.calendar_today_outlined, size: 14),
                    const SizedBox(width: 6),
                    Text(periodLabel(state.from, state.to),
                        style: const TextStyle(
                            fontSize: 12, fontWeight: FontWeight.w500)),
                    const Icon(Icons.expand_more, size: 16),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 10),
            GridView.count(
              crossAxisCount: 2,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              mainAxisSpacing: 10,
              crossAxisSpacing: 10,
              childAspectRatio: 1.65,
              children: [
                KpiCard(
                  title: 'Sales',
                  value: inrCompact(data.sales),
                  subtitle: '${data.invoiceCount} invoices',
                  icon: Icons.trending_up,
                  tint: const Color(0xFF0F766E),
                ),
                KpiCard(
                  title: 'Purchase',
                  value: inrCompact(data.purchase),
                  icon: Icons.shopping_cart_outlined,
                  tint: const Color(0xFF7C3AED),
                ),
                KpiCard(
                  title: 'Receivable',
                  value: inrCompact(data.receivable),
                  subtitle: data.receivableOverdue > 0
                      ? '${inrCompact(data.receivableOverdue)} overdue'
                      : 'all in time',
                  icon: Icons.south_west,
                  tint: const Color(0xFF0369A1),
                  onTap: () => Navigator.of(context).push(MaterialPageRoute(
                      builder: (_) =>
                          const OutstandingScreen(side: 'receivable'))),
                ),
                KpiCard(
                  title: 'Payable',
                  value: inrCompact(data.payable),
                  subtitle: data.payableOverdue > 0
                      ? '${inrCompact(data.payableOverdue)} overdue'
                      : 'all in time',
                  icon: Icons.north_east,
                  tint: const Color(0xFFB45309),
                  onTap: () => Navigator.of(context).push(MaterialPageRoute(
                      builder: (_) => const OutstandingScreen(side: 'payable'))),
                ),
                KpiCard(
                  title: 'Cash + Bank',
                  value: inrCompact(data.cashBank),
                  icon: Icons.account_balance_outlined,
                  tint: const Color(0xFF15803D),
                ),
                KpiCard(
                  title: 'Orders booked',
                  value: inrCompact(data.orders),
                  subtitle: '${data.orderCount} orders',
                  icon: Icons.receipt_long_outlined,
                  tint: const Color(0xFFBE123C),
                ),
              ],
            ),
            const SizedBox(height: 12),
            SectionCard(
              title: 'Sales trend',
              subtitle: 'Monthly, from Tally vouchers',
              child: MiniBarChart(
                values: data.trend.map((t) => t.sales).toList(),
                labels: data.trend
                    .map((t) => t.month.length >= 7 ? t.month.substring(5) : t.month)
                    .toList(),
                height: 130,
              ),
            ),
            const SizedBox(height: 12),
            SectionCard(
              title: 'Top customers',
              subtitle: 'By sales value in this period',
              child: data.topCustomers.isEmpty
                  ? const Padding(
                      padding: EdgeInsets.only(bottom: 8),
                      child: Text('No sales in this period',
                          style: TextStyle(fontSize: 12)),
                    )
                  : Column(
                      children: data.topCustomers
                          .map((c) => LabeledRow(
                              label: c.label, value: inr(c.amount)))
                          .toList(),
                    ),
            ),
            const SizedBox(height: 12),
            SectionCard(
              title: 'Top items',
              child: data.topItems.isEmpty
                  ? const Padding(
                      padding: EdgeInsets.only(bottom: 8),
                      child: Text('No items sold in this period',
                          style: TextStyle(fontSize: 12)),
                    )
                  : Column(
                      children: data.topItems
                          .map((i) => LabeledRow(
                                label: i.label,
                                value: inr(i.amount),
                                icon: Icons.inventory_2_outlined,
                              ))
                          .toList(),
                    ),
            ),
          ],
        ),
      ),
    );
  }
}
