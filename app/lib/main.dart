import 'package:flutter/material.dart';

import 'core/session.dart';
import 'screens/home_shell.dart';
import 'screens/login_screen.dart';

void main() {
  runApp(const OpenTallyApp());
}

const _seed = Color(0xFF0F766E);

class OpenTallyApp extends StatefulWidget {
  const OpenTallyApp({super.key});

  @override
  State<OpenTallyApp> createState() => _OpenTallyAppState();
}

class _OpenTallyAppState extends State<OpenTallyApp> {
  late final AppState _state = AppState();

  @override
  void initState() {
    super.initState();
    _state.init();
  }

  @override
  void dispose() {
    _state.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = ThemeData(
      useMaterial3: true,
      colorScheme: ColorScheme.fromSeed(seedColor: _seed),
      scaffoldBackgroundColor: const Color(0xFFF5F6F8),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: Colors.white,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: Colors.black.withOpacity(0.12)),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: Colors.black.withOpacity(0.12)),
        ),
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: Color(0xFFF5F6F8),
        surfaceTintColor: Colors.transparent,
        centerTitle: false,
        elevation: 0,
      ),
    );

    return AppScope(
      state: _state,
      child: MaterialApp(
        title: 'OpenTally',
        debugShowCheckedModeBanner: false,
        theme: theme,
        home: AnimatedBuilder(
          animation: _state,
          builder: (context, _) {
            if (_state.booting) {
              return const _SplashScreen();
            }
            return _state.isLoggedIn ? const HomeShell() : const LoginScreen();
          },
        ),
      ),
    );
  }
}

class _SplashScreen extends StatelessWidget {
  const _SplashScreen();

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 64,
              height: 64,
              decoration: BoxDecoration(
                color: _seed,
                borderRadius: BorderRadius.circular(18),
              ),
              child: const Center(
                child: Text('OT',
                    style: TextStyle(
                        color: Colors.white,
                        fontSize: 22,
                        fontWeight: FontWeight.w700)),
              ),
            ),
            const SizedBox(height: 16),
            const Text('OpenTally',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600)),
            const SizedBox(height: 20),
            const SizedBox(
              width: 20,
              height: 20,
              child: CircularProgressIndicator(strokeWidth: 2),
            ),
          ],
        ),
      ),
    );
  }
}
