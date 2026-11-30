import 'package:flutter/material.dart';

import '../core/format.dart';
import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';
import 'ledger_screen.dart';
import 'new_entry_screen.dart';

class PartyDetailScreen extends StatefulWidget {
  const PartyDetailScreen({super.key, required this.party});

  final String party;

  @override
  State<PartyDetailScreen> createState() => _PartyDetailScreenState();
}

class _PartyDetailScreenState extends State<PartyDetailScreen> {
  Future<PartyProfile>? _future;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _load();
  }

  void _load() {
    _future = AppScope.of(context)
        .api
        .party(widget.party)
        .then((json) => PartyProfile.fromJson(json));
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(widget.party)),
      body: FutureView<PartyProfile>(
        future: _future!,
        onRetry: () => setState(_load),
        builder: (profile) => ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(inr(profile.balance),
                        style: const TextStyle(
                            fontSize: 26, fontWeight: FontWeight.w700)),
                    const SizedBox(height: 4),
                    Text(
                      [
                        if (profile.group != null) profile.group!,
                        if (profile.gstin != null) 'GSTIN ${profile.gstin}',
                        if (profile.phone != null) profile.phone!,
                      ].join(' · '),
                      style: TextStyle(
                          fontSize: 11,
                          color: Theme.of(context).colorScheme.onSurfaceVariant),
                    ),
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        OutlinedButton.icon(
                          onPressed: () => Navigator.of(context).push(
                            MaterialPageRoute(
                              builder: (_) => LedgerScreen(
                                ledger: profile.party,
                                from: state.from,
                                to: state.to,
                              ),
                            ),
                          ),
                          icon: const Icon(Icons.menu_book_outlined, size: 16),
                          label: const Text('Ledger'),
                        ),
                        OutlinedButton.icon(
                          onPressed: () => Navigator.of(context).push(
                            MaterialPageRoute(
                              builder: (_) => NewEntryScreen(
                                initialParty: profile.party,
                                initialKind: 'sales_order',
                              ),
                            ),
                          ),
                          icon: const Icon(Icons.add_shopping_cart, size: 16),
                          label: const Text('New order'),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            GridView.count(
              crossAxisCount: 2,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              mainAxisSpacing: 10,
              crossAxisSpacing: 10,
              childAspectRatio: 1.9,
              children: [
                KpiCard(
                    title: 'Sales (12m)',
                    value: inrCompact(profile.sales12m),
                    subtitle: '${profile.invoices12m} invoices'),
                KpiCard(
                    title: 'Last sale',
                    value: profile.daysSinceLastSale == null
                        ? '—'
                        : '${profile.daysSinceLastSale} d',
                    subtitle: daysAgo(profile.daysSinceLastSale)),
                KpiCard(
                    title: 'Avg payment',
                    value: profile.avgPaymentDays == null
                        ? '—'
                        : '${profile.avgPaymentDays} d',
                    subtitle: 'from bill vs receipt'),
                KpiCard(
                    title: 'Overdue',
                    value: profile.ageing == null
                        ? '—'
                        : inrCompact(profile.ageing!.overdue),
                    subtitle: profile.ageing == null
                        ? ''
                        : 'oldest ${profile.ageing!.oldestDays} d'),
              ],
            ),
            if (profile.ageing != null && profile.ageing!.bills.isNotEmpty) ...[
              const SizedBox(height: 12),
              SectionCard(
                title: 'Open bills',
                subtitle: '${profile.ageing!.bills.length} unpaid references',
                child: Column(
                  children: profile.ageing!.bills
                      .map((bill) => LabeledRow(
                            label: '${bill.name} · ${bill.days} d',
                            value: inr(bill.amount),
                            icon: Icons.receipt_outlined,
                          ))
                      .toList(),
                ),
              ),
            ],
            if (profile.topItems.isNotEmpty) ...[
              const SizedBox(height: 12),
              SectionCard(
                title: 'Top items bought',
                child: Column(
                  children: profile.topItems
                      .map((item) => LabeledRow(
                          label: item.label, value: inr(item.amount)))
                      .toList(),
                ),
              ),
            ],
            const SizedBox(height: 12),
            SectionCard(
              title: 'Recent vouchers',
              child: profile.recent.isEmpty
                  ? const Padding(
                      padding: EdgeInsets.only(bottom: 8),
                      child: Text('No vouchers yet',
                          style: TextStyle(fontSize: 12)),
                    )
                  : Column(
                      children: profile.recent
                          .map((v) => LabeledRow(
                                label:
                                    '${v.voucherType} · ${shortDate(parseDate(v.date) ?? DateTime.now())}',
                                value: inr(v.amount),
                                icon: Icons.description_outlined,
                              ))
                          .toList(),
                    ),
            ),
            if (profile.visits.isNotEmpty) ...[
              const SizedBox(height: 12),
              SectionCard(
                title: 'Sales visits',
                child: Column(
                  children: profile.visits
                      .map((visit) => LabeledRow(
                            label:
                                '${shortDate(parseDate(visit.checkInAt) ?? DateTime.now())} · ${visit.minutes ?? 0} min',
                            value: visit.notes ?? '',
                            icon: Icons.place_outlined,
                          ))
                      .toList(),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
