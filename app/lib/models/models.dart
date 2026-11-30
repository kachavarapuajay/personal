double _d(dynamic value) {
  if (value == null) return 0;
  if (value is num) return value.toDouble();
  return double.tryParse('$value') ?? 0;
}

int _i(dynamic value) {
  if (value == null) return 0;
  if (value is num) return value.toInt();
  return int.tryParse('$value') ?? 0;
}

List<dynamic> _l(dynamic value) => value is List ? value : const [];

Map<String, double> _map(dynamic value) {
  if (value is! Map) return {};
  return value.map((k, v) => MapEntry('$k', _d(v)));
}

class NamedAmount {
  NamedAmount({required this.label, required this.amount, this.qty = 0});
  final String label;
  final double amount;
  final double qty;

  factory NamedAmount.fromJson(Map<String, dynamic> json) => NamedAmount(
        label: (json['party'] ?? json['item'] ?? json['key'] ?? '') as String,
        amount: _d(json['amount']),
        qty: _d(json['qty']),
      );
}

class TrendPoint {
  TrendPoint({required this.month, required this.sales, required this.purchase});
  final String month;
  final double sales;
  final double purchase;

  factory TrendPoint.fromJson(Map<String, dynamic> json) => TrendPoint(
        month: json['month'] as String? ?? '',
        sales: _d(json['sales']),
        purchase: _d(json['purchase']),
      );
}

class Dashboard {
  Dashboard({
    required this.sales,
    required this.purchase,
    required this.receipts,
    required this.payments,
    required this.orders,
    required this.receivable,
    required this.receivableOverdue,
    required this.payable,
    required this.payableOverdue,
    required this.cashBank,
    required this.invoiceCount,
    required this.orderCount,
    required this.trend,
    required this.topCustomers,
    required this.topItems,
  });

  final double sales;
  final double purchase;
  final double receipts;
  final double payments;
  final double orders;
  final double receivable;
  final double receivableOverdue;
  final double payable;
  final double payableOverdue;
  final double cashBank;
  final int invoiceCount;
  final int orderCount;
  final List<TrendPoint> trend;
  final List<NamedAmount> topCustomers;
  final List<NamedAmount> topItems;

