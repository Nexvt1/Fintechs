import json
import os
import tempfile
import threading
from datetime import datetime
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.getenv('FISTU_JSON_DB', os.path.join(BASE_DIR, 'database.json'))

_db_lock = threading.RLock()


def _default_schema():
    return {
        'meta': {
            'version': 1,
            'next_user_id': 1,
            'updated_at': datetime.now().isoformat(timespec='seconds')
        },
        'usuarios': []
    }


def _atomic_write(data, db_path=None):
    target_path = db_path or DB_FILE
    parent_dir = os.path.dirname(os.path.abspath(target_path))
    os.makedirs(parent_dir, exist_ok=True)
    data['meta']['updated_at'] = datetime.now().isoformat(timespec='seconds')

    fd, tmp_path = tempfile.mkstemp(prefix='.db_', suffix='.tmp', dir=parent_dir)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def _load_raw(db_path=None):
    target_path = db_path or DB_FILE
    if not os.path.exists(target_path):
        data = _default_schema()
        _atomic_write(data, target_path)
        return data

    try:
        with open(target_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        data = _default_schema()
        _atomic_write(data, target_path)
        return data

    if not isinstance(data, dict):
        data = _default_schema()
    if 'usuarios' not in data or not isinstance(data['usuarios'], list):
        data['usuarios'] = []
    if 'meta' not in data or not isinstance(data['meta'], dict):
        max_id = max((int(u.get('id', 0)) for u in data['usuarios']), default=0)
        data['meta'] = {
            'version': 1,
            'next_user_id': max_id + 1,
            'updated_at': datetime.now().isoformat(timespec='seconds')
        }
    return data


def _normalize_user(u):
    return {
        'id': int(u.get('id', 0)),
        'nome': u.get('nome') or '',
        'email': u.get('email') or '',
        'senha_hash': u.get('senha_hash') or '',
        'tipo': u.get('tipo') or 'usuario',
        'modo_anonimo_padrao': bool(u.get('modo_anonimo_padrao', False)),
        'notificar_status': bool(u.get('notificar_status', True)),
        'tema': u.get('tema') or 'escuro',
        'saldo': float(u.get('saldo') if u.get('saldo') is not None else 0.0),
        'investimentos': float(u.get('investimentos') if u.get('investimentos') is not None else 0.0),
        'trilha_progresso': u.get('trilha_progresso'),
        'trilha_xp': int(u.get('trilha_xp') if u.get('trilha_xp') is not None else 0),
        'trilha_streak': int(u.get('trilha_streak') if u.get('trilha_streak') is not None else 1),
        'trilha_coins': int(u.get('trilha_coins') if u.get('trilha_coins') is not None else 0),
        'trilha_hearts': int(u.get('trilha_hearts') if u.get('trilha_hearts') is not None else 5),
        'trilha_nivel_atual': int(u.get('trilha_nivel_atual') if u.get('trilha_nivel_atual') is not None else 0),
        'trilha_ultima_missao': u.get('trilha_ultima_missao'),
        'foto_perfil': u.get('foto_perfil') or '',
    }


def init_json_db(db_path=None):
    with _db_lock:
        data = _load_raw(db_path)
        has_admin = any((u.get('tipo') == 'admin') for u in data['usuarios'])
        if not has_admin:
            admin_email = os.getenv('ADMIN_EMAIL', 'admin@fistu.com').strip()
            admin_password = os.getenv('ADMIN_PASSWORD', 'admin123')
            next_id = int(data['meta'].get('next_user_id', 1))
            admin_user = _normalize_user({
                'id': next_id,
                'nome': 'Administrador',
                'email': admin_email,
                'senha_hash': generate_password_hash(admin_password),
                'tipo': 'admin',
                'saldo': 0.0,
                'investimentos': 0.0,
                'tema': 'escuro',
            })
            data['usuarios'].append(admin_user)
            data['meta']['next_user_id'] = next_id + 1
            _atomic_write(data, db_path)
        return data


def list_users(db_path=None):
    with _db_lock:
        data = _load_raw(db_path)
        users = [_normalize_user(u) for u in data['usuarios']]
        users.sort(key=lambda u: u['id'])
        return users


def get_user_by_id(uid, db_path=None):
    if uid is None:
        return None
    try:
        uid_int = int(uid)
    except (ValueError, TypeError):
        return None
    with _db_lock:
        data = _load_raw(db_path)
        for u in data['usuarios']:
            if int(u.get('id', -1)) == uid_int:
                return _normalize_user(u)
        return None


def get_user_by_email(email, db_path=None):
    if not email:
        return None
    target = str(email).strip().lower()
    with _db_lock:
        data = _load_raw(db_path)
        for u in data['usuarios']:
            if str(u.get('email') or '').strip().lower() == target:
                return _normalize_user(u)
        return None


def get_user_by_login(login_val, db_path=None):
    if not login_val:
        return None
    target = str(login_val).strip().lower()
    with _db_lock:
        data = _load_raw(db_path)
        for u in data['usuarios']:
            email_match = str(u.get('email') or '').strip().lower() == target
            nome_match = str(u.get('nome') or '').strip().lower() == target
            if email_match or nome_match:
                return _normalize_user(u)
        return None


def create_user(nome, email, senha_hash, tipo='usuario', saldo=0.0, investimentos=0.0, db_path=None):
    email_clean = str(email).strip()
    if not email_clean:
        raise ValueError('E-mail obrigatório')

    with _db_lock:
        data = _load_raw(db_path)
        for u in data['usuarios']:
            if str(u.get('email') or '').strip().lower() == email_clean.lower():
                raise ValueError('E-mail já cadastrado')

        next_id = int(data['meta'].get('next_user_id', 1))
        existing_ids = {int(u.get('id', 0)) for u in data['usuarios']}
        while next_id in existing_ids:
            next_id += 1

        new_user = _normalize_user({
            'id': next_id,
            'nome': str(nome or '').strip(),
            'email': email_clean,
            'senha_hash': senha_hash,
            'tipo': tipo or 'usuario',
            'saldo': float(saldo),
            'investimentos': float(investimentos),
            'tema': 'escuro',
        })
        data['usuarios'].append(new_user)
        data['meta']['next_user_id'] = next_id + 1
        _atomic_write(data, db_path)
        return new_user


def update_user(uid, updates, db_path=None):
    try:
        uid_int = int(uid)
    except (ValueError, TypeError):
        return None

    with _db_lock:
        data = _load_raw(db_path)
        for idx, u in enumerate(data['usuarios']):
            if int(u.get('id', -1)) == uid_int:
                merged = _normalize_user(u)
                for key, val in updates.items():
                    if val is not None or key in ('trilha_progresso', 'trilha_ultima_missao', 'foto_perfil'):
                        merged[key] = val
                merged = _normalize_user(merged)
                data['usuarios'][idx] = merged
                _atomic_write(data, db_path)
                return merged
        return None
