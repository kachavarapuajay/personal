import 'package:flutter/material.dart';

import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';

class EntriesScreen extends StatefulWidget {
  const EntriesScreen({super.key});

  @override
  State<EntriesScreen> createState() => _EntriesScreenState();
}

class _EntriesScreenState extends State<EntriesScreen> {
  Future<List<EntryRecord>>? _future;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _load();
  }

  void _load() {
    _future = AppScope.of(context).api.entries().then((data) =>
        ((data['entries'] as List?) ?? const [])
            .map((e) => EntryRecord.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList());
  }

  Color _statusColor(String status) {
    switch (status) {
      case 'imported':
        return const Color(0xFF15803D);
      case 'failed':
        return const Color(0xFFB91C1C);
      case 'cancelled':
        return const Color(0xFF64748B);
      default:
        return const Color(0xFFB45309);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Entries sent to Tally')),
      body: FutureView<List<EntryRecord>>(
        future: _future!,
        onRetry: () => setState(_load),
        builder: (entries) => entries.isEmpty
            ? const EmptyState(
                title: 'Nothing queued yet',
                message: 'Create a sales order or receipt from the app.',
                icon: Icons.cloud_upload_outlined)
            : RefreshIndicator(
                onRefresh: () async => setState(_load),
                child: ListView.separated(
                  padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
                  itemCount: entries.length,
                  separatorBuilder: (_, __) => const SizedBox(height: 8),
                  itemBuilder: (context, index) {
                    final entry = entries[index];
                    return Card(
                      child: ListTile(
                        title: Text(
                          entry.kind.replaceAll('_', ' '),
                          style: const TextStyle(fontSize: 13),
                        ),
                        subtitle: Text(
                          [
                            '#${entry.id}',
                            entry.voucherNumber ?? '',
                            entry.error ?? '',
                          ].where((e) => e.isNotEmpty).join(' · '),
                          style: const TextStyle(fontSize: 11),
                          maxLines: 2,
                        ),
                        trailing: Pill(
                          text: entry.status,
                          color: _statusColor(entry.status),
                        ),
                      ),
                    );
                  },
                ),
              ),
      ),
    );
  }
}
