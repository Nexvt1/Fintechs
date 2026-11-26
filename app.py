import json
import math
import os
from datetime import datetime, timedelta

from dotenv import load_dotenv
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import json_db


def _parse_finite_float(raw_value):
    """Converte um valor para float finito; levanta ValueError para NaN/Inf/inválido."""
    value = float(raw_value)
    if not math.isfinite(value):
        raise ValueError('Valor numérico não finito')
    return value

# Carrega as variáveis do arquivo .env ou env no diretório do projeto (opcional)
basedir = os.path.dirname(os.path.abspath(__file__))
for arquivo in [os.path.join(basedir, '.env'), os.path.join(basedir, 'env'), '.env', 'env']:
    if os.path.isfile(arquivo):
        load_dotenv(arquivo, override=True)

app = Flask(__name__)

# --- CONFIGURAÇÃO DA CHAVE SECRETA E SESSÃO PERMANENTE ---
app.secret_key = os.getenv('SECRET_KEY') or os.getenv('FLASK_SECRET_KEY') or 'chave_padrao_fistu_json'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Desativar cache do navegador durante o desenvolvimento
@app.after_request
def add_header(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    return response

# --- INICIALIZAÇÃO DO BANCO DE DADOS JSON (database.json) ---
def init_db():
    json_db.init_json_db()

init_db()

# --- ROTAS DE INTERFACE (WEB) ---

@app.route('/')
def root():
    if 'usuario_email' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('home'))

@app.route('/home')
def home():
    if 'usuario_email' not in session:
        return redirect(url_for('login'))

    usuario_db = json_db.get_user_by_id(session.get('user_id'))
    if not usuario_db:
        usuario_db = json_db.get_user_by_email(session.get('usuario_email'))

    if not usuario_db:
        session.clear()
        return redirect(url_for('login'))

    session['user_id'] = usuario_db['id']
    session['usuario_nome'] = usuario_db['nome']
    session['usuario_tipo'] = usuario_db['tipo'] or 'usuario'

    return render_template('home.html', usuario=usuario_db)

@app.route('/api/usuario/personalizacao', methods=['POST'])
def api_usuario_personalizacao():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'erro': 'Não autorizado'}), 401

    dados = request.get_json() or {}
    nome = dados.get('nome')
    tema = dados.get('tema')
    foto_perfil = dados.get('foto_perfil')
    notificar_status = dados.get('notificar_status')
    modo_anonimo = dados.get('modo_anonimo')

    try:
        updates = {}
        if nome is not None and str(nome).strip():
            updates['nome'] = str(nome).strip()
            session['usuario_nome'] = str(nome).strip()
        if tema is not None:
            updates['tema'] = str(tema)
        if foto_perfil is not None:
            updates['foto_perfil'] = str(foto_perfil)
        if notificar_status is not None:
            updates['notificar_status'] = bool(notificar_status)
        if modo_anonimo is not None:
            updates['modo_anonimo_padrao'] = bool(modo_anonimo)

        if updates:
            updated = json_db.update_user(user_id, updates)
            if not updated:
                return jsonify({'erro': 'Usuário não encontrado.'}), 404

        return jsonify({'sucesso': True, 'mensagem': 'Personalizações salvas com sucesso!'})
    except Exception as e:
        return jsonify({'erro': f'Erro ao salvar: {str(e)}'}), 500

