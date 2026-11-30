import 'package:flutter/material.dart';

import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';
import 'party_detail_screen.dart';

class PartiesScreen extends StatefulWidget {
  const PartiesScreen({super.key});

  @override
  State<PartiesScreen> createState() => _PartiesScreenState();
}

class _PartiesScreenState extends State<PartiesScreen> {
  final _search = TextEditingController();
  String? _side;
  Future<List<Party>>? _future;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _load();
  }

  void _load() {
    final api = AppScope.of(context).api;
    _future = api.parties(side: _side, search: _search.text.trim()).then(
          (data) => ((data['parties'] as List?) ?? const [])
              .map((e) => Party.fromJson(Map<String, dynamic>.from(e as Map)))
              .toList(),
        );
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Parties')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
            child: Column(
              children: [
                TextField(
                  controller: _search,
                  textInputAction: TextInputAction.search,
                  onSubmitted: (_) => setState(_load),
                  decoration: InputDecoration(
                    hintText: 'Search name or phone',
                    prefixIcon: const Icon(Icons.search, size: 18),
                    suffixIcon: IconButton(
                      icon: const Icon(Icons.close, size: 16),
                      onPressed: () {
                        _search.clear();
                        setState(_load);
                      },
                    ),
                  ),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    _chip('All', null),
                    const SizedBox(width: 8),
                    _chip('Customers', 'receivable'),
                    const SizedBox(width: 8),
                    _chip('Suppliers', 'payable'),
                  ],
                ),
              ],
            ),
          ),
          Expanded(
            child: FutureView<List<Party>>(
              future: _future!,
              onRetry: () => setState(_load),
              builder: (parties) => parties.isEmpty
                  ? const EmptyState(
                      title: 'No parties found',
                      message: 'Try another search, or sync again from the connector.',
                      icon: Icons.people_outline)
                  : ListView.separated(
                      padding: const EdgeInsets.fromLTRB(16, 4, 16, 24),
                      itemCount: parties.length,
                      separatorBuilder: (_, __) => const SizedBox(height: 8),
                      itemBuilder: (context, index) {
                        final party = parties[index];
                        return Card(
                          child: ListTile(
                            title: Text(party.name,
                                maxLines: 1, overflow: TextOverflow.ellipsis),
                            subtitle: Text(party.group ?? '',
                                style: const TextStyle(fontSize: 11)),
                            trailing: AmountText(party.balance, strong: true),
                            onTap: () => Navigator.of(context).push(
                              MaterialPageRoute(
                                  builder: (_) =>
                                      PartyDetailScreen(party: party.name)),
                            ),
                          ),
                        );
                      },
                    ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _chip(String label, String? side) {
    final selected = _side == side;
    return ChoiceChip(
      label: Text(label, style: const TextStyle(fontSize: 12)),
      selected: selected,
      onSelected: (_) => setState(() {
        _side = side;
        _load();
      }),
    );
  }
}
