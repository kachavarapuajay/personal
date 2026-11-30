import 'package:flutter_test/flutter_test.dart';
import 'package:opentally/core/offline.dart';

void main() {
  test('cache round-trips and ignores query order', () async {
    final cache = ResponseCache(MemoryStore());
    await cache.write('/p', {'a': 1, 'b': 2}, {'v': 'first'});
    expect((await cache.read('/p', {'b': 2, 'a': 1}))!.body['v'], 'first');
    expect(await cache.read('/p', {'a': 1}), isNull);
  });

  test('a corrupt cache entry is a miss', () async {
    final store = MemoryStore();
    await store.write(ResponseCache.keyFor('/x', null), 'not json');
    expect(await ResponseCache(store).read('/x', null), isNull);
  });

  test('queue survives a reload and keeps client ids', () async {
    final store = MemoryStore();
    final entry = await OfflineQueue(store).add('sales_order', {'party': 'Acme'});
    final items = await OfflineQueue(store).all();
    expect(items.single.clientId, entry.clientId);
  });

  test('failed entries are kept but not retried', () async {
    final queue = OfflineQueue(MemoryStore());
    final entry = await queue.add('receipt', {'amount': 1});
    await queue.markFailed(entry.clientId, 'Ledger does not exist');
    expect((await queue.all()).single.error, 'Ledger does not exist');
    expect(await queue.pending, isEmpty);
  });

  test('client ids are unique', () {
    expect(List.generate(200, (_) => newClientId()).toSet().length, 200);
  });
}