# --- ROTAS DE ACESSO ADMINISTRATIVO ---
@app.route('/admin')
@app.route('/admin/dashboard')
def admin_dashboard():
    if 'usuario_email' not in session:
        return redirect(url_for('admin_login'))
    if session.get('usuario_tipo') != 'admin':
        flash('Acesso restrito a administradores credenciados.')
        return redirect(url_for('home'))

    usuarios = json_db.list_users()
    total_usuarios = len(usuarios)
    total_saldo = sum([float(u['saldo'] or 0) for u in usuarios])
    total_investimentos = sum([float(u['investimentos'] or 0) for u in usuarios])

    admin_info = {
        'nome': session.get('usuario_nome', 'Administrador'),
        'email': session.get('usuario_email', 'admin@fistu.com'),
        'total_usuarios': total_usuarios,
        'total_saldo': total_saldo,
        'total_investimentos': total_investimentos
    }

    return render_template('admin_dashboard.html', admin=admin_info, usuarios=usuarios)

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'GET':
        if 'usuario_email' in session and session.get('usuario_tipo') == 'admin':
            return redirect(url_for('admin_dashboard'))
        return render_template('admin_login.html')

    data = request.get_json(silent=True) or request.form
    login_val = (data.get('email') or data.get('login') or '').strip()
    senha = data.get('senha') or ''

    if not login_val or not senha:
        if request.is_json:
            return jsonify({'erro': 'E-mail/usuário e senha são obrigatórios.'}), 400
        flash('E-mail/usuário e senha são obrigatórios.')
        return redirect(url_for('admin_login'))

    usuario = json_db.get_user_by_login(login_val)

    if usuario and usuario['senha_hash'] and (check_password_hash(usuario['senha_hash'], senha) or usuario['senha_hash'] == senha):
        if usuario['tipo'] != 'admin':
            if request.is_json:
                return jsonify({'erro': 'Esta conta não possui privilégios de Administrador.'}), 403
            flash('Esta conta não possui privilégios de Administrador.')
            return redirect(url_for('admin_login'))

        session.permanent = True
        session['user_id'] = usuario['id']
        session['usuario_email'] = usuario['email']
        session['usuario_nome'] = usuario['nome']
        session['usuario_tipo'] = 'admin'

        if request.is_json:
            return jsonify({
                'mensagem': 'Acesso administrativo autorizado!',
                'redirect': url_for('admin_dashboard'),
                'user': {
                    'id': usuario['id'],
                    'nome': usuario['nome'],
                    'email': usuario['email'],
                    'tipo': 'admin'
                }
            }), 200

        flash('Acesso administrativo autorizado!')
        return redirect(url_for('admin_dashboard'))
    else:
        if request.is_json:
            return jsonify({'erro': 'Credenciais de administrador incorretas.'}), 401
        flash('Credenciais de administrador incorretas.')
        return redirect(url_for('admin_login'))

# --- APIS ADMINISTRATIVAS ---
@app.route('/api/admin/usuario/<int:uid>/tipo', methods=['POST'])
def api_admin_alterar_tipo(uid):
    if session.get('usuario_tipo') != 'admin':
        return jsonify({'erro': 'Não autorizado.'}), 403
    data = request.get_json(silent=True) or request.form
    novo_tipo = data.get('tipo', 'usuario')
    if novo_tipo not in ['admin', 'usuario']:
        return jsonify({'erro': 'Tipo inválido.'}), 400
    updated = json_db.update_user(uid, {'tipo': novo_tipo})
    if not updated:
        return jsonify({'erro': 'Usuário não encontrado.'}), 404
    return jsonify({'sucesso': True, 'mensagem': f'Tipo de usuário alterado para {novo_tipo}!'})

@app.route('/api/admin/usuario/<int:uid>/saldo', methods=['POST'])
def api_admin_alterar_saldo(uid):
    if session.get('usuario_tipo') != 'admin':
        return jsonify({'erro': 'Não autorizado.'}), 403
    data = request.get_json(silent=True) or request.form
    try:
        saldo = _parse_finite_float(data.get('saldo', 0))
        investimentos = _parse_finite_float(data.get('investimentos', 0))
    except (ValueError, TypeError):
        return jsonify({'erro': 'Valores numéricos inválidos.'}), 400
    if saldo < 0 or investimentos < 0:
        return jsonify({'erro': 'Saldos não podem ser negativos.'}), 400

    updated = json_db.update_user(uid, {'saldo': saldo, 'investimentos': investimentos})
    if not updated:
        return jsonify({'erro': 'Usuário não encontrado.'}), 404
    return jsonify({'sucesso': True, 'mensagem': 'Saldos atualizados com sucesso!'})

