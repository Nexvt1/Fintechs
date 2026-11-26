import json_db


def inicializar_banco():
    data = json_db.init_json_db()
    print(f"Banco de dados JSON inicializado com sucesso em: {json_db.DB_FILE}")
    print(f"Total de usuários registrados: {len(data.get('usuarios', []))}")


if __name__ == '__main__':
    inicializar_banco()
