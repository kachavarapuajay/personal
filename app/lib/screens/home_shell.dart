import 'package:flutter/material.dart';

import '../core/api.dart';
import '../core/session.dart';
import '../widgets/widgets.dart';
import 'dashboard_screen.dart';
import 'more_screen.dart';
import 'outstanding_screen.dart';
import 'parties_screen.dart';
import 'reports_hub.dart';

class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final pages = const [
      DashboardScreen(),
      OutstandingScreen(side: 'receivable'),
      PartiesScreen(),
      ReportsHub(),
      MoreScreen(),
    ];
    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(state.companyName,
                style: const TextStyle(
                    fontSize: 16, fontWeight: FontWeight.w600)),
            Text(
              state.isLan ? 'Office LAN' : 'Server',
              style: TextStyle(
                  fontSize: 11,
                  color: Theme.of(context).colorScheme.onSurfaceVariant),
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            onPressed: () async {
              try {
                await state.refreshBootstrap();
                setState(() {});
              } catch (_) {
                // surfaced by the screens themselves
              }
            },
            icon: const Icon(Icons.refresh),
          ),
          const SizedBox(width: 4),
        ],
      ),
      body: Column(
        children: [
          ValueListenableBuilder<OfflineStatus>(
            valueListenable: state.api.status,
            builder: (context, status, _) => OfflineBanner(
              status: status,
              onRetry: () async {
                await state.api.flushQueue();
                try {
                  await state.refreshBootstrap();
                } catch (_) {
                  // still offline
                }
                if (mounted) setState(() {});
              },
            ),
          ),
          Expanded(child: IndexedStack(index: _index, children: pages)),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(
              icon: Icon(Icons.dashboard_outlined),
              selectedIcon: Icon(Icons.dashboard),
              label: 'Home'),
          NavigationDestination(
              icon: Icon(Icons.account_balance_wallet_outlined),
              selectedIcon: Icon(Icons.account_balance_wallet),
              label: 'Money'),
          NavigationDestination(
              icon: Icon(Icons.people_outline),
              selectedIcon: Icon(Icons.people),
              label: 'Parties'),
          NavigationDestination(
              icon: Icon(Icons.insert_chart_outlined),
              selectedIcon: Icon(Icons.insert_chart),
              label: 'Reports'),
          NavigationDestination(
              icon: Icon(Icons.more_horiz), label: 'More'),
        ],
      ),
    );
  }
}
