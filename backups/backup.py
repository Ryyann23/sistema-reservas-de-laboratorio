import os
import subprocess
import gzip
import shutil
from datetime import datetime
from cryptography.fernet import Fernet
import logging
import mysql.connector
from mysql.connector import Error

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

CONFIG = {
    'mysql_user': "root",
    'mysql_password': "123456789",  
    'database': "tde_nayron",
'backup_dir': os.path.join(os.path.dirname(__file__), "mysql", "arquivos"),    'log_dir': os.path.expanduser('~') + "/backups/mysql/logs",
    'retention_days': 7,
    'encrypt': True,
    'key_file': os.path.expanduser('~') + "/backups/mysql/minha_chave.key",
    'drive_folder_id': "1dWF9yaOli46CIxaohCKwejCSAo6y5ods",  
    'credentials_file': os.path.expanduser('~') + "/backups/credentials.json"
}

os.makedirs(CONFIG['backup_dir'], exist_ok=True)
os.makedirs(CONFIG['log_dir'], exist_ok=True)

current_time = datetime.now().strftime("%Y-%m-%d_%H-%M")
log_file = os.path.join(CONFIG['log_dir'], f"backup_{current_time}.log")

logging.basicConfig(
    filename=log_file,
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

def setup_encryption_key():
    if not os.path.exists(CONFIG['key_file']):
        try:
            key = Fernet.generate_key()
            with open(CONFIG['key_file'], 'wb') as key_file:
                key_file.write(key)
            logger.info("Chave de criptografia gerada com sucesso.")
            os.chmod(CONFIG['key_file'], 0o600)
        except Exception as e:
            logger.error(f"Falha ao gerar chave de criptografia: {e}")
            raise

def test_mysql_connection():
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user=CONFIG['mysql_user'],
            password=CONFIG['mysql_password'],
            database=CONFIG['database']
        )
        
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        logger.info(f"Conexão bem-sucedida. Tabelas encontradas: {len(tables)}")
        
        cursor.close()
        conn.close()
        return True
        
    except Error as e:
        logger.error(f"Erro na conexão com MySQL: {e}")
        return False

def generate_mysql_dump():
    dump_file = os.path.join(CONFIG['backup_dir'], f"{CONFIG['database']}-{current_time}.sql")
    compressed_file = f"{dump_file}.gz"
    
    try:
        logger.info("Iniciando dump do banco de dados...")
        
        dump_cmd = [
            'mysqldump',
            '-u', CONFIG['mysql_user'],
            f"-p{CONFIG['mysql_password']}",
            '--single-transaction',
            '--routines',
            '--triggers',
            '--events',
            CONFIG['database']
        ]
        
        with open(dump_file, 'wb') as f:
            subprocess.run(dump_cmd, check=True, stdout=f)
        
        with open(dump_file, 'rb') as f_in, gzip.open(compressed_file, 'wb') as f_out:
            shutil.copyfileobj(f_in, f_out)
        
        os.remove(dump_file)
        logger.info(f"Backup compactado criado: {compressed_file}")
        
        return compressed_file
        
    except subprocess.CalledProcessError as e:
        logger.error(f"Erro no mysqldump: {e}")
        if os.path.exists(dump_file):
            os.remove(dump_file)
        return None
    except Exception as e:
        logger.error(f"Erro inesperado ao gerar dump: {e}")
        return None

def encrypt_file(file_path):
    try:
        setup_encryption_key()
        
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
        logger.info(f"Arquivo criptografado criado: {encrypted_file}")
        
        return encrypted_file
        
    except Exception as e:
        logger.error(f"Erro ao criptografar arquivo: {e}")
        return None

def upload_to_drive(file_path):
    try:
        creds = service_account.Credentials.from_service_account_file(
            CONFIG['credentials_file'],
            scopes=['https://www.googleapis.com/auth/drive']
        )
        
        service = build('drive', 'v3', credentials=creds)
        
        file_metadata = {
            'name': os.path.basename(file_path),
            'description': f"Backup do banco {CONFIG['database']} em {current_time}",
            'parents': [CONFIG['drive_folder_id']]
        }
        
        media = MediaFileUpload(file_path, resumable=True)
        
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id'
        ).execute()
        
        logger.info(f"Upload para Google Drive concluído com sucesso!")
        return True
        
    except HttpError as e:
        logger.error(f"Erro na API do Google Drive: {e}")
        return False
    except Exception as e:
        logger.error(f"Erro inesperado no upload: {e}")
        return False

def cleanup_old_backups():
    """Remove backups antigos conforme política de retenção"""
    now = datetime.now()
    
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
                    logger.error(f"Falha ao remover {filename}: {e}")

def main():
    print("\n=== INICIANDO PROCESSO DE BACKUP ===")
    logger.info("=== INÍCIO DO PROCESSO DE BACKUP ===")
    
    if not test_mysql_connection():
        print("ERRO: Falha na conexão com o MySQL. Verifique os logs para detalhes.")
        logger.error("Teste de conexão falhou. Backup abortado.")
        return
    
    print("Gerando backup do banco de dados...")
    backup_file = generate_mysql_dump()
    if not backup_file:
        print("ERRO: Falha ao gerar backup. Verifique os logs para detalhes.")
        return
    
    if CONFIG['encrypt']:
        print("Criptografando arquivo de backup...")
        backup_file = encrypt_file(backup_file)
        if not backup_file:
            print("ERRO: Falha ao criptografar. Verifique os logs para detalhes.")
            return
    
    print("Enviando backup para o Google Drive...")
    if not upload_to_drive(backup_file):
        print("AVISO: Falha no upload para o Google Drive. Verifique os logs.")
    
    print("Limpando backups antigos...")
    cleanup_old_backups()
    
    print("\n=== BACKUP CONCLUÍDO COM SUCESSO ===")
    print(f"Arquivo de backup criado: {backup_file}")
    print(f"Log detalhado disponível em: {log_file}")
    logger.info("=== PROCESSO DE BACKUP CONCLUÍDO ===")

if __name__ == "__main__":
    main()