# --- APIS FINANCEIRAS DO USUÁRIO (SALDO E INVESTIMENTOS) ---
@app.route('/api/usuario/investir', methods=['POST'])
def api_usuario_investir():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'erro': 'Usuário não autenticado.'}), 401

    data = request.get_json(silent=True) or request.form
    try:
        valor = _parse_finite_float(data.get('valor', 0))
    except (ValueError, TypeError):
        return jsonify({'erro': 'Valor inválido.'}), 400

    produto = data.get('produto', 'Super Caixinha CDI')

    if valor <= 0:
        return jsonify({'erro': 'O valor deve ser maior que zero.'}), 400

    usuario = json_db.get_user_by_id(user_id)
    if not usuario:
        return jsonify({'erro': 'Usuário não encontrado.'}), 404

    saldo_atual = float(usuario['saldo'] or 0)
    if saldo_atual < valor:
        return jsonify({'erro': f'Saldo insuficiente. Seu saldo é R$ {saldo_atual:.2f}'}), 400

    novo_saldo = saldo_atual - valor
    novos_investimentos = float(usuario['investimentos'] or 0) + valor

    json_db.update_user(user_id, {'saldo': novo_saldo, 'investimentos': novos_investimentos})

    return jsonify({
        'sucesso': True,
        'mensagem': f'Aporte de R$ {valor:.2f} realizado com sucesso em {produto}!',
        'saldo': novo_saldo,
        'investimentos': novos_investimentos
    }), 200

@app.route('/api/usuario/resgatar', methods=['POST'])
def api_usuario_resgatar():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'erro': 'Usuário não autenticado.'}), 401

    data = request.get_json(silent=True) or request.form
    try:
        valor = _parse_finite_float(data.get('valor', 0))
    except (ValueError, TypeError):
        return jsonify({'erro': 'Valor inválido.'}), 400

    if valor <= 0:
        return jsonify({'erro': 'O valor deve ser maior que zero.'}), 400

    usuario = json_db.get_user_by_id(user_id)
    if not usuario:
        return jsonify({'erro': 'Usuário não encontrado.'}), 404

    inv_atual = float(usuario['investimentos'] or 0)
    if inv_atual < valor:
        return jsonify({'erro': f'Saldo em investimentos insuficiente. Total investido: R$ {inv_atual:.2f}'}), 400

    novos_investimentos = inv_atual - valor
    novo_saldo = float(usuario['saldo'] or 0) + valor

    json_db.update_user(user_id, {'saldo': novo_saldo, 'investimentos': novos_investimentos})

    return jsonify({
        'sucesso': True,
        'mensagem': f'Resgate de R$ {valor:.2f} efetuado para o seu saldo!',
        'saldo': novo_saldo,
        'investimentos': novos_investimentos
    }), 200

@app.route('/api/usuario/deposito', methods=['POST'])
def api_usuario_deposito():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'erro': 'Usuário não autenticado.'}), 401

    data = request.get_json(silent=True) or request.form
    try:
        valor = _parse_finite_float(data.get('valor', 0))
    except (ValueError, TypeError):
        return jsonify({'erro': 'Valor inválido.'}), 400

    if valor <= 0:
        return jsonify({'erro': 'O valor de depósito deve ser maior que zero.'}), 400

    usuario = json_db.get_user_by_id(user_id)
    if not usuario:
        return jsonify({'erro': 'Usuário não encontrado.'}), 404

    novo_saldo = float(usuario['saldo'] or 0) + valor
    json_db.update_user(user_id, {'saldo': novo_saldo})

    return jsonify({
        'sucesso': True,
        'mensagem': f'Depósito de R$ {valor:.2f} creditado com sucesso!',
        'saldo': novo_saldo
    }), 200

