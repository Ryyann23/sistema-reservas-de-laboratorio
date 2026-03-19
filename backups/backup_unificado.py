import os
import sys
import subprocess
import gzip
import shutil
from datetime import datetime
import logging
import mysql.connector
from mysql.connector import Error
import pyodbc
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

CONFIG = {
    'database': "tde_nayron",
    'username': "root",
    'password': "123456789",
    'backup_dir': os.path.join(os.path.dirname(__file__), "mysql", "arquivos"),
    'log_dir': os.path.join(os.path.dirname(__file__), "mysql", "logs"),
    'retention_days': 7,
    'drive_folder_id': "1dWF9yaOli46CIxaohCKwejCSAo6y5ods",
    'credentials_file': os.path.join(os.path.dirname(__file__), "credentials.json"),
    'server': "localhost",
    'port': 3306,
    'timeout': 30
}

def setup_logging():
    os.makedirs(CONFIG['log_dir'], exist_ok=True)
    log_file = os.path.join(CONFIG['log_dir'], f"backup_{datetime.now().strftime('%Y-%m-%d_%H-%M')}.log")
    
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger(__name__)
    
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter('%(message)s'))
    logger.addHandler(console_handler)
    
    return logger

def backup_native():
    logger = setup_logging()
    
    backup_file = os.path.join(CONFIG['backup_dir'], f"{CONFIG['database']}-{datetime.now().strftime('%Y-%m-%d_%H-%M')}.sql")
    compressed_file = f"{backup_file}.gz"
    
    try:
        dump_cmd = [
            'mysqldump',
            '-u', CONFIG['username'],
            f"-p{CONFIG['password']}",
            '--single-transaction',
            '--routines',
            '--triggers',
            '--events',
            CONFIG['database']
        ]
        
        with open(backup_file, 'wb') as f:
            subprocess.run(dump_cmd, check=True, stdout=f, stderr=subprocess.PIPE)
        
        with open(backup_file, 'rb') as f_in, gzip.open(compressed_file, 'wb') as f_out:
            shutil.copyfileobj(f_in, f_out)
        
        os.remove(backup_file)
        print(f"✅ Backup criado: {compressed_file}")
        return compressed_file
        
    except subprocess.CalledProcessError as e:
        logger.error(f"Falha no mysqldump: {e.stderr.decode().strip()}")
        if os.path.exists(backup_file):
            os.remove(backup_file)
        return None
    except Exception as e:
        logger.error(f"Erro inesperado: {str(e)}")
        return None

def backup_odbc():
    logger = setup_logging()
    print("\n🔄 Tentando backup via ODBC...")
    
    backup_file = os.path.join(CONFIG['backup_dir'], f"{CONFIG['database']}-odbc-{datetime.now().strftime('%Y-%m-%d_%H-%M')}.sql")
    compressed_file = f"{backup_file}.gz"
    
    try:
        drivers = [
            "{MySQL ODBC 8.0 Unicode Driver}",
            "{MySQL ODBC 8.0 ANSI Driver}",
            "MySQL ODBC 8.0 Unicode Driver",
            "MySQL ODBC 8.0 ANSI Driver",
            "{MySQL ODBC 5.3 Unicode Driver}",
            "{MySQL ODBC 5.3 ANSI Driver}"
        ]
        
        conn = None
        for driver in drivers:
            try:
                conn = pyodbc.connect(
                    f"DRIVER={driver};"
                    f"SERVER={CONFIG['server']};"
                    f"PORT={CONFIG['port']};"
                    f"DATABASE={CONFIG['database']};"
                    f"UID={CONFIG['username']};"
                    f"PWD={CONFIG['password']};"
                    f"TIMEOUT={CONFIG['timeout']};"
                    "charset=utf8mb4;"
                )
                break
            except:
                continue
        
        if not conn:
            print("❌ Nenhum driver ODBC funcionou")
            return None
        
        cursor = conn.cursor()
        
        with open(backup_file, 'w', encoding='utf-8') as f:
            cursor.execute("SHOW TABLES")
            tables = [row[0] for row in cursor.fetchall()]
            
            for table in tables:
                cursor.execute(f"SHOW CREATE TABLE `{table}`")
                f.write(f"{cursor.fetchone()[1]};\n\n")
                
                cursor.execute(f"SELECT * FROM `{table}`")
                columns = [column[0] for column in cursor.description]
                
                while True:
                    rows = cursor.fetchmany(1000)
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
        
        conn.close()
        
        with open(backup_file, 'rb') as f_in, gzip.open(compressed_file, 'wb') as f_out:
            shutil.copyfileobj(f_in, f_out)
        
        os.remove(backup_file)
        print(f"✅ Backup via ODBC criado: {compressed_file}")
        return compressed_file
        
    except Exception as e:
        logger.error(f"Erro no backup ODBC: {str(e)}")
        if os.path.exists(backup_file):
            os.remove(backup_file)
        return None

def upload_to_drive(file_path):
    logger = setup_logging()
    print("\n☁️ Enviando para o Google Drive...")
    
    try:
        creds = service_account.Credentials.from_service_account_file(
            CONFIG['credentials_file'],
            scopes=['https://www.googleapis.com/auth/drive']
        )
        
        service = build('drive', 'v3', credentials=creds)
        
        file_metadata = {
            'name': os.path.basename(file_path),
            'description': f"Backup do banco {CONFIG['database']} em {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            'parents': [CONFIG['drive_folder_id']]
        }
        
        media = MediaFileUpload(file_path, resumable=True)
        
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id'
        ).execute()
        
        print(f"✅ Upload concluído! ID: {file.get('id')}")
        return True
        
    except Exception as e:
        logger.error(f"Erro no upload: {str(e)}")
        print(f"❌ Falha no upload: {str(e)}")
        return False

def main():
    print("\n" + "="*50)
    print("🛡️  SISTEMA DE BACKUP AUTOMÁTICO (SEM CRIPTOGRAFIA)")
    print("="*50)
    
    os.makedirs(CONFIG['backup_dir'], exist_ok=True)
    
    backup_file = backup_native()
    
    if not backup_file:
        backup_file = backup_odbc()
    
    if not backup_file:
        print("\n❌ Falha ao criar backup")
        return
    
    upload_to_drive(backup_file)
    
    print("\n" + "="*50)
    print("✅ PROCESSO CONCLUÍDO COM SUCESSO!")
    print("="*50)

if __name__ == "__main__":
    main()