# 📚 Assistente RAG

**Assistente de perguntas e respostas sobre documentos, que cita as fontes e avisa quando não sabe.** Você envia PDFs, TXTs ou arquivos Markdown, faz uma pergunta, e o sistema busca os trechos relevantes, responde usando só esses trechos e mostra de onde tirou cada informação. Quando a resposta não está nos documentos, ele diz isso em vez de inventar.

🔗 **[Testar a aplicação](https://assistente-rag.streamlit.app/)** (funciona sem chave de API; para respostas geradas pelo Gemini, cole sua chave na barra lateral)

> ⏳ O app está no plano gratuito do Streamlit e "dorme" quando fica sem uso. Se aparecer a tela de ativação, clique no botão e aguarde cerca de 1 minuto.

![CI](https://github.com/Muale-0/assistente-rag/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python_3.12-3776AB?style=flat&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gemini-8E75B2?style=flat&logo=googlegemini&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=flat&logo=pytest&logoColor=white)

## Telas

| Resposta com a fonte citada | Recusa quando não há evidência |
| --- | --- |
| ![Resposta sobre roubo de notebook citando o trecho do manual de segurança](docs/resposta.png) | ![Pergunta sem resposta nos documentos e a tabela da busca](docs/recusa.png) |

**Avaliação automática dentro do app**

![Tabela com as métricas da avaliação e os erros encontrados](docs/avaliacao.png)

## Por que este projeto

Em sistemas de IA generativa, o problema mais comum é a "alucinação": o modelo responde com segurança algo que não está em lugar nenhum. Este projeto ataca isso de três formas:

1. **Resposta só com base nos documentos (RAG).** O modelo recebe apenas os trechos encontrados pela busca e precisa citar o trecho de cada informação.
2. **Recusa em duas camadas.** Se a busca não encontra um trecho que cubra a pergunta, o sistema recusa sem nem chamar o modelo. Se chama, o modelo é instruído a responder `NAO_ENCONTRADO` quando os trechos não bastam.
3. **Avaliação com gabarito.** Um conjunto de 43 perguntas, incluindo 10 sem resposta nos documentos, mede a busca e a recusa a cada mudança no código.

## Como funciona

```mermaid
flowchart LR
    A[Documentos<br>PDF, TXT, MD] --> B[Divisão em trechos<br>por seção ou janela]
    B --> C[Índice BM25]
    P[Pergunta] --> C
    C --> D{Melhor trecho cobre<br>≥ 50% da pergunta?}
    D -- não --> R[Recusa:<br>não encontrei]
    D -- sim --> E{Gemini<br>disponível?}
    E -- sim --> F[Gemini responde só com os<br>trechos e cita as fontes]
    E -- não --> G[Resposta extrativa:<br>frases mais relevantes]
    F -- NAO_ENCONTRADO --> R
    F -- falha da API --> G
    G -- nenhuma frase relevante --> R
    F --> S[Resposta + fontes]
    G --> S
```

- **Divisão em trechos:** cada seção `##` de um Markdown vira um trecho, e seções longas são subdivididas. TXTs e PDFs são divididos em janelas de até 900 caracteres; quando o texto tem parágrafos, o último parágrafo de uma janela se repete na próxima, para não cortar o contexto; no PDF, cada trecho guarda o número da página.
- **Busca:** BM25 implementado do zero, com normalização para português: acentos, palavras vazias e um radical simples que junta "roubado" e "roubo", "despesas" e "despesa", sem juntar "férias" e "feriado". A lista de palavras vazias é genérica, sem termos da empresa de demonstração, para não ajustar a busca ao gabarito.
- **Cobertura da pergunta:** quanto dos termos da pergunta aparece no melhor trecho, pesado pela raridade de cada termo. Um termo que não existe em nenhum documento (como "CEO") pesa muito e derruba a cobertura.
- **Geração:** com chave, o Gemini responde com temperatura baixa, citando `[1]`, `[2]`... Citações agrupadas como `[1, 2]` ou `[1-3]` são separadas, citações para trechos inexistentes são removidas, e as fontes mostradas são só as citadas. Os trechos vão entre marcadores `<trecho>`, e o modelo é instruído a tratá-los como dados, não como instruções. Isso reduz, mas não elimina, o risco de um documento tentar dar ordens ao modelo.
- **Chave de API:** o app publicado nunca usa uma chave guardada no servidor. Sem a chave do próprio visitante, ele roda no modo offline. O modelo padrão é `gemini-3.8-flash` e pode ser trocado na barra lateral ou pela variável `GEMINI_MODEL`.
- **Modo offline:** sem chave ou se a API falhar, o sistema monta uma resposta extrativa com as frases mais relevantes dos trechos, também com citação.

## Resultados da avaliação

Modo offline (busca BM25 + resposta extrativa), rodado com `python avaliar.py`:

| Métrica | Resultado |
| --- | --- |
| Perguntas avaliadas | 43 (33 com resposta, 10 sem resposta) |
| Trecho certo em 1º lugar (acerto@1) | 91% |
| Trecho certo entre os 3 primeiros (acerto@3) | 94% |
| MRR | 0,92 |
| Recusou quando não havia resposta | 90% |
| Respondeu quando havia resposta | 79% |
| Acerto geral | 81% |

**A escolha do limite de recusa** é uma troca entre recusar demais e responder sem evidência. Testei vários valores no mesmo gabarito:

| Cobertura mínima | Recusou corretamente | Respondeu quando devia | Acerto geral |
| --- | --- | --- | --- |
| 0,30 | 60% | 91% | 79% |
| 0,40 | 80% | 82% | 81% |
| **0,50 (escolhido)** | **90%** | **79%** | **81%** |
| 0,55 | 100% | 70% | 77% |
| 0,70 | 100% | 45% | 58% |

Escolhi 0,50 porque, num assistente de documentos, responder algo sem evidência é pior do que pedir para reformular a pergunta.

**Limitações conhecidas**
- **A maior parte dos erros é excesso de cautela, não busca errada.** Em 5 das 7 perguntas recusadas, o trecho certo ficou em 1º lugar, mas cobria pouco da pergunta: "vender parte das férias" encontra "Abono pecuniário", mas "vender" não aparece no texto. As outras 2 são falhas de busca por sinônimo: "faculdade" não encontra "graduação", e "fora do Brasil" não encontra "exterior".
- **Uma busca semântica com embeddings** resolveria boa parte desses casos, porque compara significados e não só palavras.
- **"Qual o salário do CEO?" passa pela primeira camada,** porque "salário" aparece no trecho do auxílio home office. No modo offline, ele responde com esse trecho fora do assunto. Com o Gemini, a instrução é recusar quando o trecho não responde à pergunta, mas não registrei uma avaliação completa com o Gemini neste repositório.
- **O limite foi escolhido no mesmo gabarito em que é medido,** sem um conjunto separado de validação. Os números servem para comparar versões do sistema, não como garantia em outros documentos.

## Como executar

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

streamlit run app.py                                 # interface web

python perguntar.py "Quantos dias de férias eu tenho?"
python perguntar.py "Qual o prazo do reembolso?" --pasta caminho/para/seus/documentos

python avaliar.py                                    # avaliação no modo offline (não usa a API)
```

Para usar o Gemini, gere uma chave gratuita em [aistudio.google.com/apikey](https://aistudio.google.com/apikey) e defina `GEMINI_API_KEY` (ou cole a chave na barra lateral do app). Com a chave configurada, `python avaliar.py --gemini` avalia o modo com o modelo.

## Testes e integração contínua

```bash
pip install pytest
pytest
```

São 38 testes que cobrem:
- a normalização do texto, incluindo números e casos que não podem ser juntados, como "férias" e "feriado";
- a leitura de documentos: Markdown com e sem seções, seções longas, TXT sem linhas em branco, BOM, PDF corrompido, arquivo vazio, formato não suportado e pasta com arquivo inválido;
- as duas camadas de recusa e as variações do marcador de recusa;
- a separação, a validação e a renumeração das citações;
- a troca para o modo offline quando a API falha, com um Gemini falso, sem chamar a API;
- a garantia de que o modo offline nunca usa a chave do ambiente;
- uma trava de qualidade: se uma mudança derrubar as métricas do gabarito, o teste falha.

A cada push na branch `main` e em cada pull request, o **GitHub Actions** roda os testes e a avaliação.

## Estrutura

```
app.py                interface Streamlit (perguntas e avaliação)
perguntar.py          perguntas pelo terminal
avaliar.py            avaliação pelo terminal
rag/
  texto.py            normalização em português
  documentos.py       leitura de PDF/TXT/MD e divisão em trechos
  busca.py            BM25 e cobertura da pergunta
  assistente.py       pipeline: busca, recusa, geração e citações
  llm.py              cliente do Gemini
  avaliacao.py        métricas (acerto@k, MRR, recusa)
dados/nimbus/         manual de demonstração (empresa fictícia)
avaliacao/            gabarito de perguntas
tests/                testes automatizados
```

## Próximos passos

- Busca híbrida: somar embeddings (busca semântica) ao BM25 para resolver os sinônimos.
- Separar o gabarito em validação e teste.
- Registrar uma avaliação completa com o Gemini e medir também a qualidade do texto gerado, não só a busca e a recusa.

## Sobre os documentos de demonstração

A **Nimbus Tech é uma empresa fictícia**. O manual em `dados/nimbus/` foi escrito só para demonstrar o projeto; qualquer semelhança com políticas reais é coincidência.

## Autor

**Murilo Martins de Campos** · [GitHub](https://github.com/Muale-0) · [LinkedIn](https://www.linkedin.com/in/murilo-martins-de-campos-573727410/) · [Portfólio](https://muale-0.github.io)
