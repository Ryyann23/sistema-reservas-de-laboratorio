from cryptography.fernet import Fernet


with open('mysql/minha_chave.key', 'rb') as f:
    key = f.read()

fernet = Fernet(key)


arquivo = 'tde_nayron-2025-06-15_01-14.sql.gz.enc' # pega o nome do arquivo que tá localizado em "arquivos" e cola aqui kakakak


with open(f'mysql/arquivos/{arquivo}', 'rb') as enc_file:
    encrypted_data = enc_file.read()


decrypted_data = fernet.decrypt(encrypted_data)


with open(arquivo.replace('.enc', ''), 'wb') as dec_file:
    dec_file.write(decrypted_data)

print("Backup descriptografado com sucesso!")

