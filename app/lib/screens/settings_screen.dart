import 'package:flutter/material.dart';

import '../core/format.dart';
import '../core/session.dart';
import '../widgets/widgets.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final user = state.user ?? const {};
    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
        children: [
          SectionCard(
            title: 'Connection',
            child: Column(
              children: [
                LabeledRow(label: 'Mode', value: state.isLan ? 'Office LAN' : 'Server'),
                LabeledRow(label: 'Address', value: state.baseUrl),
                LabeledRow(label: 'Company', value: state.companyName),
                LabeledRow(
                    label: 'GSTIN', value: '${state.company?['gstin'] ?? '—'}'),
                LabeledRow(
                    label: 'Last sync',
                    value: state.lastSyncAt == null
                        ? 'never'
                        : fullDate(parseDate(state.lastSyncAt) ??
                            DateTime.now())),
              ],
            ),
          ),
          const SizedBox(height: 12),
          SectionCard(
            title: 'You',
            child: Column(
              children: [
                LabeledRow(
                    label: 'Signed in as',
                    value: '${user['name'] ?? user['email'] ?? '—'}'),
                LabeledRow(label: 'Role', value: '${user['role'] ?? '—'}'),
                LabeledRow(
                  label: 'Permissions',
                  value: state.permissions.contains('*')
                      ? 'all'
                      : '${state.permissions.length}',
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          SectionCard(
            title: 'Reporting period',
            child: Column(
              children: [
                LabeledRow(
                    label: 'From', value: fullDate(state.from)),
                LabeledRow(label: 'To', value: fullDate(state.to)),
                Align(
                  alignment: Alignment.centerLeft,
                  child: TextButton(
                    onPressed: () async {
                      final picked = await showDateRangePicker(
                        context: context,
                        firstDate: DateTime(2015),
                        lastDate: DateTime.now(),
                        initialDateRange:
                            DateTimeRange(start: state.from, end: state.to),
                      );
                      if (picked != null) {
                        await state.setPeriod(picked.start, picked.end);
                      }
                    },
                    child: const Text('Change period'),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Card(
            child: ListTile(
              leading: const Icon(Icons.logout, color: Color(0xFFB91C1C)),
              title: const Text('Sign out'),
              onTap: () async {
                await state.logout();
              },
            ),
          ),
          const SizedBox(height: 16),
          Text(
            'OpenTally 0.1.0 · open source (AGPL-3.0)\n'
            'Your books stay in Tally; this app only reads a synced copy.',
            textAlign: TextAlign.center,
            style: TextStyle(
                fontSize: 10, color: Theme.of(context).colorScheme.onSurfaceVariant),
          ),
        ],
      ),
    );
  }
}
