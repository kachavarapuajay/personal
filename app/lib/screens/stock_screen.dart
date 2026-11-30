import 'package:flutter/material.dart';

import '../core/format.dart';
import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';

class StockScreen extends StatefulWidget {
  const StockScreen({super.key});

  @override
  State<StockScreen> createState() => _StockScreenState();
}

class _StockScreenState extends State<StockScreen> {
  Future<StockSummary>? _stockFuture;
  Future<MovementReport>? _movementFuture;
  bool _lowOnly = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _load();
  }

  void _load() {
    final api = AppScope.of(context).api;
    _stockFuture = api
        .stock(lowOnly: _lowOnly)
        .then((json) => StockSummary.fromJson(json));
    _movementFuture =
        api.stockMovement(days: 30).then((json) => MovementReport.fromJson(json));
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 2,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('Stock'),
          bottom: const TabBar(tabs: [
            Tab(text: 'On hand'),
            Tab(text: 'Fast & dead'),
          ]),
        ),
        body: TabBarView(
          children: [
            _buildStock(),
            _buildMovement(),
          ],
        ),
      ),
    );
  }

  Widget _buildStock() {
    return FutureView<StockSummary>(
      future: _stockFuture!,
      onRetry: () => setState(_load),
      builder: (data) => ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
        children: [
          Row(
            children: [
              Expanded(
                child: KpiCard(
                  title: 'Stock value',
                  value: inrCompact(data.totalValue),
                  subtitle: '${data.count} items',
                  icon: Icons.inventory_2_outlined,
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: KpiCard(
                  title: 'Low stock',
                  value: '${data.lowStockCount}',
                  subtitle: 'at or below reorder level',
                  icon: Icons.warning_amber_outlined,
                  tint: const Color(0xFFB45309),
                ),
              ),
            ],
          ),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            value: _lowOnly,
            onChanged: (value) => setState(() {
              _lowOnly = value;
              _load();
            }),
            title: const Text('Only low stock', style: TextStyle(fontSize: 13)),
          ),
          if (data.items.isEmpty)
            const EmptyState(title: 'No stock items synced')
          else
            ...data.items.map((item) => Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Card(
                    child: ListTile(
                      title: Text(item.item,
                          maxLines: 1, overflow: TextOverflow.ellipsis),
                      subtitle: Text(
                        [
                          if (item.group != null) item.group!,
                          '${item.qty.toStringAsFixed(item.qty % 1 == 0 ? 0 : 2)} ${item.uom ?? ''}',
                          if (item.hsn != null) 'HSN ${item.hsn}',
                        ].join(' · '),
                        style: const TextStyle(fontSize: 11),
                      ),
                      trailing: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        crossAxisAlignment: CrossAxisAlignment.end,
                        children: [
                          AmountText(item.value, strong: true),
                          if (item.lowStock)
                            const Pill(
                                text: 'reorder',
                                color: Color(0xFFB45309)),
                        ],
                      ),
                    ),
                  ),
                )),
        ],
      ),
    );
  }

  Widget _buildMovement() {
    return FutureView<MovementReport>(
      future: _movementFuture!,
      onRetry: () => setState(_load),
      builder: (data) => ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
        children: [
          SectionCard(
            title: 'Fast moving',
            subtitle: 'Sold in the last ${data.windowDays} days',
            child: data.fastMoving.isEmpty
                ? const Text('No sales in this window',
                    style: TextStyle(fontSize: 12))
                : Column(
                    children: data.fastMoving
                        .take(15)
                        .map((item) => LabeledRow(
                              label: item.item,
                              value: inr(item.value),
                              icon: Icons.trending_up,
                            ))
                        .toList(),
                  ),
          ),
          const SizedBox(height: 12),
          SectionCard(
            title: 'Dead stock',
            subtitle: '${inr(data.deadValue)} locked up',
            child: data.deadStock.isEmpty
                ? const Text('Nothing is sitting idle. Nice.',
                    style: TextStyle(fontSize: 12))
                : Column(
                    children: data.deadStock
                        .take(20)
                        .map((item) => LabeledRow(
                              label: item.item,
                              value: inr(item.value),
                              icon: Icons.hourglass_empty,
                            ))
                        .toList(),
                  ),
          ),
        ],
      ),
    );
  }
}
