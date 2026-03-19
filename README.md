# Sistema de Reservas de Laboratório

## O que é?
Este sistema permite o gerenciamento de reservas de laboratórios acadêmicos, facilitando o controle de agendamentos, usuários, turmas, professores e backups.

## Funcionalidades
- Cadastro e autenticação de usuários
- Cadastro de professores, turmas e laboratórios
- Reserva de laboratórios por data e horário
- Dashboard com estatísticas
- Backup e restauração de dados
- Controle de permissões (admin/professor)

## Linguagens e Tecnologias
- Python (principal)
- Flask (framework web)
- MySQL (banco de dados)
- HTML, CSS (interface)

## Requisitos
- Python 3.8+
- MySQL Server
- pip (gerenciador de pacotes Python)

## Instalação
1. Clone o repositório:
   ```bash
   git clone https://github.com/Ryyann23/sistema-reservas-de-laboratorio.git
   ```
2. Acesse a pasta do projeto:
   ```bash
   cd sistema-reservas-de-laboratorio
   ```
3. Instale as dependências:
   ```bash
   pip install -r backups/requirements.txt
   ```
4. Configure o banco de dados MySQL e ajuste as credenciais em `config.py`.
5. (Opcional) Configure o arquivo `backups/credentials.json` (não versionado).

## Execução
1. Inicie o servidor Flask:
   ```bash
   python app.py
   ```
2. Acesse o sistema pelo navegador em: [http://localhost:5000](http://localhost:5000)

## Observações
- O arquivo `backups/credentials.json` não é versionado por motivos de segurança.
- Para restaurar backups, utilize os scripts em `backups/`.

## Licença
Este projeto é de uso acadêmico e livre para adaptações.
