# Sistema de Análise de Vale Refeição com IA

Sistema inteligente para análise de dados de vale refeição com interface de consulta por IA usando Google Gemini.

## 📋 Funcionalidades

- **Processamento de dados**: Análise automática de arquivos Excel de vale refeição
- **Consulta por IA**: Interface conversacional para consultar dados usando Google Gemini
- **Formatação brasileira**: Valores monetários formatados corretamente (R$ 1.341.322,50)
- **Análise por sindicatos**: Distribuição e estatísticas por sindicato
- **Interface web**: Servidor Flask para consultas interativas

## 🚀 Instalação

### 1. Pré-requisitos

- Python 3.8 ou superior
- pip (gerenciador de pacotes Python)

### 2. Clone o repositório

```bash
git clone <url-do-repositorio>
cd AgenTech-main
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

### 4. Configure as variáveis de ambiente

1. Copie o arquivo de exemplo:
```bash
copy .env.example .env
```

2. Edite o arquivo `.env` e configure sua chave da API do Google Gemini:
```
GEMINI_API_KEY=sua_chave_api_do_google_gemini
USE_REAL_API=true
```

### 5. Obtenha uma chave da API do Google Gemini

1. Acesse [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Faça login com sua conta Google
3. Clique em "Create API Key"
4. Copie a chave gerada e cole no arquivo `.env`

## 📁 Estrutura do Projeto

```
AgenTech-main/
├── consultar_ia.py          # Sistema principal de consulta IA
├── dados_vr.zip            # Dados de entrada (arquivos Excel)
├── VR_MENSAL_05_2025_FINAL.xlsx  # Arquivo processado final
├── requirements.txt        # Dependências Python
├── .env.example           # Exemplo de configuração
├── .env                   # Configuração (criar após instalação)
└── README.md              # Este arquivo
```

## 🎯 Como Usar

### 1. Execute o sistema

```bash
python consultar_ia.py
```

### 2. Acesse a interface web

Abra seu navegador e acesse: `http://localhost:5000`

### 3. Faça perguntas sobre os dados

Exemplos de perguntas que você pode fazer:

- "Qual o valor total de VR?"
- "Quantos colaboradores temos?"
- "Qual a distribuição por sindicato?"
- "Qual o valor médio por colaborador?"
- "Mostre os sindicatos com mais colaboradores"

### 4. Comandos especiais

- `contexto` - Mostra informações gerais sobre os dados
- `exemplos` - Lista exemplos de perguntas
- `sair` - Encerra o sistema

## 🔧 Configurações

### Arquivo .env

```bash
# Chave da API do Google Gemini (obrigatório para usar IA real)
GEMINI_API_KEY=sua_chave_api_aqui

# Usar API real (true) ou respostas mock (false)
USE_REAL_API=true

# Caminhos dos arquivos (opcional - usa padrões se não especificado)
DADOS_ZIP_PATH=dados_vr.zip
ARQUIVO_RESULTADO=VR_MENSAL_05_2025_FINAL.xlsx
```

### Modo Mock (sem API)

Se você quiser testar o sistema sem configurar a API do Google Gemini:

1. No arquivo `.env`, configure:
```
USE_REAL_API=false
```

2. O sistema usará respostas pré-definidas para demonstração.

## 📊 Dados Processados

O sistema processa automaticamente:

- **1.795 colaboradores** com dados de vale refeição
- **Valor total**: R$ 1.341.322,50
- **Distribuição por 15 sindicatos** diferentes
- **Formatação brasileira** para todos os valores monetários

## 🛠️ Dependências

- `flask` - Servidor web
- `pandas` - Manipulação de dados
- `openpyxl` - Leitura de arquivos Excel
- `google-generativeai` - API do Google Gemini
- `python-dotenv` - Gerenciamento de variáveis de ambiente

## 🔍 Solução de Problemas

### Erro de API Key

```
Erro: API key não configurada
```

**Solução**: Verifique se o arquivo `.env` existe e contém uma chave válida do Google Gemini.

### Erro de arquivo não encontrado

```
Erro: Arquivo dados_vr.zip não encontrado
```

**Solução**: Verifique se o arquivo `dados_vr.zip` está na pasta do projeto.

### Porta em uso

```
Erro: Address already in use
```

**Solução**: Encerre outros processos na porta 5000 ou altere a porta no código.

## 📝 Licença

Este projeto é de uso interno e educacional.

## 🤝 Contribuição

Para contribuir com o projeto:

1. Faça um fork do repositório
2. Crie uma branch para sua feature
3. Commit suas mudanças
4. Faça um push para a branch
5. Abra um Pull Request

## 📞 Suporte

Para dúvidas ou problemas, entre em contato com a equipe de desenvolvimento.