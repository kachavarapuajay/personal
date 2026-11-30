import 'package:flutter/material.dart';

import '../core/format.dart';
import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';

class GstScreen extends StatefulWidget {
  const GstScreen({super.key});

  @override
  State<GstScreen> createState() => _GstScreenState();
}

class _GstScreenState extends State<GstScreen> {
  Future<GstReport>? _future;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _load();
  }

  void _load() {
    final state = AppScope.of(context);
    _future = state.api
        .gst(apiDate(state.from), apiDate(state.to))
        .then((json) => GstReport.fromJson(json));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('GST summary')),
      body: FutureView<GstReport>(
        future: _future!,
        onRetry: () => setState(_load),
        builder: (data) => ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
          children: [
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: const Color(0xFFFFF7ED),
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: const Color(0xFFFED7AA)),
              ),
              child: Text(data.note, style: const TextStyle(fontSize: 11)),
            ),
            const SizedBox(height: 12),
            if (data.months.isEmpty)
              const EmptyState(title: 'No tax ledgers found')
            else
              ...data.months.map((month) => Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: Card(
                      child: Padding(
                        padding: const EdgeInsets.all(14),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Expanded(
                                  child: Text(month.month,
                                      style: const TextStyle(
                                          fontWeight: FontWeight.w600)),
                                ),
                                Pill(text: '${month.invoices} invoices'),
                              ],
                            ),
                            const Divider(height: 18),
                            LabeledRow(
                                label: 'Taxable sales (output)',
                                value: inr(month.outputTaxable)),
                            LabeledRow(
                                label: 'Output tax',
                                value: inr(month.outputTax)),
                            LabeledRow(
                                label: 'Input tax credit',
                                value: inr(month.inputTax)),
                            LabeledRow(
                              label: 'Net payable',
                              value: inr(month.netPayable),
                              valueColor: month.netPayable > 0
                                  ? const Color(0xFFB91C1C)
                                  : const Color(0xFF15803D),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              'B2B ${inr(month.b2bTaxable)} · B2C ${inr(month.b2cTaxable)}',
                              style: const TextStyle(fontSize: 10),
                            ),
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
