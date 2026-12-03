# 🌳 Motor de Autocomplete com Radix Tree

Motor de busca e preenchimento automático em tempo real construído com **Radix Tree (Patricia Trie)** em Python, API em **FastAPI** e interface minimalista inspirada na barra de pesquisa do Windows 11.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat&logo=fastapi&logoColor=white)
![Frontend](https://img.shields.io/badge/Frontend-HTML%20%7C%20CSS%20%7C%20JS-F7DF1E?style=flat&logo=javascript&logoColor=black)

---

## ✨ Funcionalidades

* **Compressão em Radix Tree (Patricia Trie):** funde cadeias longas de nós sem ramificações em arestas únicas e utiliza `__slots__` para reduzir drasticamente o consumo de memória RAM em dicionários com centenas de milhares de termos.
* **Cache Top-K por nó:** cada nó armazena as sugestões mais relevantes de sua subárvore, garantindo buscas exatas em tempo $O(L)$ (proporcional apenas ao tamanho do termo digitado).
* **Tolerância a erros de digitação (Fuzzy Search):** utiliza o algoritmo de **Damerau-Levenshtein** para sugerir correções em casos de letras trocadas, omitidas ou extras (ex.: `"computdor"` → `"computador"`).
* **Busca no meio da frase:** indexa sufixos a partir de espaços e hífens, permitindo encontrar termos internos em nomes compostos (ex.: `"chuva"` → `"guarda-chuva"`).
* **Normalização inteligente:** ignora diferenças entre maiúsculas, minúsculas e acentuação via decomposição Unicode (`NFKD`).
* **Aprendizado por cliques:** ao selecionar uma sugestão, seu peso é incrementado dinamicamente para subir no ranking das próximas buscas.
* **Interface responsiva e acessível:** barra estilo cápsula translúcida com *debounce* (120 ms), destaque do trecho correspondente, navegação completa por teclado (`↑`, `↓`, `Enter`, `Esc`) e métricas em tempo real de latência e compressão da árvore.

---

## 🧠 Como Funciona por Baixo dos Panos

| Técnica | Papel no Sistema | Benefício |
| :--- | :--- | :--- |
| **Radix Tree** | Comprime sequências de caracteres únicos em um único nó | Menos nós na RAM e menos saltos de ponteiro |
| **Top-K Cache** | Mantém as melhores sugestões pré-ordenadas em cada nó | Elimina varreduras (DFS) em buscas exatas |
| **Indexação de Sufixos** | Insere cada palavra de frases ou termos com hífen na árvore | Permite busca parcial sem perder performance |
| **Damerau-Levenshtein** | Calcula distância de edição com suporte a transposição | Corrige erros comuns de digitação automaticamente |

---

## 📁 Estrutura do Projeto

```text
autocomplete-mvp/
├── main.py          # Implementação da Radix Tree e endpoints FastAPI
├── index.html       # Interface de busca com debounce e navegação por teclado
├── palavras.txt     # Dicionário de palavras/frases (opcional, 1 item por linha)
└── README.md
```

---

## 🚀 Como Executar

### 1. Pré-requisitos
* **Python 3.10+** instalado.

### 2. Instale as dependências
No terminal, dentro da pasta do projeto, execute:

```bash
pip install fastapi uvicorn
```

### 3. (Opcional) Adicione seu dicionário
Coloque um arquivo **`palavras.txt`** em UTF-8 na raiz do projeto (uma palavra ou frase por linha). O carregador aceita dois formatos:

```text
computador
guarda-chuva
Notebook Gamer Dell;50
Celular Samsung Galaxy;85
```

> Caso o arquivo `palavras.txt` não exista, o sistema carrega automaticamente uma lista de exemplos em memória.

### 4. Inicie o servidor
```bash
python -m uvicorn main:app --reload
```

*(No Windows, caso `python` não esteja no PATH, utilize `py -m uvicorn main:app --reload`.)*

O servidor ficará disponível em `http://127.0.0.1:8000` e a documentação interativa (Swagger) em `http://127.0.0.1:8000/docs`.

### 5. Abra a interface
Abra o arquivo **`index.html`** diretamente no navegador e comece a digitar.

---

## 🔌 Endpoints da API

### `GET /autocomplete`
Retorna sugestões ordenadas por relevância e tipo de correspondência (`exact`, `partial` ou `fuzzy`).

**Parâmetros de query:**
* `q` *(string)*: termo digitado pelo usuário.
* `limit` *(int, padrão: 10)*: número máximo de sugestões retornadas.

**Exemplo de resposta:**
```json
{
  "query": "computdor",
  "suggestions": [
    {
      "text": "computador",
      "weight": 35,
      "distance": 1,
      "match_type": "fuzzy"
    }
  ],
  "time_ms": 1.842,
  "stats": {
    "total_words": 261798,
    "radix_nodes": 318420,
    "uncompressed_nodes": 792150,
    "compression_pct": 59.8
  }
}
```

### `POST /select`
Incrementa o peso de um termo existente ou cadastra um novo termo em tempo real na Radix Tree.

**Corpo da requisição (JSON):**
```json
{
  "word": "Notebook Gamer Dell",
  "weight": 5
}
```

---

## ⌨️ Atalhos de Teclado

* **`↑` / `↓`**: navega entre as sugestões.
* **`Enter`**: seleciona o item destacado e aumenta sua relevância.
* **`Esc`**: limpa o campo de busca e fecha a lista.

---

## 🗺️ Próximos Passos

* [ ] Persistência dos pesos de relevância com **SQLite** para manter o ranking após reiniciar o servidor.
* [ ] Exportação e recarga rápida do índice serializado para reduzir o tempo de *warm-up*.
* [ ] Containerização com **Docker** para deploy simplificado.