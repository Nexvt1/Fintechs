import os
import tempfile
import unittest
from pathlib import Path

import json_db


class TestJsonDb(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, 'test_database.json')

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_init_creates_default_admin_idempotently(self):
        data = json_db.init_json_db(self.db_path)
        self.assertTrue(os.path.exists(self.db_path))
        self.assertEqual(len(data['usuarios']), 1)
        admin = data['usuarios'][0]
        self.assertEqual(admin['tipo'], 'admin')
        self.assertEqual(admin['email'], os.getenv('ADMIN_EMAIL', 'admin@fistu.com'))

        # Calling init again must not duplicate admin
        data2 = json_db.init_json_db(self.db_path)
        self.assertEqual(len(data2['usuarios']), 1)

    def test_create_and_lookup_user(self):
        json_db.init_json_db(self.db_path)
        created = json_db.create_user(
            nome='Maria Silva',
            email='maria@fistu.com',
            senha_hash='hashed_pw',
            db_path=self.db_path,
        )
        self.assertEqual(created['nome'], 'Maria Silva')
        self.assertEqual(created['saldo'], 0.0)
        self.assertEqual(created['investimentos'], 0.0)
        self.assertNotIn('tom_verde', created)

        by_id = json_db.get_user_by_id(created['id'], self.db_path)
        self.assertEqual(by_id['email'], 'maria@fistu.com')

        by_email = json_db.get_user_by_email('  MARIA@FISTU.COM  ', self.db_path)
        self.assertEqual(by_email['id'], created['id'])

        by_name = json_db.get_user_by_login('maria silva', self.db_path)
        self.assertEqual(by_name['id'], created['id'])

    def test_create_user_rejects_duplicate_and_empty_email(self):
        json_db.init_json_db(self.db_path)
        with self.assertRaises(ValueError):
            json_db.create_user('Sem Email', '   ', 'hash', db_path=self.db_path)

        json_db.create_user('Joao', 'joao@fistu.com', 'hash', db_path=self.db_path)
        with self.assertRaises(ValueError):
            json_db.create_user('Joao 2', 'JOAO@fistu.com', 'hash', db_path=self.db_path)

    def test_update_user_persists_changes(self):
        json_db.init_json_db(self.db_path)
        user = json_db.create_user('Ana', 'ana@fistu.com', 'hash', db_path=self.db_path)
        updated = json_db.update_user(
            user['id'],
            {'saldo': 250.5, 'investimentos': 100.0, 'tema': 'claro', 'trilha_xp': 45},
            db_path=self.db_path,
        )
        self.assertIsNotNone(updated)
        self.assertEqual(updated['saldo'], 250.5)
        self.assertEqual(updated['investimentos'], 100.0)
        self.assertEqual(updated['tema'], 'claro')
        self.assertEqual(updated['trilha_xp'], 45)

        # Reload from disk
        reloaded = json_db.get_user_by_id(user['id'], self.db_path)
        self.assertEqual(reloaded['saldo'], 250.5)
        self.assertEqual(reloaded['tema'], 'claro')

        # Unknown ID returns None
        self.assertIsNone(json_db.update_user(99999, {'saldo': 10}, db_path=self.db_path))

    def test_corrupted_json_file_recovers_gracefully(self):
        Path(self.db_path).write_text('{not valid json!!!', encoding='utf-8')
        data = json_db.init_json_db(self.db_path)
        self.assertEqual(len(data['usuarios']), 1)
        self.assertEqual(data['usuarios'][0]['tipo'], 'admin')


if __name__ == '__main__':
    unittest.main()
