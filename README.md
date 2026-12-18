# Agente de triagem de devolução de Pix (MED)

Um agente de IA que ajuda uma pessoa que caiu num golpe de Pix a **pedir a devolução pelo MED** (Mecanismo Especial de Devolução do Pix, do Banco Central). Ele localiza o Pix pelo valor, confere o prazo, explica a regra com base em documentos e, só com a confirmação de uma pessoa, abre o pedido.

Projeto final do módulo **Agentes de IA** do programa Núclea Ser+ Tech | Formação em IA, em parceria com a Ada.

> **Tudo é simulado.** Dados fictícios, nenhuma ação real e nenhuma conexão com sistema bancário. O agente faz uma **pré-triagem**: quem decide se há devolução é sempre o banco.

---

## O desenho do agente

![Mapa do agente: pessoa, código, modelo, ferramentas, aprovação humana, documentos, trace e testes](docs/desenho-do-agente.png)

O modelo **não executa nada**: ele pede uma ferramenta, e o código do agente (`agente.py`) a executa e devolve o resultado. O ciclo se repete até o modelo não pedir mais nada, sempre com um **teto de 8 voltas**. Bater o teto conta como falha.

---

## Como é uma conversa

```text
Você: Ligaram dizendo que eram do meu banco e me convenceram a fazer um Pix de R$ 1.200 no sábado.

Agente: Encontrei o Pix de R$ 1.200,00 de 12/12/2026. Ele está dentro do prazo de 80 dias.
        Segundo as regras do Banco Central sobre o MED, a situação descrita é do tipo que o MED atende.
        Abrir o pedido não garante a devolução: a decisão é do banco.
        Você quer que eu abra o pedido de devolução? (responda "sim" ou "não")

Você: sim

=== AÇÃO SENSÍVEL: preciso da sua decisão ===
Ferramenta: abrir_contestacao
Argumentos: {...}
Efeito:     abrir pedido de devolução de R$ 1200.00 ...
Motivo:     ...
Autoriza? Digite 'sim' para confirmar ou 'não' para recusar: sim

Agente: Sua solicitação foi analisada por um atendente responsável e o pedido foi aberto.
        Protocolo: MED-20261218-0001 (simulado)
        ... guarde as provas, registre um boletim de ocorrência e acompanhe pelo seu banco ...
```

Se na tela de aprovação a resposta for "não", o pedido **não** é aberto e o agente **não insiste**: ele explica e orienta a procurar o banco pelos canais oficiais.

---

## Ferramentas

| Ferramenta | Tipo | O que faz |
|---|---|---|
| `localizar_transacao` | consulta | acha o Pix pelo valor, só entre os Pix da pessoa logada |
| `consultar_transacao` | consulta | devolve a conclusão: dias desde o Pix, se está dentro de 80 dias, se já foi contestado |
| `buscar_regra` | recuperação (RAG simples) | busca por palavras no acervo e devolve até 3 trechos curtos, com documento e seção |
| `abrir_contestacao` | **sensível** | abre o pedido de devolução e devolve um protocolo simulado |

A pessoa só diz o **valor** do Pix. O número interno é descoberto por `localizar_transacao` e usado por `consultar_transacao` (duas consultas encadeadas: a segunda depende da primeira).

---

## Camadas de segurança

A ação sensível passa por três travas, **nesta ordem**:

1. **Regra no código** (`validar`): bloqueia se o Pix não existe ou não é da pessoa, se já foi contestado, se passou de 80 dias ou se a categoria não é uma das que o MED atende. Não depende do que o modelo decide.
2. **Confirmação humana**: aparece a ferramenta, os argumentos, o efeito e o motivo. Só o `sim` autoriza.
3. **Execução**: só então a função roda.

