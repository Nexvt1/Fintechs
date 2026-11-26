# Fistu — Conta Digital & Educação Financeira

Aplicação web (Flask + persistência JSON local) e versão estática/Android (Capacitor + `www/`) construída com foco nos princípios de design **C.R.A.P.** (Contraste, Repetição, Alinhamento e Proximidade).

## Executar o Servidor Web (Flask)

Requisitos: Python 3.10+.

```powershell
pip install -r requirements.txt
python app.py
```

O servidor inicia em `http://localhost:5050` utilizando `database.json` para persistência local (inicializado automaticamente com o usuário administrador padrão).

## Executar os Testes Automatizados

```powershell
# Backend (Python unittest)
python -m unittest discover -s tests -v

# Frontend & Auditoria C.R.A.P. (Node built-in test runner)
node --test tests/frontend_crap.test.mjs

# Todos os testes
npm test
```

## Gerar o APK Android (Capacitor)

Requisitos: Node.js, Android Studio, Android SDK e Java/JDK configurados.

```powershell
npm install
npx cap sync android
npm run android:build
```

O APK de debug é gerado em `android/app/build/outputs/apk/debug/app-debug.apk`.
