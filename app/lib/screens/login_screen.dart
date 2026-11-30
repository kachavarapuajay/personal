import 'package:flutter/material.dart';

import '../core/api.dart';
import '../core/discovery.dart';
import '../core/session.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _urlController = TextEditingController(text: 'http://192.168.1.10:9100');
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _pinController = TextEditingController();

  bool _lan = false;
  bool _finding = false;
  bool _searched = false;
  List<DiscoveredConnector> _found = const [];
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _urlController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    _pinController.dispose();
    super.dispose();
  }

  Future<void> _findConnector() async {
    setState(() {
      _finding = true;
      _searched = false;
      _found = const [];
    });
    final devices = await discoverConnectors();
    if (!mounted) return;
    setState(() {
      _finding = false;
      _searched = true;
      _found = devices;
      if (devices.length == 1) _urlController.text = devices.first.url;
    });
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await AppScope.of(context).login(
        url: _urlController.text,
        appMode: _lan ? AppMode.lan : AppMode.cloud,
        email: _emailController.text.trim(),
        password: _passwordController.text,
        pin: _pinController.text.trim(),
      );
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } catch (e) {
      setState(() => _error = 'Could not connect. Check the URL and Wi-Fi.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Container(
                      width: 56,
                      height: 56,
                      decoration: BoxDecoration(
                        color: scheme.primary,
                        borderRadius: BorderRadius.circular(16),
                      ),
                      child: const Center(
                        child: Text('OT',
                            style: TextStyle(
                                color: Colors.white,
                                fontWeight: FontWeight.w700,
                                fontSize: 18)),
                      ),
                    ),
                    const SizedBox(height: 20),
                    const Text('OpenTally',
                        style: TextStyle(
                            fontSize: 24, fontWeight: FontWeight.w700)),
                    const SizedBox(height: 4),
                    Text('Your Tally Prime books, on your phone.',
                        style: TextStyle(color: scheme.onSurfaceVariant)),
                    const SizedBox(height: 24),
                    SegmentedButton<bool>(
                      segments: const [
                        ButtonSegment(
                            value: false,
                            label: Text('Server'),
                            icon: Icon(Icons.cloud_outlined, size: 16)),
                        ButtonSegment(
                            value: true,
                            label: Text('Office LAN'),
                            icon: Icon(Icons.wifi, size: 16)),
                      ],
                      selected: {_lan},
                      onSelectionChanged: (value) =>
                          setState(() => _lan = value.first),
                    ),
                    const SizedBox(height: 20),
                    TextFormField(
                      controller: _urlController,
                      keyboardType: TextInputType.url,
                      decoration: InputDecoration(
                        labelText: _lan ? 'Connector address' : 'Server address',
                        hintText: _lan
                            ? 'http://192.168.1.10:9100'
                            : 'https://tally.example.com',
                      ),
                      validator: (v) =>
                          (v == null || v.trim().isEmpty) ? 'Required' : null,
                    ),
                    if (_lan) ...[
                      const SizedBox(height: 6),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: TextButton.icon(
                          onPressed: _finding ? null : _findConnector,
                          icon: _finding
                              ? const SizedBox(
                                  width: 14,
                                  height: 14,
                                  child: CircularProgressIndicator(strokeWidth: 2))
                              : const Icon(Icons.wifi_find, size: 18),
                          label: Text(_finding
                              ? 'Looking for OpenTally on this Wi-Fi…'
                              : 'Find my PC'),
                        ),
                      ),
                      if (_found.isNotEmpty)
                        Card(
                          margin: EdgeInsets.zero,
                          child: Column(
                            children: [
                              for (final device in _found)
                                ListTile(
                                  dense: true,
                                  leading: const Icon(Icons.computer, size: 20),
                                  title: Text(device.name),
                                  subtitle: Text(device.company.isEmpty
                                      ? device.url
                                      : '${device.company} · ${device.url}'),
                                  onTap: () => setState(() {
                                    _urlController.text = device.url;
                                    _found = const [];
                                  }),
                                ),
                            ],
                          ),
                        ),
                      if (_searched && _found.isEmpty)
                        const Padding(
                          padding: EdgeInsets.only(bottom: 4),
                          child: Text(
                            'No connector answered. Check the tray icon on the office PC and '
                            'that both are on the same Wi-Fi, or type the address.',
                            style: TextStyle(fontSize: 11, color: Color(0xFFB45309)),
                          ),
                        ),
                    ],
                    const SizedBox(height: 12),
                    if (_lan)
                      TextFormField(
                        controller: _pinController,
                        obscureText: true,
                        keyboardType: TextInputType.number,
                        decoration:
                            const InputDecoration(labelText: 'LAN PIN'),
                        validator: (v) => (v == null || v.trim().isEmpty)
                            ? 'Enter the PIN shown in the connector'
                            : null,
                      )
                    else ...[
                      TextFormField(
                        controller: _emailController,
                        keyboardType: TextInputType.emailAddress,
                        decoration: const InputDecoration(labelText: 'Email'),
                        validator: (v) => (v == null || !v.contains('@'))
                            ? 'Enter your email'
                            : null,
                      ),
                      const SizedBox(height: 12),
                      TextFormField(
                        controller: _passwordController,
                        obscureText: true,
                        decoration: const InputDecoration(labelText: 'Password'),
                        validator: (v) => (v == null || v.isEmpty)
                            ? 'Enter your password'
                            : null,
                      ),
                    ],
                    if (_error != null) ...[
                      const SizedBox(height: 14),
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: scheme.errorContainer,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Text(_error!,
                            style: TextStyle(
                                color: scheme.onErrorContainer, fontSize: 12)),
                      ),
                    ],
                    const SizedBox(height: 20),
                    FilledButton(
                      onPressed: _busy ? null : _submit,
                      style: FilledButton.styleFrom(
                          padding: const EdgeInsets.symmetric(vertical: 14)),
                      child: _busy
                          ? const SizedBox(
                              width: 18,
                              height: 18,
                              child: CircularProgressIndicator(
                                  strokeWidth: 2, color: Colors.white))
                          : const Text('Connect'),
                    ),
                    const SizedBox(height: 16),
                    Text(
                      _lan
                          ? 'LAN mode talks to the OpenTally connector on the PC running Tally. '
                              'No internet needed.'
                          : 'Server mode uses your self-hosted OpenTally backend, so it works '
                              'from anywhere even when Tally is off.',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                          fontSize: 11, color: scheme.onSurfaceVariant),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
