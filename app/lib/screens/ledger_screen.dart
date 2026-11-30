import 'package:flutter/material.dart';

import '../core/format.dart';
import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';

class LedgerScreen extends StatefulWidget {
  const LedgerScreen({
    super.key,
    required this.ledger,
    required this.from,
    required this.to,
  });

  final String ledger;
  final DateTime from;
  final DateTime to;

  @override
  State<LedgerScreen> createState() => _LedgerScreenState();
}

class _LedgerScreenState extends State<LedgerScreen> {
  Future<LedgerReport>? _future;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _load();
  }

  void _load() {
    _future = AppScope.of(context)
        .api
        .ledger(widget.ledger, apiDate(widget.from), apiDate(widget.to))
        .then((json) => LedgerReport.fromJson(json));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(widget.ledger)),
      body: FutureView<LedgerReport>(
        future: _future!,
        onRetry: () => setState(_load),
        builder: (data) => ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  children: [
                    LabeledRow(label: 'Opening balance', value: inr(data.opening)),
                    LabeledRow(label: 'Debit total', value: inr(data.debitTotal)),
                    LabeledRow(label: 'Credit total', value: inr(data.creditTotal)),
                    const Divider(height: 16),
                    LabeledRow(
                      label: 'Closing balance',
                      value: inr(data.closing),
                      valueColor: const Color(0xFF0F766E),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            if (data.transactions.isEmpty)
              const EmptyState(title: 'No transactions in this period')
            else
              ...data.transactions.reversed.map((txn) => Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Card(
                      child: ListTile(
                        dense: true,
                        title: Text(
                          '${txn.voucherType} ${txn.number ?? ''}',
                          style: const TextStyle(fontSize: 13),
                        ),
                        subtitle: Text(txn.date,
                            style: const TextStyle(fontSize: 11)),
                        trailing: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          crossAxisAlignment: CrossAxisAlignment.end,
                          children: [
                            Text(
                              txn.debit > 0
                                  ? 'Dr ${inr(txn.debit)}'
                                  : 'Cr ${inr(txn.credit)}',
                              style: const TextStyle(
                                  fontSize: 12, fontWeight: FontWeight.w600),
                            ),
                            Text(inr(txn.balance),
                                style: const TextStyle(fontSize: 10)),
                          ],
                        ),
                      ),
                    ),
                  )),
          ],
        ),
      ),
    );
  }
}
