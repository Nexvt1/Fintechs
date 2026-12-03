import os
import tempfile
import unittest

import app as fistu_app
import json_db


class TestAppRoutes(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.original_db_file = json_db.DB_FILE
        json_db.DB_FILE = os.path.join(self.tmpdir.name, 'app_test_db.json')
        json_db.init_json_db()

        fistu_app.app.config['TESTING'] = True
        self.client = fistu_app.app.test_client()

    def tearDown(self):
        json_db.DB_FILE = self.original_db_file
        self.tmpdir.cleanup()

    def _register_and_login(self, nome='Cliente Teste', email='cliente@fistu.com', senha='segura123'):
        res_reg = self.client.post('/api/cadastro', json={
            'nome': nome,
            'email': email,
            'senha': senha,
        })
        self.assertEqual(res_reg.status_code, 201)
        res_login = self.client.post('/login', json={'login': email, 'senha': senha})
        self.assertEqual(res_login.status_code, 200)
        return res_login.get_json()['user']

    def _login_admin(self):
        admin_email = os.getenv('ADMIN_EMAIL', 'admin@fistu.com')
        admin_password = os.getenv('ADMIN_PASSWORD', 'admin123')
        res = self.client.post('/admin/login', json={'login': admin_email, 'senha': admin_password})
        self.assertEqual(res.status_code, 200)
        return res.get_json()['user']

    def test_unauthenticated_redirects_and_401(self):
        self.assertEqual(self.client.get('/').status_code, 302)
        self.assertEqual(self.client.get('/home').status_code, 302)
        self.assertEqual(self.client.get('/admin').status_code, 302)
        self.assertEqual(self.client.post('/api/usuario/deposito', json={'valor': 50}).status_code, 401)
        self.assertEqual(self.client.post('/api/usuario/pix', json={'chave': 'a@b.com', 'valor': 10}).status_code, 401)

    def test_login_pages_render_ok(self):
        res_login = self.client.get('/login')
        self.assertEqual(res_login.status_code, 200)
        self.assertIn(b'Fistu', res_login.data)

        res_admin = self.client.get('/admin/login')
        self.assertEqual(res_admin.status_code, 200)
        self.assertIn(b'Acesso Admin', res_admin.data)

    def test_cadastro_login_home_and_logout(self):
        self._register_and_login()

        res_home = self.client.get('/home')
        self.assertEqual(res_home.status_code, 200)
        self.assertIn(b'Cliente Teste', res_home.data)
        # Regular user must not see Painel Admin button
        self.assertNotIn(b'id="btnAdminHeader"', res_home.data)

        # Duplicate email rejected
        res_dup = self.client.post('/api/cadastro', json={
            'nome': 'Outro',
            'email': 'cliente@fistu.com',
            'senha': '123',
        })
        self.assertEqual(res_dup.status_code, 400)

        # Logout clears session
        res_logout = self.client.get('/logout')
        self.assertEqual(res_logout.status_code, 302)
        self.assertEqual(self.client.get('/home').status_code, 302)

    def test_financial_operations_and_validations(self):
        self._register_and_login()

        # Invalid deposit values
        for bad_val in [0, -10, 'abc', 'nan', 'inf']:
            r = self.client.post('/api/usuario/deposito', json={'valor': bad_val})
            self.assertEqual(r.status_code, 400, f'Expected 400 for deposit={bad_val}')

        # Valid deposit
        r = self.client.post('/api/usuario/deposito', json={'valor': 200.0})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()['saldo'], 200.0)

        # Pix missing key & insufficient balance
        self.assertEqual(
            self.client.post('/api/usuario/pix', json={'chave': '', 'valor': 20}).status_code,
            400,
        )
        self.assertEqual(
            self.client.post('/api/usuario/pix', json={'chave': 'destino@pix.com', 'valor': 500}).status_code,
            400,
        )

        # Valid Pix
        r_pix = self.client.post('/api/usuario/pix', json={'chave': 'destino@pix.com', 'valor': 50.0})
        self.assertEqual(r_pix.status_code, 200)
        self.assertEqual(r_pix.get_json()['saldo'], 150.0)

        # Invest
        r_inv = self.client.post('/api/usuario/investir', json={'valor': 100.0, 'produto': 'CDB Fistu'})
        self.assertEqual(r_inv.status_code, 200)
        self.assertEqual(r_inv.get_json()['saldo'], 50.0)
        self.assertEqual(r_inv.get_json()['investimentos'], 100.0)

        # Redeem more than invested fails
        self.assertEqual(
            self.client.post('/api/usuario/resgatar', json={'valor': 150.0}).status_code,
            400,
        )

        # Valid redeem
        r_res = self.client.post('/api/usuario/resgatar', json={'valor': 40.0})
        self.assertEqual(r_res.status_code, 200)
        self.assertEqual(r_res.get_json()['saldo'], 90.0)
        self.assertEqual(r_res.get_json()['investimentos'], 60.0)

    def test_personalizacao_and_educacao_endpoints(self):
        self._register_and_login()

        r_pref = self.client.post('/api/usuario/personalizacao', json={
            'nome': 'Cliente Atualizado',
            'tema': 'claro',
            'notificar_status': False,
            'modo_anonimo': True,
        })
        self.assertEqual(r_pref.status_code, 200)
        self.assertTrue(r_pref.get_json()['sucesso'])

        r_edu = self.client.post('/api/usuario/educacao/concluir', json={
            'stage': 1,
            'level': 'Iniciante',
            'levelIndex': 0,
            'xp': 25,
            'coins': 30,
            'streak': 2,
            'hearts': 5,
        })
        self.assertEqual(r_edu.status_code, 200)
        body = r_edu.get_json()
        self.assertEqual(body['saldo'], 5.0)
        self.assertEqual(body['xp'], 25)
        self.assertEqual(body['coins'], 30)

        r_save = self.client.post('/api/usuario/trilha/salvar', json={'xp': 40, 'nivel': 1})
        self.assertEqual(r_save.status_code, 200)

    def test_admin_rbac_and_management_apis(self):
        # Regular user cannot access admin endpoints
        user = self._register_and_login()
        self.assertEqual(self.client.get('/admin').status_code, 302)
        self.assertEqual(
            self.client.post(f"/api/admin/usuario/{user['id']}/tipo", json={'tipo': 'admin'}).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(f"/api/admin/usuario/{user['id']}/saldo", json={'saldo': 999, 'investimentos': 0}).status_code,
            403,
        )
        self.assertEqual(self.client.get(f"/api/admin/usuario/trilha/{user['id']}").status_code, 403)

        # Logout and login as Admin
        self.client.get('/logout')
        self._login_admin()

        res_dash = self.client.get('/admin')
        self.assertEqual(res_dash.status_code, 200)
        self.assertIn(b'Gest\xc3\xa3o de Usu\xc3\xa1rios', res_dash.data)

        # Negative balance rejected
        self.assertEqual(
            self.client.post(f"/api/admin/usuario/{user['id']}/saldo", json={'saldo': -5, 'investimentos': 0}).status_code,
            400,
        )

        # Update balance & role
        r_bal = self.client.post(
            f"/api/admin/usuario/{user['id']}/saldo",
            json={'saldo': 500.0, 'investimentos': 250.0},
        )
        self.assertEqual(r_bal.status_code, 200)

        r_role = self.client.post(f"/api/admin/usuario/{user['id']}/tipo", json={'tipo': 'admin'})
        self.assertEqual(r_role.status_code, 200)

        r_trilha = self.client.get(f"/api/admin/usuario/trilha/{user['id']}")
        self.assertEqual(r_trilha.status_code, 200)
        self.assertEqual(r_trilha.get_json()['tipo'], 'admin')


if __name__ == '__main__':
    unittest.main()
