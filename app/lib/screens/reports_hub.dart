import 'package:flutter/material.dart';

import 'analysis_screen.dart';
import 'daybook_screen.dart';
import 'entries_screen.dart';
import 'gst_screen.dart';
import 'stock_screen.dart';
import 'visits_screen.dart';

class ReportsHub extends StatelessWidget {
  const ReportsHub({super.key});

  @override
  Widget build(BuildContext context) {
    final tiles = <_Tile>[
      _Tile('Sales analysis', 'Customer, item, group, month',
          Icons.insights_outlined, const Color(0xFF0F766E),
          (context) => const AnalysisScreen(kind: 'sales')),
      _Tile('Purchase analysis', 'What you buy and from whom',
          Icons.shopping_bag_outlined, const Color(0xFF7C3AED),
          (context) => const AnalysisScreen(kind: 'purchase')),
      _Tile('Stock', 'Value, low stock, dead stock',
          Icons.inventory_2_outlined, const Color(0xFF0369A1),
          (context) => const StockScreen()),
      _Tile('GST summary', 'Output vs input tax by month',
          Icons.receipt_long_outlined, const Color(0xFFB45309),
          (context) => const GstScreen()),
      _Tile('Daybook', 'Every voucher in the period',
          Icons.calendar_month_outlined, const Color(0xFFBE123C),
          (context) => const DaybookScreen()),
      _Tile('Entries sent', 'Vouchers queued for Tally',
          Icons.cloud_upload_outlined, const Color(0xFF15803D),
          (context) => const EntriesScreen()),
      _Tile('Sales visits', 'GPS check-in / check-out',
          Icons.place_outlined, const Color(0xFF4F46E5),
          (context) => const VisitsScreen()),
      _Tile('Inactive customers', 'Who stopped ordering',
          Icons.person_off_outlined, const Color(0xFF64748B),
          (context) => const AnalysisScreen(kind: 'sales', inactive: true)),
    ];

    return Scaffold(
      appBar: AppBar(title: const Text('Reports')),
      body: GridView.builder(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
        gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
          crossAxisCount: 2,
          mainAxisSpacing: 10,
          crossAxisSpacing: 10,
          childAspectRatio: 1.05,
        ),
        itemCount: tiles.length,
        itemBuilder: (context, index) {
          final tile = tiles[index];
          return Card(
            child: InkWell(
              borderRadius: BorderRadius.circular(14),
              onTap: () => Navigator.of(context)
                  .push(MaterialPageRoute(builder: tile.builder)),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Container(
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: tile.color.withOpacity(0.12),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Icon(tile.icon, size: 18, color: tile.color),
                    ),
                    const Spacer(),
                    Text(tile.title,
                        style: const TextStyle(
                            fontSize: 14, fontWeight: FontWeight.w600)),
                    const SizedBox(height: 2),
                    Text(tile.subtitle,
                        style: TextStyle(
                            fontSize: 10,
                            color: Theme.of(context)
                                .colorScheme
                                .onSurfaceVariant),
                        maxLines: 2),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}

class _Tile {
  _Tile(this.title, this.subtitle, this.icon, this.color, this.builder);
  final String title;
  final String subtitle;
  final IconData icon;
  final Color color;
  final WidgetBuilder builder;
}
