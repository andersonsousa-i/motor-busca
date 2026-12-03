import os
import re
import time
import unicodedata
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

def normalize(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


class RadixNode:
    __slots__ = ("edge", "children", "top")

    def __init__(self, edge: str = ""):
        self.edge = edge
        self.children = {}  # primeiro caractere -> RadixNode
        self.top = []       # [(original_text, weight), ...]


class RadixAutocomplete:
    def __init__(self, top_k: int = 10):
        self.root = RadixNode()
        self.top_k = top_k
        self.items = {}              # clean_full -> [original_text, weight]
        self.radix_nodes = 0         # nós reais na Radix Tree
        self.uncompressed_nodes = 0  # nós que uma Trie comum teria

    def _update_top(self, node: RadixNode, word: str, weight: int):
        # Atalho O(1) para carregamento em massa
        if len(node.top) >= self.top_k and weight <= node.top[-1][1]:
            return

        filtered = [item for item in node.top if item[0] != word]
        filtered.append((word, weight))
        filtered.sort(key=lambda x: x[1], reverse=True)
        node.top = filtered[:self.top_k]

    def _insert_token(self, token: str, original_text: str, weight: int):
        if not token:
            return

        node = self.root
        path = []
        remaining = token

        while remaining:
            first_char = remaining[0]
            child = node.children.get(first_char)

            if child is None:
                # Cria novo nó comprimido com todo o restante da string
                new_node = RadixNode(remaining)
                node.children[first_char] = new_node
                self.radix_nodes += 1
                self.uncompressed_nodes += len(remaining)
                path.append(new_node)
                break

            # Calcula maior prefixo comum entre 'remaining' e 'child.edge'
            edge = child.edge
            max_len = min(len(remaining), len(edge))
            lcp = 0
            while lcp < max_len and remaining[lcp] == edge[lcp]:
                lcp += 1

            if lcp == len(edge):
                # Aresta casou inteira: continua descendo
                path.append(child)
                node = child
                remaining = remaining[lcp:]
            else:
                # Divide a aresta existente no ponto de divergência
                split_node = RadixNode(edge[:lcp])
                split_node.top = list(child.top)

                child.edge = edge[lcp:]
                split_node.children[child.edge[0]] = child
                node.children[first_char] = split_node
                self.radix_nodes += 1

                path.append(split_node)
                remaining = remaining[lcp:]

                if remaining:
                    new_leaf = RadixNode(remaining)
                    split_node.children[remaining[0]] = new_leaf
                    self.radix_nodes += 1
                    self.uncompressed_nodes += len(remaining)
                    path.append(new_leaf)
                break

        for curr in path:
            self._update_top(curr, original_text, weight)

    def insert(self, text: str, weight: int = 1):
        original = text.strip()
        clean_full = normalize(original)
        if not clean_full:
            return

        if clean_full in self.items:
            self.items[clean_full][1] += weight
            final_text, final_weight = self.items[clean_full]
        else:
            self.items[clean_full] = [original, weight]
            final_text, final_weight = original, weight

        # Item 4: Indexa a frase inteira + sufixos de cada palavra (espaço ou hífen)
        tokens_to_index = [clean_full]
        for match in re.finditer(r"[\s\-]+", clean_full):
            suffix = clean_full[match.end():]
            if suffix:
                tokens_to_index.append(suffix)
            if len(tokens_to_index) >= 6:
                break

        for token in tokens_to_index:
            self._insert_token(token, final_text, final_weight)

    def exact_search(self, clean_query: str, limit: int = 8):
        node = self.root
        remaining = clean_query

        while remaining:
            child = node.children.get(remaining[0])
            if child is None:
                return []

            edge = child.edge
            if remaining.startswith(edge):
                node = child
                remaining = remaining[len(edge):]
            elif edge.startswith(remaining):
                node = child
                remaining = ""
            else:
                return []

        return [(text, weight, 0) for text, weight in node.top[:limit]]

    def fuzzy_search(self, clean_query: str, limit: int = 8, max_dist: int = 1, exclude: set = None):
        if exclude is None:
            exclude = set()
        q_len = len(clean_query)
        if q_len < 3:
            return []

        candidates = {}  # original_text -> (best_dist, weight)
        visited = 0
        max_visits = 20000

        def dfs(node: RadixNode, prev_row, curr_row, prev_char: str):
            nonlocal visited
            if visited >= max_visits:
                return
            visited += 1

            best_edge_dist = max_dist + 1
            p_row = prev_row
            c_row = curr_row
            p_char = prev_char

            for ch in node.edge:
                new_row = [c_row[0] + 1]
                row_min = new_row[0]

                for j in range(1, q_len + 1):
                    cost = 0 if ch == clean_query[j - 1] else 1
                    val = c_row[j] + 1          # deleção
                    ins = new_row[j - 1] + 1    # inserção
                    sub = c_row[j - 1] + cost   # substituição
                    if ins < val:
                        val = ins
                    if sub < val:
                        val = sub

                    # Transposição de letras adjacentes (Damerau-Levenshtein)
                    if (
                        p_row is not None
                        and j >= 2
                        and ch == clean_query[j - 2]
                        and p_char == clean_query[j - 1]
                    ):
                        trans = p_row[j - 2] + 1
                        if trans < val:
                            val = trans

                    new_row.append(val)
                    if val < row_min:
                        row_min = val

                if new_row[q_len] < best_edge_dist:
                    best_edge_dist = new_row[q_len]

                p_row = c_row
                c_row = new_row
                p_char = ch

                if row_min > max_dist + 1:
                    return

            if best_edge_dist <= max_dist:
                for text, weight in node.top:
                    if text in exclude:
                        continue
                    old = candidates.get(text)
                    if old is None or best_edge_dist < old[0] or (best_edge_dist == old[0] and weight > old[1]):
                        candidates[text] = (best_edge_dist, weight)
                if best_edge_dist <= 1:
                    return

            if min(c_row) <= max_dist:
                for child in node.children.values():
                    dfs(child, p_row, c_row, p_char)

        init_row = list(range(q_len + 1))
        first_char = clean_query[0]
        root_children = sorted(
            self.root.children.items(),
            key=lambda kv: 0 if kv[0] == first_char else 1
        )

        for _, child in root_children:
            dfs(child, None, init_row, "")

        ranked = sorted(candidates.items(), key=lambda item: (item[1][0], -item[1][1]))
        return [(text, weight, dist) for text, (dist, weight) in ranked[:limit]]

    def search(self, query: str, limit: int = 8):
        clean_query = normalize(query)
        if not clean_query:
            return []

        results = []
        seen = set()

        # 1. Busca exata (prefixo ou termo no meio da frase)
        exact_matches = self.exact_search(clean_query, limit)
        for text, weight, dist in exact_matches:
            seen.add(text)
            clean_text = normalize(text)
            match_type = "exact" if clean_text.startswith(clean_query) else "partial"
            results.append({
                "text": text,
                "weight": weight,
                "distance": dist,
                "match_type": match_type
            })

        # 2. Busca aproximada (Fuzzy) se faltarem sugestões
        if len(results) < limit and len(clean_query) >= 3:
            max_dist = 1 if len(clean_query) <= 5 else 2
            fuzzy_matches = self.fuzzy_search(
                clean_query,
                limit=limit - len(results),
                max_dist=max_dist,
                exclude=seen
            )
            for text, weight, dist in fuzzy_matches:
                results.append({
                    "text": text,
                    "weight": weight,
                    "distance": dist,
                    "match_type": "fuzzy"
                })

        return results

    def stats(self):
        savings = 0.0
        if self.uncompressed_nodes > 0:
            savings = (1 - (self.radix_nodes / self.uncompressed_nodes)) * 100
        return {
            "total_words": len(self.items),
            "radix_nodes": self.radix_nodes,
            "uncompressed_nodes": self.uncompressed_nodes,
            "compression_pct": round(savings, 1)
        }


# --- Inicialização da API ---
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = RadixAutocomplete(top_k=10)

def load_dictionary(filepath: str = "palavras.txt"):
    if not os.path.exists(filepath):
        print(f"[AVISO] '{filepath}' não encontrado. Carregando exemplos.")
        samples = [
            ("Notebook Gamer Dell", 50),
            ("Celular Samsung Galaxy", 45),
            ("Configurações do Sistema", 40),
            ("Guarda-Chuva Automático", 20),
            ("Computador Desktop", 35),
        ]
        for w, p in samples:
            engine.insert(w, p)
        return

    start = time.perf_counter()
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if ";" in line:
                word, raw_weight = line.split(";", 1)
                weight = int(raw_weight) if raw_weight.isdigit() else 1
            else:
                word, weight = line, 1
            engine.insert(word, weight)

    elapsed = time.perf_counter() - start
    st = engine.stats()
    print(
        f"[OK] {st['total_words']:,} termos carregados em {elapsed:.2f}s | "
        f"Radix Tree: {st['radix_nodes']:,} nós (economia de {st['compression_pct']}% vs Trie comum)."
    )

load_dictionary("palavras.txt")


class WordIn(BaseModel):
    word: str
    weight: int = 5


@app.get("/autocomplete")
def get_suggestions(q: str = "", limit: int = 10):
    start = time.perf_counter()
    suggestions = engine.search(q, limit)
    elapsed_ms = (time.perf_counter() - start) * 1000
    return {
        "query": q,
        "suggestions": suggestions,
        "time_ms": round(elapsed_ms, 3),
        "stats": engine.stats()
    }


@app.post("/select")
def boost_word(item: WordIn):
    engine.insert(item.word, weight=item.weight)
    return {"status": "ok", "boosted": item.word, "stats": engine.stats()}