@app.route('/api/usuario/pix', methods=['POST'])
def api_usuario_pix():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'erro': 'Usuário não autenticado.'}), 401

    data = request.get_json(silent=True) or request.form
    chave = (data.get('chave') or '').strip()
    try:
        valor = _parse_finite_float(data.get('valor', 0))
    except (ValueError, TypeError):
        return jsonify({'erro': 'Valor inválido.'}), 400

    if not chave:
        return jsonify({'erro': 'Chave Pix é obrigatória.'}), 400
    if valor <= 0:
        return jsonify({'erro': 'O valor deve ser maior que zero.'}), 400

    usuario = json_db.get_user_by_id(user_id)
    if not usuario:
        return jsonify({'erro': 'Usuário não encontrado.'}), 404

    saldo_atual = float(usuario['saldo'] or 0)
    if saldo_atual < valor:
        return jsonify({'erro': f'Saldo insuficiente para realizar este Pix. Saldo atual: R$ {saldo_atual:.2f}'}), 400

    novo_saldo = saldo_atual - valor
    json_db.update_user(user_id, {'saldo': novo_saldo})

    return jsonify({
        'sucesso': True,
        'mensagem': f'Pix de R$ {valor:.2f} enviado com sucesso para {chave}!',
        'saldo': novo_saldo
    }), 200

@app.route('/api/usuario/educacao/concluir', methods=['POST'])
def api_usuario_educacao_concluir():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'erro': 'Usuário não autenticado.'}), 401

    data = request.get_json(silent=True) or request.form
    stage = data.get('stage', 1)
    level = data.get('level', 'Iniciante')
    level_index = int(data.get('levelIndex', 0))
    progress_matrix = data.get('progress')
    new_xp = data.get('xp')
    new_streak = data.get('streak')
    new_coins = data.get('coins')
    new_hearts = data.get('hearts')
    bonus_reais = 5.00  # Bônus de aprendizado de R$ 5,00

    usuario = json_db.get_user_by_id(user_id)
    if not usuario:
        return jsonify({'erro': 'Usuário não encontrado.'}), 404

    hoje = datetime.now().strftime('%Y-%m-%d')
    novo_saldo = float(usuario['saldo'] or 0) + bonus_reais

    progresso_str = json.dumps(progress_matrix) if progress_matrix is not None else usuario['trilha_progresso']
    xp_val = int(new_xp) if new_xp is not None else int(usuario['trilha_xp'] or 0) + 15
    coins_val = int(new_coins) if new_coins is not None else int(usuario['trilha_coins'] or 0) + 20
    streak_val = int(new_streak) if new_streak is not None else int(usuario['trilha_streak'] or 1)
    hearts_val = int(new_hearts) if new_hearts is not None else int(usuario['trilha_hearts'] or 5)

    json_db.update_user(user_id, {
        'saldo': novo_saldo,
        'trilha_progresso': progresso_str,
        'trilha_xp': xp_val,
        'trilha_streak': streak_val,
        'trilha_coins': coins_val,
        'trilha_hearts': hearts_val,
        'trilha_nivel_atual': level_index,
        'trilha_ultima_missao': hoje
    })

    return jsonify({
        'sucesso': True,
        'mensagem': f'Parabéns! Stage {stage} ({level}) concluído! Bônus de R$ {bonus_reais:.2f} creditado no seu saldo!',
        'saldo': novo_saldo,
        'bonus': bonus_reais,
        'xp': xp_val,
        'coins': coins_val,
        'streak': streak_val,
        'hearts': hearts_val
    }), 200

@app.route('/api/usuario/trilha/salvar', methods=['POST'])
def api_usuario_trilha_salvar():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'erro': 'Usuário não autenticado.'}), 401

    data = request.get_json(silent=True) or {}
    updates = {}
    if data.get('progress') is not None:
        updates['trilha_progresso'] = json.dumps(data.get('progress'))
    if data.get('xp') is not None:
        updates['trilha_xp'] = int(data.get('xp'))
    if data.get('streak') is not None:
        updates['trilha_streak'] = int(data.get('streak'))
    if data.get('coins') is not None:
        updates['trilha_coins'] = int(data.get('coins'))
    if data.get('hearts') is not None:
        updates['trilha_hearts'] = int(data.get('hearts'))
    if data.get('nivel') is not None:
        updates['trilha_nivel_atual'] = int(data.get('nivel'))

    if updates:
        json_db.update_user(user_id, updates)
    return jsonify({'sucesso': True}), 200