  factory Dashboard.fromJson(Map<String, dynamic> json) {
    final counts = (json['counts'] as Map?) ?? const {};
    return Dashboard(
      sales: _d(json['sales']),
      purchase: _d(json['purchase']),
      receipts: _d(json['receipts']),
      payments: _d(json['payments']),
      orders: _d(json['orders']),
      receivable: _d(json['receivable']),
      receivableOverdue: _d(json['receivable_overdue']),
      payable: _d(json['payable']),
      payableOverdue: _d(json['payable_overdue']),
      cashBank: _d(json['cash_bank']),
      invoiceCount: _i(counts['sales_invoices']),
      orderCount: _i(counts['orders']),
      trend: _l(json['trend'])
          .map((e) => TrendPoint.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
      topCustomers: _l(json['top_customers'])
          .map((e) => NamedAmount.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
      topItems: _l(json['top_items'])
          .map((e) => NamedAmount.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
    );
  }
}

class Bill {
  Bill({required this.name, required this.date, required this.amount, required this.days});
  final String name;
  final String date;
  final double amount;
  final int days;

  factory Bill.fromJson(Map<String, dynamic> json) => Bill(
        name: json['bill'] as String? ?? '',
        date: json['date'] as String? ?? '',
        amount: _d(json['amount']),
        days: _i(json['days']),
      );
}

class PartyOutstanding {
  PartyOutstanding({
    required this.party,
    required this.amount,
    required this.overdue,
    required this.oldestDays,
    required this.buckets,
    required this.bills,
    this.phone,
    this.email,
  });

  final String party;
  final double amount;
  final double overdue;
  final int oldestDays;
  final Map<String, double> buckets;
  final List<Bill> bills;
  final String? phone;
  final String? email;

  factory PartyOutstanding.fromJson(Map<String, dynamic> json) => PartyOutstanding(
        party: json['party'] as String? ?? '',
        amount: _d(json['amount']),
        overdue: _d(json['overdue']),
        oldestDays: _i(json['oldest_days']),
        buckets: _map(json['buckets']),
        bills: _l(json['bills'])
            .map((e) => Bill.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        phone: json['phone'] as String?,
        email: json['email'] as String?,
      );
}

class OutstandingReport {
  OutstandingReport({
    required this.side,
    required this.total,
    required this.overdue,
    required this.buckets,
    required this.parties,
  });

  final String side;
  final double total;
  final double overdue;
  final Map<String, double> buckets;
  final List<PartyOutstanding> parties;

  factory OutstandingReport.fromJson(Map<String, dynamic> json) => OutstandingReport(
        side: json['side'] as String? ?? 'receivable',
        total: _d(json['total']),
        overdue: _d(json['overdue']),
        buckets: _map(json['buckets']),
        parties: _l(json['parties'])
            .map((e) => PartyOutstanding.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
      );
}

class Party {
  Party({
    required this.name,
    required this.balance,
    this.group,
    this.phone,
    this.email,
    this.gstin,
    this.state,
  });

  final String name;
  final double balance;
  final String? group;
  final String? phone;
  final String? email;
  final String? gstin;
  final String? state;

  factory Party.fromJson(Map<String, dynamic> json) => Party(
        name: json['name'] as String? ?? '',
        balance: _d(json['balance']),
        group: json['group'] as String?,
        phone: json['phone'] as String?,
        email: json['email'] as String?,
        gstin: json['gstin'] as String?,
        state: json['state'] as String?,
      );
}

class StockRow {
  StockRow({
    required this.item,
    required this.qty,
    required this.value,
    required this.lowStock,
    this.group,
    this.uom,
    this.hsn,
    this.reorderLevel,
  });

  final String item;
  final double qty;
  final double value;
  final bool lowStock;
  final String? group;
  final String? uom;
  final String? hsn;
  final double? reorderLevel;

  factory StockRow.fromJson(Map<String, dynamic> json) => StockRow(
        item: json['item'] as String? ?? '',
        qty: _d(json['qty']),
        value: _d(json['value']),
        lowStock: json['low_stock'] == true,
        group: json['group'] as String?,
        uom: json['uom'] as String?,
        hsn: json['hsn'] as String?,
        reorderLevel: json['reorder_level'] == null ? null : _d(json['reorder_level']),
      );
}

class StockSummary {
  StockSummary({
    required this.totalValue,
    required this.count,
    required this.lowStockCount,
    required this.items,
  });

  final double totalValue;
  final int count;
  final int lowStockCount;
  final List<StockRow> items;

  factory StockSummary.fromJson(Map<String, dynamic> json) => StockSummary(
        totalValue: _d(json['total_value']),
        count: _i(json['count']),
        lowStockCount: _i(json['low_stock_count']),
        items: _l(json['items'])
            .map((e) => StockRow.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
      );
}

class MovementReport {
  MovementReport({
    required this.windowDays,
    required this.fastMoving,
    required this.deadStock,
    required this.deadValue,
  });

  final int windowDays;
  final List<StockRow> fastMoving;
  final List<StockRow> deadStock;
  final double deadValue;

  factory MovementReport.fromJson(Map<String, dynamic> json) => MovementReport(
        windowDays: _i(json['window_days']),
        deadValue: _d(json['dead_stock_value']),
        fastMoving: _l(json['fast_moving'])
            .map((e) => StockRow.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        deadStock: _l(json['dead_stock'])
            .map((e) => StockRow.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
      );
}

class AnalysisRow {
  AnalysisRow({
    required this.key,
    required this.amount,
    required this.qty,
    required this.count,
    required this.share,
  });

  final String key;
  final double amount;
  final double qty;
  final int count;
  final double share;

  factory AnalysisRow.fromJson(Map<String, dynamic> json) => AnalysisRow(
        key: json['key'] as String? ?? '',
        amount: _d(json['amount']),
        qty: _d(json['qty']),
        count: _i(json['count']),
        share: _d(json['share']),
      );
}

class AnalysisReport {
  AnalysisReport({
    required this.kind,
    required this.groupBy,
    required this.total,
    required this.rows,
  });

  final String kind;
  final String groupBy;
  final double total;
  final List<AnalysisRow> rows;

  factory AnalysisReport.fromJson(Map<String, dynamic> json) => AnalysisReport(
        kind: json['kind'] as String? ?? 'sales',
        groupBy: json['group_by'] as String? ?? 'customer',
        total: _d(json['total']),
        rows: _l(json['rows'])
            .map((e) => AnalysisRow.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
      );
}

class GstMonth {
  GstMonth({
    required this.month,
    required this.invoices,
    required this.outputTaxable,
    required this.outputTax,
    required this.inputTax,
    required this.netPayable,
    required this.b2bTaxable,
    required this.b2cTaxable,
  });

  final String month;
  final int invoices;
  final double outputTaxable;
  final double outputTax;
  final double inputTax;
  final double netPayable;
  final double b2bTaxable;
  final double b2cTaxable;

  factory GstMonth.fromJson(Map<String, dynamic> json) => GstMonth(
        month: json['month'] as String? ?? '',
        invoices: _i(json['invoices']),
        outputTaxable: _d(json['output_taxable']),
        outputTax: _d(json['output_tax_total']),
        inputTax: _d(json['input_tax_total']),
        netPayable: _d(json['net_payable']),
        b2bTaxable: _d(json['b2b_taxable']),
        b2cTaxable: _d(json['b2c_taxable']),
      );
}

class GstReport {
  GstReport({required this.months, required this.note});
  final List<GstMonth> months;
  final String note;

  factory GstReport.fromJson(Map<String, dynamic> json) => GstReport(
        note: json['note'] as String? ?? '',
        months: _l(json['months'])
            .map((e) => GstMonth.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
      );
}

class VoucherBrief {
  VoucherBrief({
    required this.id,
    required this.date,
    required this.voucherType,
    required this.amount,
    this.number,
    this.party,
    this.narration,
  });

  final int id;
  final String date;
  final String voucherType;
  final double amount;
  final String? number;
  final String? party;
  final String? narration;

  factory VoucherBrief.fromJson(Map<String, dynamic> json) => VoucherBrief(
        id: _i(json['id']),
        date: json['date'] as String? ?? '',
        voucherType: json['voucher_type'] as String? ?? '',
        amount: _d(json['amount']),
        number: json['number'] as String?,
        party: json['party'] as String?,
        narration: json['narration'] as String?,
      );
}

class VoucherDetail extends VoucherBrief {
  VoucherDetail({
    required super.id,
    required super.date,
    required super.voucherType,
    required super.amount,
    super.number,
    super.party,
    super.narration,
    required this.lines,
    required this.items,
    required this.bills,
  });

  final List<VoucherLineItem> lines;
  final List<VoucherItemLine> items;
  final List<Bill> bills;

  factory VoucherDetail.fromJson(Map<String, dynamic> json) => VoucherDetail(
        id: _i(json['id']),
        date: json['date'] as String? ?? '',
        voucherType: json['voucher_type'] as String? ?? '',
        amount: _d(json['amount']),
        number: json['number'] as String?,
        party: json['party'] as String?,
        narration: json['narration'] as String?,
        lines: _l(json['lines'])
            .map((e) => VoucherLineItem.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        items: _l(json['items'])
            .map((e) => VoucherItemLine.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        bills: _l(json['bills'])
            .map((e) => Bill.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
      );
}

class VoucherLineItem {
  VoucherLineItem({required this.ledger, required this.amount, required this.isDebit});
  final String ledger;
  final double amount;
  final bool isDebit;

  factory VoucherLineItem.fromJson(Map<String, dynamic> json) => VoucherLineItem(
        ledger: json['ledger'] as String? ?? '',
        amount: _d(json['amount']),
        isDebit: json['is_debit'] == true,
      );
}

class VoucherItemLine {
  VoucherItemLine({
    required this.item,
    required this.qty,
    required this.rate,
    required this.amount,
    this.uom,
    this.hsn,
  });

  final String item;
  final double qty;
  final double rate;
  final double amount;
  final String? uom;
  final String? hsn;

  factory VoucherItemLine.fromJson(Map<String, dynamic> json) => VoucherItemLine(
        item: json['item'] as String? ?? '',
        qty: _d(json['qty']),
        rate: _d(json['rate']),
        amount: _d(json['amount']),
        uom: json['uom'] as String?,
        hsn: json['hsn'] as String?,
      );
}

class DaybookReport {
  DaybookReport({required this.count, required this.vouchers});
  final int count;
  final List<VoucherBrief> vouchers;

  factory DaybookReport.fromJson(Map<String, dynamic> json) => DaybookReport(
        count: _i(json['count']),
        vouchers: _l(json['vouchers'])
            .map((e) => VoucherBrief.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
      );
}

class LedgerTxn {
  LedgerTxn({
    required this.date,
    required this.voucherType,
    required this.debit,
    required this.credit,
    required this.balance,
    this.number,
  });

  final String date;
  final String voucherType;
  final double debit;
  final double credit;
  final double balance;
  final String? number;

  factory LedgerTxn.fromJson(Map<String, dynamic> json) => LedgerTxn(
        date: json['date'] as String? ?? '',
        voucherType: json['voucher_type'] as String? ?? '',
        debit: _d(json['debit']),
        credit: _d(json['credit']),
        balance: _d(json['balance']),
        number: json['number'] as String?,
      );
}

class LedgerReport {
  LedgerReport({
    required this.ledger,
    required this.opening,
    required this.closing,
    required this.debitTotal,
    required this.creditTotal,
    required this.transactions,
  });

  final String ledger;
  final double opening;
  final double closing;
  final double debitTotal;
  final double creditTotal;
  final List<LedgerTxn> transactions;

  factory LedgerReport.fromJson(Map<String, dynamic> json) => LedgerReport(
        ledger: json['ledger'] as String? ?? '',
        opening: _d(json['opening']),
        closing: _d(json['closing']),
        debitTotal: _d(json['debit_total']),
        creditTotal: _d(json['credit_total']),
        transactions: _l(json['transactions'])
            .map((e) => LedgerTxn.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
      );
}

class PartyProfile {
  PartyProfile({
    required this.party,
    required this.balance,
    required this.sales12m,
    required this.invoices12m,
    required this.topItems,
    required this.recent,
    required this.visits,
    required this.followUps,
    this.group,
    this.phone,
    this.email,
    this.gstin,
    this.lastSaleDate,
    this.daysSinceLastSale,
    this.avgPaymentDays,
    this.ageing,
  });

  final String party;
  final double balance;
  final double sales12m;
  final int invoices12m;
  final List<NamedAmount> topItems;
  final List<VoucherBrief> recent;
  final List<VisitRecord> visits;
  final List<Map<String, dynamic>> followUps;
  final String? group;
  final String? phone;
  final String? email;
  final String? gstin;
  final String? lastSaleDate;
  final int? daysSinceLastSale;
  final int? avgPaymentDays;
  final PartyOutstanding? ageing;

  factory PartyProfile.fromJson(Map<String, dynamic> json) => PartyProfile(
        party: json['party'] as String? ?? '',
        balance: _d(json['balance']),
        sales12m: _d(json['sales_12m']),
        invoices12m: _i(json['invoices_12m']),
        group: json['group'] as String?,
        phone: json['phone'] as String?,
        email: json['email'] as String?,
        gstin: json['gstin'] as String?,
        lastSaleDate: json['last_sale_date'] as String?,
        daysSinceLastSale: json['days_since_last_sale'] == null
            ? null
            : _i(json['days_since_last_sale']),
        avgPaymentDays:
            json['avg_payment_days'] == null ? null : _i(json['avg_payment_days']),
        ageing: json['ageing'] == null
            ? null
            : PartyOutstanding.fromJson(
                Map<String, dynamic>.from(json['ageing'] as Map)),
        topItems: _l(json['top_items'])
            .map((e) => NamedAmount.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        recent: _l(json['recent_vouchers'])
            .map((e) => VoucherBrief.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        visits: _l(json['visits'])
            .map((e) => VisitRecord.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        followUps: _l(json['follow_ups'])
            .map((e) => Map<String, dynamic>.from(e as Map))
            .toList(),
      );
}

class VisitRecord {
  VisitRecord({
    required this.id,
    required this.party,
    required this.checkInAt,
    this.checkOutAt,
    this.minutes,
    this.notes,
  });

  final int id;
  final String party;
  final String checkInAt;
  final String? checkOutAt;
  final int? minutes;
  final String? notes;

  factory VisitRecord.fromJson(Map<String, dynamic> json) => VisitRecord(
        id: _i(json['id']),
        party: json['party'] as String? ?? '',
        checkInAt: (json['check_in_at'] ?? json['check_in'] ?? '') as String,
        checkOutAt: (json['check_out_at'] ?? json['check_out']) as String?,
        minutes: json['minutes'] == null ? null : _i(json['minutes']),
        notes: json['notes'] as String?,
      );
}

class EntryRecord {
  EntryRecord({
    required this.id,
    required this.kind,
    required this.status,
    required this.createdAt,
    this.error,
    this.voucherNumber,
  });

  final int id;
  final String kind;
  final String status;
  final String createdAt;
  final String? error;
  final String? voucherNumber;

  factory EntryRecord.fromJson(Map<String, dynamic> json) => EntryRecord(
        id: _i(json['id']),
        kind: json['kind'] as String? ?? '',
        status: json['status'] as String? ?? '',
        createdAt: json['created_at'] as String? ?? '',
        error: json['error'] as String?,
        voucherNumber: json['tally_voucher_number'] as String?,
      );
}
