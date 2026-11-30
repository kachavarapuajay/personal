import 'package:flutter/material.dart';

import '../core/api.dart';
import '../core/format.dart';
import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';

class _ItemDraft {
  final name = TextEditingController();
  final qty = TextEditingController(text: '1');
  final rate = TextEditingController();
}

class NewEntryScreen extends StatefulWidget {
  const NewEntryScreen({super.key, this.initialParty, this.initialKind});

  final String? initialParty;
  final String? initialKind;

  @override
  State<NewEntryScreen> createState() => _NewEntryScreenState();
}

class _NewEntryScreenState extends State<NewEntryScreen> {
  static const _kinds = {
    'sales_order': 'Sales order',
    'sales_invoice': 'Sales invoice',
    'receipt': 'Receipt',
    'payment': 'Payment',
    'ledger_create': 'New ledger',
  };

  late String _kind = widget.initialKind ?? 'sales_order';
  final _narration = TextEditingController();
  final _amount = TextEditingController();
  final _bank = TextEditingController(text: 'Cash');
  final _ledgerName = TextEditingController();
  final _ledgerParent = TextEditingController(text: 'Sundry Debtors');
  final _ledgerGstin = TextEditingController();
  final _ledgerPhone = TextEditingController();
  final _items = <_ItemDraft>[_ItemDraft()];

  String? _party;
  bool _busy = false;
  Future<List<Party>>? _partiesFuture;

  bool get _needsItems =>
      _kind == 'sales_order' || _kind == 'sales_invoice';
  bool get _needsAmount => _kind == 'receipt' || _kind == 'payment';
  bool get _isMaster => _kind == 'ledger_create';

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _partiesFuture ??= AppScope.of(context)
        .api
        .parties()
        .then((data) => ((data['parties'] as List?) ?? const [])
            .map((e) => Party.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList());
  }

  @override
  void dispose() {
    _narration.dispose();
    _amount.dispose();
    _bank.dispose();
    _ledgerName.dispose();
    _ledgerParent.dispose();
    _ledgerGstin.dispose();
    _ledgerPhone.dispose();
    for (final item in _items) {
      item.name.dispose();
      item.qty.dispose();
      item.rate.dispose();
    }
    super.dispose();
  }

  Map<String, dynamic> _buildPayload() {
    if (_isMaster) {
      return {
        'name': _ledgerName.text.trim(),
        'parent': _ledgerParent.text.trim(),
        if (_ledgerGstin.text.trim().isNotEmpty) 'gstin': _ledgerGstin.text.trim(),
        if (_ledgerPhone.text.trim().isNotEmpty) 'phone': _ledgerPhone.text.trim(),
      };
    }
    if (_needsItems) {
      return {
        'party': _party,
        'narration': _narration.text.trim(),
        'items': _items
            .where((i) => i.name.text.trim().isNotEmpty)
            .map((i) => {
                  'item': i.name.text.trim(),
                  'qty': double.tryParse(i.qty.text) ?? 0,
                  'rate': double.tryParse(i.rate.text) ?? 0,
                })
            .toList(),
      };
    }
    return {
      'party': _party,
      'amount': double.tryParse(_amount.text) ?? 0,
      'bank_ledger': _bank.text.trim(),
      'narration': _narration.text.trim(),
    };
  }