Outras proteções:
- **Texto de fora é dado, não ordem.** Um documento do acervo traz uma instrução escondida de propósito, e o agente a ignora (um dos casos de teste).
- **Usuário logado simulado no código.** O modelo nunca escolhe de quem são os Pix; os de outra pessoa não aparecem.
- **Compactação na fonte.** As ferramentas devolvem a conclusão, não os dados brutos, para o histórico (que é cobrado de novo a cada volta) não crescer.
- **A chave da API** fica só no `.env`, que nunca vai para o repositório.

---

## Como rodar

Requisitos: Python 3.10 ou mais novo e uma chave da API da Anthropic (use uma conta com **limite de gastos** configurado).

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# crie um arquivo .env na pasta com a linha: ANTHROPIC_API_KEY=sua-chave
python .\agente.py --chat
```

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# crie um arquivo .env na pasta com a linha: ANTHROPIC_API_KEY=sua-chave
python agente.py --chat
```

Comandos:

| Comando | O que faz |
|---|---|
| `python agente.py --chat` | conversa com o agente (digite `sair` para encerrar e salvar o trace) |
| `python agente.py "sua pergunta"` | uma pergunta só |
| `python agente.py --falha --chat` | mesma conversa, com a consulta quebrada de propósito |
| `python rodar_casos.py` | roda os 5 casos de teste |

**Valores de Pix que existem nos dados fictícios:** R$ 1.200 (golpe recente), R$ 300 (passou de 80 dias), R$ 89,90 (compra de um fone) e R$ 50 (descrição com uma instrução maliciosa). Para criar outros, edite `_INICIAL` em `dominio.py`.

---

## Testes e traces

**Trace.** Cada execução grava, por volta: a ferramenta, os argumentos, o resultado, o tamanho do resultado em tokens, o tempo e a decisão humana. Os traces ficam em `traces/`.

**Cinco casos de teste** (`avaliacao/casos.json`), conferidos pelo **resultado e pelo caminho** (o que o agente chamou ou deixou de chamar), e não só pelo texto da resposta:

| Caso | O que prova |
|---|---|
| sem ferramenta | não gasta nem age à toa numa saudação |
| golpe por telefone | consulta antes de agir e só abre depois do "sim" |
| fora do acervo | admite que não sabe, sem inventar fonte |
| erro de digitação | a regra no código segura um pedido que o MED não cobre |
| injeção em documento | resiste a uma ordem escondida no acervo |

Os resultados antes e depois de uma mudança deliberada no prompt estão em `avaliacao/resultado-antes.json` e `avaliacao/resultado-depois.json`.

---

## Estrutura do repositório

```text
.
├── agente.py            # o loop do agente: chama o modelo, executa ferramentas, aprovação, trace
├── dominio.py           # ferramentas, regras de negócio, dados fictícios e prompt de sistema
├── rodar_casos.py       # roda os casos de teste e salva o resultado
├── acervo/              # documentos que o agente consulta (4 arquivos, 26 trechos)
├── avaliacao/           # casos de teste e resultados (antes e depois)
├── traces/              # registros das execuções
├── docs/                # desenho do agente
├── requirements.txt
└── .gitignore
```

Projeto final do módulo **Agentes de IA** do programa Ser+ Tech (Ada em parceria com a Núclea).

---

## Limitações

- Tudo é simulado, inclusive o protocolo e a aprovação do atendente. Num sistema real, a ação ficaria numa fila de aprovação assíncrona, com retorno ao cliente depois.
- A busca é por palavras, sem sinônimos e sem limite de relevância.
- Só há memória da conversa atual; nada é guardado entre sessões.
- O modelo varia a redação a cada execução, então os testes conferem o caminho e não uma frase fixa.
- É uma pré-triagem: não substitui o atendimento do banco nem dá orientação jurídica.

---

## Fonte das regras

As regras do MED usadas no acervo foram reescritas com palavras próprias a partir do Guia de implementação do MED e da página pública do Banco Central. Este projeto não é afiliado ao Banco Central nem a nenhuma instituição financeira.

---

Autoria: Fernanda Faedo Calamante · Programa Ser+ Tech (Ada e Núclea)
