# Operação do MCP com Entra ID

Use Python 3.11, 3.12 ou 3.13 em um ambiente virtual limpo. Para instalar a versão local, execute na raiz do repositório.

```sh
python -m pip install --require-hashes -r requirements.txt
python -m pip install --no-deps .
python -m pip check
python -m app
```

Preencha o ambiente antes do último comando. Use o GUID do diretório em `AZURE_TENANT_ID` e o ID de cliente em `AZURE_CLIENT_ID`. O [provisionamento](../scripts/provisioning.md) mostra como obter os IDs. Guarde segredos fora do Git e de pastas sincronizadas.

## Autenticação

- `AUTH_MODE=jwt` aceita um access token delegado do Entra para esta API. O escopo é `access_as_user` e o usuário precisa de `mcp-trc-read` ou `mcp-trc-admin`. As duas funções dão acesso às quatro operações. O servidor dispensa segredo e armazenamento OAuth.
- `AUTH_MODE=oauth` é o padrão e usa o proxy do FastMCP. Cadastre no Entra o callback Web `<MCP_BASE_URL>/auth/callback`. Configure `AZURE_CLIENT_SECRET`, uma chave aleatória estável para `FASTMCP_JWT_SIGNING_KEY` e uma chave Fernet independente para `MCP_OAUTH_STORAGE_ENCRYPTION_KEY` com armazenamento persistente. O cliente MCP recebe o token do proxy. Para URL pública, configure em `MCP_OAUTH_REDIRECT_URIS` os callbacks dos clientes aprovados, sem curingas.
- No computador local, use `MCP_BASE_URL=http://localhost:8000` e conecte o cliente a `http://localhost:8000/mcp`. Para exposição externa, termine TLS na borda, defina a URL pública HTTPS, preserve Host e restrinja o backend à rede privada. Ative `TRUST_PROXY_HEADERS=true` com `MCP_TRUSTED_PROXIES` limitado aos IPs dos proxies. O proxy deve substituir X-Forwarded-For e X-Forwarded-Proto. A aplicação rejeita origens de navegador diferentes da origem configurada. Clientes nativos podem omitir Origin.

## Estado do proxy

| Backend | Configuração e limites |
|---|---|
| `file` | Para uma instância. Monte uma pasta privada persistente em `MCP_OAUTH_STORAGE_DIR`. O contêiner usa `/data/oauth` com UID 10001. |
| `memory` | Padrão em processo único. Dispensa chave Fernet. Reiniciar encerra as sessões. |
| `dynamodb` | Experimental. A versão 0.5.0 do adaptador alerta sobre instabilidade. Use o lock AWS em vez do local ou compile com `docker build --build-arg LOCKFILE=requirements-aws.txt .`. |

O [modelo CloudFormation](../infra/dynamodb.yaml) cria uma tabela por implantação com cobrança sob demanda e uma política a associar à role da aplicação. Defina `MCP_OAUTH_DYNAMODB_TABLE` com a saída TableName e `AWS_REGION` com a região da tabela. Aguarde TTL ativo no atributo `ttl`. A aplicação não cria tabelas. O driver consulta o TTL e pode tentar ativá-lo se estiver desabilitado. A política impede essa alteração. A tabela permanece após remover a pilha e pode continuar gerando custos.

Mantenha uma réplica até testar concorrência, consumo único de códigos e continuidade das sessões HTTP em homologação. O adaptador usa leituras eventualmente consistentes. Nunca substitua automaticamente o backend em uma falha. Ao migrar, guarde a imagem anterior e as chaves em cofre, planeje novo login e invalide sessões antigas. Para reverter, restaure a última imagem segura com o backend correspondente.

## Verificação e atualização

Instale `pytest pytest-asyncio ruff mypy` no ambiente de desenvolvimento. Execute `python -m pytest -q`, `ruff check src tests`, `ruff format --check src tests`, `mypy src tests` e `./tests/powershell/Provision.Tests.ps1`. O teste AWS usa o driver com cliente simulado. Em homologação, confirme o consentimento, login, renovação, revogação e acesso por grupo com usuários reais. Verifique HTTPS pelo proxy e as permissões da role com uma tabela isolada.

Para atualizar os dois locks, execute os comandos abaixo e repita os testes. A versão mínima do Python orienta a resolução dos marcadores por versão.

```sh
uv pip compile pyproject.toml --upgrade --python-version 3.11 --universal --generate-hashes --no-header -o requirements.txt
uv pip compile pyproject.toml --extra aws --upgrade --python-version 3.11 --universal --generate-hashes --no-header -o requirements-aws.txt
uvx pip-audit --disable-pip --no-deps -r requirements.txt
uvx pip-audit --disable-pip --no-deps -r requirements-aws.txt
```
