import 'package:flutter/material.dart';

import '../core/format.dart';
import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';

class AnalysisScreen extends StatefulWidget {
  const AnalysisScreen({super.key, required this.kind, this.inactive = false});

  final String kind;
  final bool inactive;

  @override
  State<AnalysisScreen> createState() => _AnalysisScreenState();
}

class _AnalysisScreenState extends State<AnalysisScreen> {
  String _groupBy = 'customer';
  Future<AnalysisReport>? _future;
  Future<List<Map<String, dynamic>>>? _inactiveFuture;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _load();
  }

  void _load() {
    final state = AppScope.of(context);
    if (widget.inactive) {
      _inactiveFuture = state.api.inactiveCustomers(days: 60).then((data) =>
          ((data['parties'] as List?) ?? const [])
              .map((e) => Map<String, dynamic>.from(e as Map))
              .toList());
      return;
    }
    _future = state.api
        .analysis(widget.kind, _groupBy, apiDate(state.from), apiDate(state.to))
        .then((json) => AnalysisReport.fromJson(json));
  }

  @override
  Widget build(BuildContext context) {
    final title = widget.inactive
        ? 'Inactive customers'
        : '${widget.kind == 'sales' ? 'Sales' : 'Purchase'} analysis';
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: widget.inactive ? _buildInactive() : _buildAnalysis(),
    );
  }

  Widget _buildInactive() {
    return FutureView<List<Map<String, dynamic>>>(
      future: _inactiveFuture!,
      onRetry: () => setState(_load),
      builder: (rows) => rows.isEmpty
          ? const EmptyState(
              title: 'Everyone is ordering',
              message: 'No customer has been quiet for 60 days.')
          : ListView.separated(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
              itemCount: rows.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (context, index) {
                final row = rows[index];
                return Card(
                  child: ListTile(
                    title: Text('${row['party']}'),
                    subtitle: Text(
                      row['last_sale_date'] == null
                          ? 'Never purchased'
                          : 'Last sale ${row['last_sale_date']} · ${row['days_inactive']} days ago',
                      style: const TextStyle(fontSize: 11),
                    ),
                    trailing:
                        AmountText((row['balance'] as num?)?.toDouble() ?? 0),
                  ),
                );
              },
            ),
    );
  }

  Widget _buildAnalysis() {
    final options = {
      'customer': 'Customer',
      'item': 'Item',
      'stock_group': 'Item group',
      'ledger_group': 'Customer group',
      'month': 'Month',
    };
    return Column(
      children: [
        SizedBox(
          height: 48,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 12),
            children: options.entries
                .map((entry) => Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 4),
                      child: ChoiceChip(
                        label: Text(entry.value,
                            style: const TextStyle(fontSize: 12)),
                        selected: _groupBy == entry.key,
                        onSelected: (_) => setState(() {
                          _groupBy = entry.key;
                          _load();
                        }),
                      ),
                    ))
                .toList(),
          ),
        ),
        Expanded(
          child: FutureView<AnalysisReport>(
            future: _future!,
            onRetry: () => setState(_load),
            builder: (data) {
              if (data.rows.isEmpty) {
                return const EmptyState(
                    title: 'No data in this period',
                    message: 'Pick a wider date range on the dashboard.');
              }
              final maxAmount = data.rows
                  .map((r) => r.amount)
                  .reduce((a, b) => a > b ? a : b)
                  .abs();
              return ListView(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
                children: [
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Text('Total ${inr(data.total)} · ${data.rows.length} rows',
                        style: TextStyle(
                            fontSize: 12,
                            color:
                                Theme.of(context).colorScheme.onSurfaceVariant)),
                  ),
                  ...data.rows.map((row) => Padding(
                        padding: const EdgeInsets.only(bottom: 8),
                        child: Card(
                          child: Padding(
                            padding: const EdgeInsets.all(12),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Text(row.key,
                                          maxLines: 1,
                                          overflow: TextOverflow.ellipsis,
                                          style: const TextStyle(
                                              fontWeight: FontWeight.w500,
                                              fontSize: 13)),
                                    ),
                                    Text(inr(row.amount),
                                        style: const TextStyle(
                                            fontWeight: FontWeight.w700,
                                            fontSize: 13)),
                                  ],
                                ),
                                const SizedBox(height: 6),
                                ClipRRect(
                                  borderRadius: BorderRadius.circular(4),
                                  child: LinearProgressIndicator(
                                    value: maxAmount == 0
                                        ? 0
                                        : (row.amount.abs() / maxAmount)
                                            .clamp(0.0, 1.0),
                                    minHeight: 5,
                                    backgroundColor:
                                        const Color(0xFFE2E8F0),
                                  ),
                                ),
                                const SizedBox(height: 4),
                                Text(
                                  [
                                    '${row.share.toStringAsFixed(1)}%',
                                    if (row.qty != 0)
                                      '${row.qty.toStringAsFixed(row.qty % 1 == 0 ? 0 : 2)} qty',
                                    '${row.count} entries',
                                  ].join(' · '),
                                  style: const TextStyle(fontSize: 10),
                                ),
                              ],
                            ),
                          ),
                        ),
                      )),
                ],
              );
            },
          ),
        ),
      ],
    );
  }
}