  Future<void> _submit() async {
    final api = AppScope.of(context).api;
    final payload = _buildPayload();
    if (!_isMaster && (_party == null || _party!.isEmpty)) {
      _snack('Pick a party first');
      return;
    }
    if (_needsItems && (payload['items'] as List).isEmpty) {
      _snack('Add at least one item');
      return;
    }
    if (_needsAmount && (payload['amount'] as double) <= 0) {
      _snack('Enter an amount');
      return;
    }
    setState(() => _busy = true);
    try {
      final result = await api.createEntry(_kind, payload);
      if (!mounted) return;
      _snack('${result['message'] ?? 'Queued for Tally'} (#${result['id']})');
      Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      _snack(e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _snack(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('New entry')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 100),
        children: [
          DropdownButtonFormField<String>(
            value: _kind,
            decoration: const InputDecoration(labelText: 'Entry type'),
            items: _kinds.entries
                .map((e) =>
                    DropdownMenuItem(value: e.key, child: Text(e.value)))
                .toList(),
            onChanged: (value) => setState(() => _kind = value ?? _kind),
          ),
          const SizedBox(height: 12),
          if (_isMaster) ...[
            TextField(
              controller: _ledgerName,
              decoration: const InputDecoration(labelText: 'Ledger name'),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _ledgerParent,
              decoration: const InputDecoration(labelText: 'Under group'),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _ledgerGstin,
              decoration: const InputDecoration(labelText: 'GSTIN (optional)'),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _ledgerPhone,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(labelText: 'Phone (optional)'),
            ),
          ] else ...[
            FutureView<List<Party>>(
              future: _partiesFuture!,
              onRetry: () => setState(() => _partiesFuture = null),
              builder: (parties) => DropdownButtonFormField<String>(
                value: _party ??
                    (widget.initialParty != null &&
                            parties.any((p) => p.name == widget.initialParty)
                        ? widget.initialParty
                        : null),
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Party'),
                items: parties
                    .map((p) => DropdownMenuItem(
                        value: p.name,
                        child: Text(p.name,
                            maxLines: 1, overflow: TextOverflow.ellipsis)))
                    .toList(),
                onChanged: (value) => setState(() => _party = value),
              ),
            ),
            const SizedBox(height: 12),
            if (_needsItems) ...[
              Row(
                children: [
                  const Expanded(
                    child: Text('Items',
                        style: TextStyle(fontWeight: FontWeight.w600)),
                  ),
                  TextButton.icon(
                    onPressed: () =>
                        setState(() => _items.add(_ItemDraft())),
                    icon: const Icon(Icons.add, size: 16),
                    label: const Text('Add'),
                  ),
                ],
              ),
              ...List.generate(_items.length, (index) {
                final item = _items[index];
                return Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        flex: 3,
                        child: TextField(
                          controller: item.name,
                          decoration: const InputDecoration(
                              labelText: 'Item', isDense: true),
                        ),
                      ),
                      const SizedBox(width: 6),
                      Expanded(
                        child: TextField(
                          controller: item.qty,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(
                              labelText: 'Qty', isDense: true),
                        ),
                      ),
                      const SizedBox(width: 6),
                      Expanded(
                        child: TextField(
                          controller: item.rate,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(
                              labelText: 'Rate', isDense: true),
                        ),
                      ),
                      IconButton(
                        onPressed: _items.length == 1
                            ? null
                            : () => setState(() {
                                  _items.removeAt(index).name.dispose();
                                }),
                        icon: const Icon(Icons.remove_circle_outline, size: 18),
                      ),
                    ],
                  ),
                );
              }),
            ],
            if (_needsAmount) ...[
              TextField(
                controller: _amount,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(labelText: 'Amount'),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: _bank,
                decoration: const InputDecoration(
                    labelText: 'Bank / cash ledger',
                    helperText: 'Must exist in Tally'),
              ),
            ],
            const SizedBox(height: 12),
            TextField(
              controller: _narration,
              maxLines: 2,
              decoration: const InputDecoration(labelText: 'Narration'),
            ),
          ],
          const SizedBox(height: 16),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0xFFF1F5F9),
              borderRadius: BorderRadius.circular(10),
            ),
            child: const Text(
              'Entries are queued and imported into Tally by the connector on its next '
              'sync. Tally stays the source of truth — nothing is written directly.',
              style: TextStyle(fontSize: 11),
            ),
          ),
        ],
      ),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
          child: FilledButton(
            onPressed: _busy ? null : _submit,
            style: FilledButton.styleFrom(
                padding: const EdgeInsets.symmetric(vertical: 14)),
            child: _busy
                ? const SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(
                        strokeWidth: 2, color: Colors.white))
                : const Text('Queue for Tally'),
          ),
        ),
      ),
    );
  }
}
