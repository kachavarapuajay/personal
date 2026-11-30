import 'package:flutter/material.dart';

import '../core/format.dart';
import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';

class DaybookScreen extends StatefulWidget {
  const DaybookScreen({super.key});

  @override
  State<DaybookScreen> createState() => _DaybookScreenState();
}

class _DaybookScreenState extends State<DaybookScreen> {
  Future<DaybookReport>? _future;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _load();
  }

  void _load() {
    final state = AppScope.of(context);
    _future = state.api
        .daybook(apiDate(state.from), apiDate(state.to))
        .then((json) => DaybookReport.fromJson(json));
  }

  Future<void> _openVoucher(VoucherBrief voucher) async {
    final api = AppScope.of(context).api;
    try {
      final detail = VoucherDetail.fromJson(await api.voucher(voucher.id));
      if (!mounted) return;
      await showModalBottomSheet<void>(
        context: context,
        showDragHandle: true,
        isScrollControlled: true,
        builder: (context) => DraggableScrollableSheet(
          expand: false,
          initialChildSize: 0.7,
          builder: (context, controller) => ListView(
            controller: controller,
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
            children: [
              Text('${detail.voucherType} ${detail.number ?? ''}',
                  style: const TextStyle(
                      fontSize: 16, fontWeight: FontWeight.w600)),
              Text('${detail.date} · ${inr(detail.amount)}',
                  style: const TextStyle(fontSize: 12)),
              if (detail.party != null)
                Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Pill(text: detail.party!),
                ),
              const Divider(height: 24),
              ...detail.lines.map((line) => LabeledRow(
                    label: line.ledger,
                    value:
                        '${line.isDebit ? 'Dr' : 'Cr'} ${inr(line.amount)}',
                  )),
              if (detail.items.isNotEmpty) ...[
                const Divider(height: 24),
                const Text('Items',
                    style: TextStyle(fontWeight: FontWeight.w600)),
                const SizedBox(height: 6),
                ...detail.items.map((item) => LabeledRow(
                      label:
                          '${item.item} · ${item.qty.toStringAsFixed(item.qty % 1 == 0 ? 0 : 2)} ${item.uom ?? ''} @ ${inr(item.rate)}',
                      value: inr(item.amount),
                    )),
              ],
              if (detail.bills.isNotEmpty) ...[
                const Divider(height: 24),
                const Text('Bill references',
                    style: TextStyle(fontWeight: FontWeight.w600)),
                ...detail.bills
                    .map((bill) => LabeledRow(label: bill.name, value: inr(bill.amount))),
              ],
              if (detail.narration != null && detail.narration!.isNotEmpty) ...[
                const Divider(height: 24),
                Text(detail.narration!, style: const TextStyle(fontSize: 12)),
              ],
            ],
          ),
        ),
      );
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('$e')));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Daybook')),
      body: FutureView<DaybookReport>(
        future: _future!,
        onRetry: () => setState(_load),
        builder: (data) => data.vouchers.isEmpty
            ? const EmptyState(
                title: 'No vouchers in this period',
                icon: Icons.event_note_outlined)
            : ListView.builder(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
                itemCount: data.vouchers.length,
                itemBuilder: (context, index) {
                  final voucher = data.vouchers[index];
                  final date = parseDate(voucher.date);
                  final showDate = index == 0 ||
                      data.vouchers[index - 1].date != voucher.date;
                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (showDate)
                        Padding(
                          padding: const EdgeInsets.fromLTRB(4, 12, 4, 6),
                          child: Text(
                            date == null ? voucher.date : fullDate(date),
                            style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.w600,
                                color: Theme.of(context)
                                    .colorScheme
                                    .onSurfaceVariant),
                          ),
                        ),
                      Card(
                        child: ListTile(
                          dense: true,
                          title: Text(
                            '${voucher.voucherType} · ${voucher.number ?? ''}',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(fontSize: 13),
                          ),
                          subtitle: Text(voucher.party ?? '',
                              style: const TextStyle(fontSize: 11)),
                          trailing: AmountText(voucher.amount),
                          onTap: () => _openVoucher(voucher),
                        ),
                      ),
                    ],
                  );
                },
              ),
      ),
    );
  }
}