@app.route('/api/admin/usuario/trilha/<int:user_target_id>')
def api_admin_usuario_trilha(user_target_id):
    if session.get('usuario_tipo') != 'admin':
        return jsonify({'erro': 'Acesso negado.'}), 403
    u = json_db.get_user_by_id(user_target_id)
    if not u:
        return jsonify({'erro': 'Usuário não encontrado.'}), 404
    campos = [
        'id', 'nome', 'email', 'tipo', 'trilha_progresso', 'trilha_xp',
        'trilha_streak', 'trilha_coins', 'trilha_hearts',
        'trilha_nivel_atual', 'trilha_ultima_missao'
    ]
    return jsonify({k: u.get(k) for k in campos})

@app.route('/index')
def index():
    return redirect(url_for('root'))

# --- ROTAS DE AUTENTICAÇÃO TRADICIONAL ---
@app.route('/api/cadastro', methods=['POST'])
def cadastro():
    data = request.get_json() if request.is_json else request.form
    nome = data.get('nome', '')
    email = data.get('email')
    senha = data.get('senha')

    if not email or not senha:
        return jsonify({'erro': 'E-mail e senha são obrigatórios'}), 400

    senha_hash = generate_password_hash(senha)

    try:
        json_db.create_user(nome=nome, email=email, senha_hash=senha_hash)
        return jsonify({'mensagem': 'Usuário cadastrado com sucesso!'}), 201
    except ValueError as e:
        return jsonify({'erro': str(e)}), 400
    except Exception as e:
        print("Erro no cadastro:", str(e))
        return jsonify({'erro': 'Erro ao cadastrar usuário'}), 500

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        if 'usuario_email' in session:
            return redirect(url_for('home'))
        return render_template('login.html')

    data = request.get_json(silent=True) or request.form
    login_val = (data.get('email') or data.get('login') or '').strip()
    senha = data.get('senha') or ''

    if not login_val or not senha:
        if request.is_json:
            return jsonify({'erro': 'E-mail/usuário e senha são obrigatórios.'}), 400
        flash('E-mail/usuário e senha são obrigatórios.')
        return redirect(url_for('login'))

    usuario = json_db.get_user_by_login(login_val)

    if usuario and usuario['senha_hash'] and (check_password_hash(usuario['senha_hash'], senha) or usuario['senha_hash'] == senha):
        session.permanent = True
        session['user_id'] = usuario['id']
        session['usuario_email'] = usuario['email']
        session['usuario_nome'] = usuario['nome']
        session['usuario_tipo'] = usuario['tipo'] or 'usuario'

        target_redirect = url_for('admin_dashboard') if usuario['tipo'] == 'admin' else url_for('home')

        if request.is_json:
            return jsonify({
                'mensagem': 'Login realizado com sucesso!',
                'redirect': target_redirect,
                'user': {
                    'id': usuario['id'],
                    'nome': usuario['nome'],
                    'email': usuario['email'],
                    'tipo': usuario['tipo'] or 'usuario'
                }
            }), 200

        flash("Login realizado com sucesso!")
        return redirect(target_redirect)
    else:
        if request.is_json:
            return jsonify({'erro': 'E-mail/usuário ou senha incorretos.'}), 401

        flash("E-mail/usuário ou senha incorretos.")
        return redirect(url_for('login'))

@app.route('/api/login', methods=['POST'])
def api_login():
    return login()

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    porta = int(os.environ.get('PORT', 5050))
    app.run(host='0.0.0.0', port=porta, debug=True)
