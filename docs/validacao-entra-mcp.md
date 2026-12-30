# Validação do MCP com Microsoft Entra ID

Em 30/12/2026 o cliente FastMCP acessou o servidor local por HTTP em dois fluxos reais. Os testes usaram um registro temporário de tenant único, atribuição obrigatória, um usuário com a função `mcp-trc-read` e o escopo delegado `access_as_user`. Não foi concedido consentimento administrativo para todo o diretório.

| Verificação | JWT direto | Proxy OAuth |
|---|---|---|
| Login interativo no Entra e descoberta de ferramentas | Passou | Passou |
| Soma, subtração, multiplicação e divisão de 6 e 2 | 8, 4, 12 e 3 | 8, 4, 12 e 3 |
| Credencial do servidor | Dispensada | Segredo temporário removido após o teste |

O teste OAuth usou armazenamento em memória, callback Web `http://localhost:8000/auth/callback` e cliente local com retorno em `http://localhost:18761/callback`. O teste JWT usou o callback de cliente público `http://localhost` com porta dinâmica. Essa combinação de API e cliente em um registro serve ao laboratório. Em produção, separar registros e permissões por cliente e ambiente, revisar callbacks e evitar segredos de longa duração.

Após o teste inicial, a atribuição direta foi substituída por uma única atribuição a um grupo de segurança. O teste JWT passou novamente sem a claim `groups`. O servidor confia nas App Roles emitidas pelo Entra. A origem da atribuição é verificada no diretório. Na retirada do laboratório, revise também o grupo temporário criado para esse teste.

## Repetir o teste JWT

1. Instale as dependências e o pacote conforme o [guia de operação](operacao-mcp.md). Use o mesmo ambiente Python nos dois terminais. O arquivo local `.env` deve conter os GUIDs de tenant e cliente, `AUTH_MODE=jwt` e `MCP_BASE_URL=http://localhost:8000`. Não coloque tokens no arquivo.
2. Na raiz do projeto, execute `python -m app`. Confirme que o servidor que você iniciou ocupa a porta 8000.
3. Em outro terminal, execute `python scripts/verify_entra.py`. Confira a identidade do aplicativo na janela Microsoft. O script usa o registro do laboratório como cliente público e confere a lista exata de ferramentas e os quatro resultados. O token permanece em memória.
4. Pare o servidor com Ctrl+C. O registro permanece no Entra até a remoção explícita. Para encerrar o laboratório, confira o tenant e os IDs na página do registro, remova somente o aplicativo temporário e confirme a remoção do service principal. Invalide o perfil local ao encerrar. Não use o script que também exclui grupos para este laboratório.

## Revisão de segurança

A tabela aplica o [OWASP MCP Top 10 de 2025](https://owasp.org/www-project-mcp-top-10/). A revisão não constitui certificação.

| Risco | Evidência local | Próxima verificação |
|---|---|---|
| MCP01, segredos | Arquivo ignorado pelo Git, sem token ou segredo. O Azure confirmou zero senhas após o teste. | Revisar expiração, armazenamento e remoção de credenciais a cada implantação. |
| MCP02, privilégios | Um usuário de leitura foi suficiente para as quatro operações. | Testar remoção da atribuição e renovação do token com outro usuário de homologação. |
| MCP03, ferramentas adulteradas | Registro explícito e teste da lista exata. | Revisar em cada PR mudanças de nome, descrição, parâmetros, permissões e efeitos. |
| MCP04, cadeia de suprimentos | Dois locks com hashes, auditoria das dependências e Actions por SHA. | Verificar imagem, componentes e procedência a cada release. |
| MCP05, injeção de comandos | As quatro operações usam inteiros e aritmética local. | Limitar tamanho, concorrência e duração das requisições no ingresso. Não passar argumentos a shells. |
| MCP06, instruções maliciosas | Ferramentas atuais retornam números estruturados. | Ao adicionar conteúdo externo, tratá-lo como dado não confiável e exigir confirmação para ações sensíveis. |
| MCP07, autenticação | Dois fluxos reais. Testes locais rejeitam emissor, audiência, tenant, escopo ou função inadequados. | Validar revogação e rotação de chaves. Não encaminhar o token do MCP a outras APIs. |
| MCP08, auditoria | Auditoria da aplicação sem UPN, argumentos ou resultados. A sessão usa hash truncado. Log de acesso do Uvicorn desativado para evitar códigos na URL. | Restringir acesso e retenção dos identificadores e IPs. Conferir também logs do SDK e do proxy. |
| MCP09, servidores não gerenciados | Bind local de desenvolvimento e registro de teste separado. | Manter inventário de implantação, responsável e data de retirada. |
| MCP10, excesso de contexto | Respostas limitadas a operandos e resultado. | Antes de compartilhar estado, testar isolamento entre usuários, sessões e réplicas concorrentes. |

## Critérios para novas ferramentas

- Seguir a [orientação da Anthropic sobre ferramentas](https://www.anthropic.com/engineering/writing-tools-for-agents). Descrever quando usar cada operação, parâmetros e limites. Testar seleção da ferramenta por agentes, precisão dos resultados e recuperação de erros, inclusive divisão por zero. Os testes de protocolo não medem a escolha do agente.
- Aplicar [autorização MCP](https://modelcontextprotocol.io/specification/latest/basic/authorization) e [práticas de segurança MCP](https://modelcontextprotocol.io/specification/latest/basic/security_best_practices). Validar audiência por recurso, manter PKCE e consentimento por cliente e verificar a autorização na execução. Nunca tratar o ID de sessão como prova de identidade.
- Seguir as [regras de transporte](https://modelcontextprotocol.io/specification/latest/basic/transports) e as [orientações da Microsoft para registros](https://learn.microsoft.com/en-us/entra/identity-platform/security-best-practices-for-app-registration). Validar Origin, restringir proxies e URIs de retorno, exigir HTTPS público e testar a borda real antes da publicação.
