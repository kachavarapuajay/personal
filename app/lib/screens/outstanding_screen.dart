import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/api.dart';
import '../core/format.dart';
import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';
import 'party_detail_screen.dart';

class OutstandingScreen extends StatefulWidget {
  const OutstandingScreen({super.key, required this.side});

  final String side; // receivable | payable

  @override
  State<OutstandingScreen> createState() => _OutstandingScreenState();
}

class _OutstandingScreenState extends State<OutstandingScreen> {
  Future<OutstandingReport>? _future;

  bool get _isReceivable => widget.side == 'receivable';

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _load();
  }

  void _load() {
    final api = AppScope.of(context).api;
    _future = api
        .outstanding(widget.side, asOn: apiDate(DateTime.now()))
        .then((json) => OutstandingReport.fromJson(json));
  }

  Future<void> _openReminder(PartyOutstanding party) async {
    final api = AppScope.of(context).api;
    String channel = 'whatsapp';
    try {
      final result = await showModalBottomSheet<Map<String, dynamic>>(
        context: context,
        showDragHandle: true,
        isScrollControlled: true,
        builder: (context) {
          String message = '';
          bool loading = false;
          return StatefulBuilder(
            builder: (context, setSheetState) {
              Future<void> generate() async {
                setSheetState(() => loading = true);
                try {
                  final data = await api.createReminder(party.party, channel);
                  setSheetState(() {
                    message = data['message'] as String? ?? '';
                    loading = false;
                  });
                } on ApiException catch (e) {
                  setSheetState(() => loading = false);
                  ScaffoldMessenger.of(context)
                      .showSnackBar(SnackBar(content: Text(e.message)));
                }
              }

              return Padding(
                padding: EdgeInsets.only(
                    left: 20,
                    right: 20,
                    top: 8,
                    bottom: MediaQuery.of(context).viewInsets.bottom + 20),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text('Remind ${party.party}',
                        style: const TextStyle(
                            fontSize: 16, fontWeight: FontWeight.w600)),
                    const SizedBox(height: 4),
                    Text('${inr(party.amount)} outstanding · oldest bill ${party.oldestDays} days',
                        style: const TextStyle(fontSize: 12)),
                    const SizedBox(height: 12),
                    SegmentedButton<String>(
                      segments: const [
                        ButtonSegment(value: 'whatsapp', label: Text('WhatsApp')),
                        ButtonSegment(value: 'email', label: Text('Email')),
                        ButtonSegment(value: 'sms', label: Text('SMS')),
                      ],
                      selected: {channel},
                      onSelectionChanged: (v) =>
                          setSheetState(() => channel = v.first),
                    ),
                    const SizedBox(height: 12),
                    if (message.isEmpty)
                      FilledButton.tonal(
                        onPressed: loading ? null : generate,
                        child: Text(loading ? 'Preparing…' : 'Write reminder'),
                      )
                    else
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: const Color(0xFFF1F5F9),
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Text(message,
                            style: const TextStyle(fontSize: 12, height: 1.5)),
                      ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: OutlinedButton.icon(
                            onPressed: message.isEmpty
                                ? null
                                : () async {
                                    await Clipboard.setData(
                                        ClipboardData(text: message));
                                    if (context.mounted) {
                                      ScaffoldMessenger.of(context)
                                          .showSnackBar(const SnackBar(
                                              content: Text('Copied')));
                                    }
                                  },
                            icon: const Icon(Icons.copy, size: 16),
                            label: const Text('Copy'),
                          ),
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: FilledButton.icon(
                            onPressed: message.isEmpty
                                ? null
                                : () async {
                                    final data = await api.createReminder(
                                        party.party, channel);
                                    final links =
                                        (data['links'] as Map?) ?? const {};
                                    final url = links[channel] ?? links['text'];
                                    if (url is String) {
                                      await launchUrl(Uri.parse(url),
                                          mode: LaunchMode.externalApplication);
                                    }
                                  },
                            icon: const Icon(Icons.send, size: 16),
                            label: const Text('Send'),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              );
            },
          );
        },
      );
      if (result != null) _load();
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.message)));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    return Scaffold(
      appBar: AppBar(
        title: Text(_isReceivable ? 'Receivables' : 'Payables'),
      ),
      body: FutureView<OutstandingReport>(
        future: _future!,
        onRetry: () => setState(_load),
        builder: (data) => RefreshIndicator(
          onRefresh: () async => setState(_load),
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
            children: [
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(_isReceivable ? 'Total receivable' : 'Total payable',
                          style: TextStyle(
                              fontSize: 12,
                              color:
                                  Theme.of(context).colorScheme.onSurfaceVariant)),
                      const SizedBox(height: 4),
                      Text(inr(data.total),
                          style: const TextStyle(
                              fontSize: 26, fontWeight: FontWeight.w700)),
                      if (data.overdue > 0) ...[
                        const SizedBox(height: 6),
                        Pill(
                            text: '${inr(data.overdue)} overdue',
                            color: const Color(0xFFB91C1C),
                            icon: Icons.schedule),
                      ],
                      const SizedBox(height: 14),
                      Row(
                        children: data.buckets.entries
                            .map((entry) => Expanded(
                                  child: Column(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      Text(entry.key,
                                          style: TextStyle(
                                              fontSize: 10,
                                              color: Theme.of(context)
                                                  .colorScheme
                                                  .onSurfaceVariant)),
                                      const SizedBox(height: 2),
                                      FittedBox(
                                        fit: BoxFit.scaleDown,
                                        child: Text(inrCompact(entry.value),
                                            style: const TextStyle(
                                                fontSize: 13,
                                                fontWeight: FontWeight.w600)),
                                      ),
                                    ],
                                  ),
                                ))
                            .toList(),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 12),
              if (data.parties.isEmpty)
                const EmptyState(
                  title: 'All clear',
                  message: 'Nothing outstanding right now.',
                  icon: Icons.check_circle_outline,
                )
              else
                ...data.parties.map(
                  (party) => Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Card(
                      child: ListTile(
                        contentPadding:
                            const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                        title: Text(party.party,
                            maxLines: 1, overflow: TextOverflow.ellipsis),
                        subtitle: Padding(
                          padding: const EdgeInsets.only(top: 4),
                          child: Wrap(
                            spacing: 6,
                            children: [
                              Pill(
                                  text: party.oldestDays > 0
                                      ? 'oldest ${party.oldestDays} d'
                                      : 'current',
                                  color: party.oldestDays > 30
                                      ? const Color(0xFFB91C1C)
                                      : const Color(0xFF15803D)),
                              if (party.bills.isNotEmpty)
                                Pill(
                                    text: '${party.bills.length} bills',
                                    color: const Color(0xFF475569)),
                            ],
                          ),
                        ),
                        trailing: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          crossAxisAlignment: CrossAxisAlignment.end,
                          children: [
                            Text(inr(party.amount),
                                style: const TextStyle(
                                    fontWeight: FontWeight.w700, fontSize: 14)),
                            if (_isReceivable)
                              InkWell(
                                onTap: () => _openReminder(party),
                                child: const Padding(
                                  padding: EdgeInsets.only(top: 4),
                                  child: Text('Remind',
                                      style: TextStyle(
                                          fontSize: 11,
                                          fontWeight: FontWeight.w600,
                                          color: Color(0xFF0F766E))),
                                ),
                              ),
                          ],
                        ),
                        onTap: () => Navigator.of(context).push(MaterialPageRoute(
                            builder: (_) =>
                                PartyDetailScreen(party: party.party))),
                      ),
                    ),
                  ),
                ),
              if (_isReceivable) ...[
                const SizedBox(height: 8),
                Text(
                  'Ageing is computed from bill-wise references in Tally. '
                  'Unbilled balances show in 0-30 d.',
                  style: TextStyle(
                      fontSize: 10,
                      color: Theme.of(context).colorScheme.onSurfaceVariant),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
