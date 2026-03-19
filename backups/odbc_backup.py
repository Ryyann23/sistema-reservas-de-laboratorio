import os
import sys
import pyodbc
import gzip
import shutil
from datetime import datetime
from cryptography.fernet import Fernet
import logging
import argparse
import socket

CONFIG = {
    'database': "tde_nayron",
    'username': "root",
    'password': "123456789",
'backup_dir': os.path.join(os.path.dirname(__file__), "mysql", "arquivos"),    'log_dir': os.path.join(os.path.expanduser('~'), "backups", "mysql", "odbc_logs"),
    'retention_days': 7,
    'encrypt': True,
    'key_file': os.path.join(os.path.expanduser('~'), "backups", "mysql", "odbc_chave.key"),
    'server': "localhost",
    'port': 3306,
    'timeout': 30
}

def setup_logging():
    """Configura o sistema de logging"""
    os.makedirs(CONFIG['log_dir'], exist_ok=True)
    current_time = datetime.now().strftime("%Y-%m-%d_%H-%M")
    log_file = os.path.join(CONFIG['log_dir'], f"odbc_backup_{current_time}.log")
    
    logging.basicConfig(
        filename=log_file,
        level=logging.DEBUG,  
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger(__name__)
    logger.addHandler(logging.StreamHandler())   
    return logger

def test_mysql_connection():
    """Testa a conexão básica com o MySQL"""
    logger = setup_logging()
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(CONFIG['timeout'])
        result = sock.connect_ex((CONFIG['server'], CONFIG['port']))
        sock.close()
        
        if result == 0:
            logger.info("Teste de conexão TCP com MySQL bem-sucedido")
            return True
        else:
            logger.error(f"Falha no teste de conexão TCP. Código: {result}")
            return False
    except Exception as e:
        logger.error(f"Erro no teste de conexão TCP: {str(e)}")
        return False

def get_odbc_connection():
    """Estabelece conexão via ODBC com diagnóstico detalhado"""
    logger = setup_logging()
    
    if not test_mysql_connection():
        logger.error("O teste básico de conexão falhou. Verifique se o MySQL está rodando.")
        return None
    
    possible_drivers = [
        "{MySQL ODBC 8.0 Unicode Driver}",
        "{MySQL ODBC 8.0 ANSI Driver}",
        "MySQL ODBC 8.0 Unicode Driver",
        "MySQL ODBC 8.0 ANSI Driver",
        "{MySQL ODBC 9.3 Unicode Driver}",
        "{MySQL ODBC 9.3 ANSI Driver}",
        "MySQL ODBC 9.3 Unicode Driver",
        "MySQL ODBC 9.3 ANSI Driver"
    ]
    
    try:
        available_drivers = pyodbc.drivers()
        logger.debug(f"Drivers ODBC disponíveis no sistema: {available_drivers}")
        
        if not available_drivers:
            logger.error("Nenhum driver ODBC encontrado no sistema")
            return None
    except Exception as e:
        logger.error(f"Erro ao listar drivers ODBC: {str(e)}")
        return None
    
    for driver in possible_drivers:
        if driver in available_drivers:
            try:
                connection_string = (
                    f"DRIVER={driver};"
                    f"SERVER={CONFIG['server']};"
                    f"PORT={CONFIG['port']};"
                    f"DATABASE={CONFIG['database']};"
                    f"UID={CONFIG['username']};"
                    f"PWD={CONFIG['password']};"
                    f"TIMEOUT={CONFIG['timeout']};"
                    "charset=utf8mb4;"
                )
                
                logger.debug(f"Tentando conexão com string: {connection_string.replace(CONFIG['password'], '***')}")
                
                conn = pyodbc.connect(connection_string)
                logger.info(f"Conexão bem-sucedida com driver: {driver}")
                return conn
            except pyodbc.Error as e:
                logger.warning(f"Falha com driver {driver}: {str(e)}")
                continue
    
    logger.error("Todos os drivers testados falharam. Verifique:")
    logger.error("1. Se o MySQL está aceitando conexões remotas (se não for localhost)")
    logger.error("2. Se o usuário tem permissões adequadas")
    logger.error("3. Se a senha está correta")
    logger.error("4. Se o banco de dados existe")
    return None

def generate_mysql_dump_via_odbc():
    """Gera dump do banco usando ODBC"""
    logger = setup_logging()
    os.makedirs(CONFIG['backup_dir'], exist_ok=True)
    
    backup_file = os.path.join(CONFIG['backup_dir'], f"{CONFIG['database']}-odbc-{datetime.now().strftime('%Y-%m-%d_%H-%M')}.sql")
    compressed_file = f"{backup_file}.gz"
    
    conn = get_odbc_connection()
    if not conn:
        return None
    
    try:
        logger.info("Iniciando dump via ODBC...")
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT 1")
            if cursor.fetchone()[0] != 1:
                logger.error("Teste de consulta simples falhou")
                return None
        except Exception as e:
            logger.error(f"Falha no teste de consulta: {str(e)}")
            return None
        
        cursor.execute("SHOW TABLES")
        tables = [row[0] for row in cursor.fetchall()]
        logger.info(f"Encontradas {len(tables)} tabelas para backup")
        
        with open(backup_file, 'w', encoding='utf-8') as f:
            f.write(f"-- Backup ODBC do banco {CONFIG['database']}\n")
            f.write(f"-- Gerado em: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write("SET FOREIGN_KEY_CHECKS=0;\n\n")
            
            for table in tables:
                try:
                    f.write(f"\n-- Estrutura da tabela: {table}\n")
                    cursor.execute(f"SHOW CREATE TABLE `{table}`")
                    create_table = cursor.fetchone()[1]
                    f.write(f"{create_table};\n\n")
                    
                    f.write(f"-- Dados da tabela: {table}\n")
                    cursor.execute(f"SELECT * FROM `{table}`")
                    columns = [column[0] for column in cursor.description]
                    
                    batch_size = 500
                    while True:
                        rows = cursor.fetchmany(batch_size)
                        if not rows:
                            break
                        
                        for row in rows:
                            values = []
                            for value in row:
                                if value is None:
                                    values.append("NULL")
                                elif isinstance(value, str):
                                    values.append(f"'{value.replace("'", "''")}'")
                                elif isinstance(value, (datetime, bytes)):
                                    values.append(f"'{str(value)}'")
                                else:
                                    values.append(str(value))
                            
                            f.write(f"INSERT INTO `{table}` ({', '.join(f'`{col}`' for col in columns)}) VALUES ({', '.join(values)});\n")
                
                except Exception as e:
                    logger.error(f"Erro na tabela {table}: {str(e)}")
                    f.write(f"-- ERRO na tabela {table}: {str(e)}\n")
                    continue
        
        with open(backup_file, 'rb') as f_in, gzip.open(compressed_file, 'wb') as f_out:
            shutil.copyfileobj(f_in, f_out)
        
        os.remove(backup_file)
        logger.info(f"Backup criado: {compressed_file}")
        return compressed_file
        
    except Exception as e:
        logger.error(f"Erro durante o backup: {str(e)}")
        if os.path.exists(backup_file):
            os.remove(backup_file)
        return None
    finally:
        try:
            conn.close()
        except:
            pass

def encrypt_backup_file(file_path):
    """Criptografa o arquivo de backup"""
    logger = setup_logging()
    
    try:
        if not os.path.exists(CONFIG['key_file']):
            key = Fernet.generate_key()
            with open(CONFIG['key_file'], 'wb') as key_file:
                key_file.write(key)
            os.chmod(CONFIG['key_file'], 0o600)   
            logger.info("Chave de criptografia gerada com sucesso.")
        
        with open(CONFIG['key_file'], 'rb') as key_file:
            key = key_file.read()
        
        fernet = Fernet(key)
        
        with open(file_path, 'rb') as f:
            original_data = f.read()
        
        encrypted_data = fernet.encrypt(original_data)
        
        encrypted_file = f"{file_path}.enc"
        with open(encrypted_file, 'wb') as f:
            f.write(encrypted_data)
        
        os.remove(file_path)
        logger.info(f"Backup criptografado criado: {encrypted_file}")
        
        return encrypted_file
        
    except Exception as e:
        logger.error(f"Erro ao criptografar backup: {str(e)}")
        return None

def cleanup_old_backups():
    """Remove backups antigos conforme política de retenção"""
    logger = setup_logging()
    now = datetime.now()
    
    try:
        if not os.path.exists(CONFIG['backup_dir']):
            return
            
        for filename in os.listdir(CONFIG['backup_dir']):
            file_path = os.path.join(CONFIG['backup_dir'], filename)
            
            if os.path.isfile(file_path):
                file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                age = (now - file_time).days
                
                if age > CONFIG['retention_days']:
                    try:
                        os.remove(file_path)
                        logger.info(f"Removido backup antigo: {filename} ({age} dias)")
                    except Exception as e:
                        logger.error(f"Falha ao remover {filename}: {str(e)}")
    except Exception as e:
        logger.error(f"Erro ao limpar backups antigos: {str(e)}")

def main():
    logger = setup_logging()
    logger.info("=== INÍCIO DO PROCESSO DE BACKUP ODBC ===")
    
    try:
        backup_file = generate_mysql_dump_via_odbc()
        if not backup_file:
            logger.error("Falha na geração do backup")
            return False
        
        if CONFIG['encrypt']:
            backup_file = encrypt_backup_file(backup_file)
            if not backup_file:
                return False
        
        cleanup_old_backups()
        
        logger.info("=== PROCESSO DE BACKUP ODBC CONCLUÍDO ===")
        print("Backup via ODBC concluído com sucesso!")
        return True
    except Exception as e:
        logger.error(f"Erro fatal no processo de backup: {str(e)}")
        print(f"Erro durante o backup: {str(e)}")
        return False

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Backup MySQL via ODBC')
    parser.add_argument('--password', help='Senha do MySQL')
    parser.add_argument('--no-encrypt', action='store_true', help='Desabilitar criptografia')
    args = parser.parse_args()
    
    if args.password:
        CONFIG['password'] = args.password
    if args.no_encrypt:
        CONFIG['encrypt'] = False
    
    success = main()
    sys.exit(0 if success else 1)