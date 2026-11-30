import 'package:flutter/material.dart';

import '../core/session.dart';
import 'entries_screen.dart';
import 'new_entry_screen.dart';
import 'settings_screen.dart';
import 'visits_screen.dart';

class MoreScreen extends StatelessWidget {
  const MoreScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Create in Tally',
                    style:
                        TextStyle(fontSize: 15, fontWeight: FontWeight.w600)),
                const SizedBox(height: 4),
                Text(
                  'Sales orders, invoices, receipts and payments sync back through the connector.',
                  style: TextStyle(
                      fontSize: 11,
                      color: Theme.of(context).colorScheme.onSurfaceVariant),
                ),
                const SizedBox(height: 12),
                FilledButton.icon(
                  onPressed: () => Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => const NewEntryScreen()),
                  ),
                  icon: const Icon(Icons.add, size: 18),
                  label: const Text('New entry'),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Column(
            children: [
              ListTile(
                leading: const Icon(Icons.cloud_upload_outlined),
                title: const Text('Entries sent to Tally'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => const EntriesScreen())),
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.place_outlined),
                title: const Text('Sales visits'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => const VisitsScreen())),
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.settings_outlined),
                title: const Text('Settings'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => const SettingsScreen())),
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.logout, color: Color(0xFFB91C1C)),
                title: const Text('Sign out'),
                onTap: state.logout,
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        Text(
          state.isLan
              ? 'LAN mode: data comes straight from the connector on your office PC.'
              : 'Server mode: data comes from your self-hosted OpenTally backend.',
          textAlign: TextAlign.center,
          style: TextStyle(
              fontSize: 10,
              color: Theme.of(context).colorScheme.onSurfaceVariant),
        ),
      ],
    );
  }
}
