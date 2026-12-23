"""V9 typed program memory.

Structure is exact in the sidecar. Embeddings are *not* assumed lossless: each instance of
a legal action can separately consult the executable rule's operand/condition/target tokens.
The kernel owns truth & legality; no hypothetical outcome, deck order or identity embedding.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.checkpoint import checkpoint

SCHEMA = "reshadow.v9.rule-tree/2"


@dataclass
class RuleProgram:
    alphabet: torch.Tensor
    lengths: torch.Tensor
    labels: torch.Tensor
    levels: list
    root: torch.Tensor
    pages: torch.Tensor
    links: torch.Tensor
    card_sources: torch.Tensor
    digest: str

    def to(self, device):
        return RuleProgram(self.alphabet.to(device), self.lengths.to(device), self.labels.to(device),
                           [(a.to(device), b.to(device)) for a, b in self.levels], self.root.to(device),
                           self.pages.to(device), self.links.to(device), self.card_sources.to(device), self.digest)

    @classmethod
    def read(cls, path: Path, digest: str, count: int, device="cpu"):
        """Compile the child-before-parent forest; raw ids are consumed only as join keys."""
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if (raw.get("Schema") != SCHEMA or raw.get("RulesDigest") != digest
                or not raw.get("StructurallyComplete") or raw["Unknown"] or raw["UnresolvedCardReferences"]):
            raise ValueError("refuse incomplete, unversioned or mismatched V9 rule tree")
        ops = raw["Operators"]
        if len(ops) != count or [v["Rule"] for v in ops] != list(range(count)):
            raise ValueError("operator binding mismatch")
        defs = {d["Ref"]: d for d in raw["Definitions"]}
        if len(defs) != len(raw["Definitions"]) or any(not isinstance(r, int) or r < 0 for r in defs):
            raise ValueError("duplicate or invalid canonical definition")
        refs = {ref: i for i, ref in enumerate(defs)}
        vocabulary, labels, adjacency, heights, link = {}, [], [], [], []

        def token(s):
            return vocabulary.setdefault(s, len(vocabulary))

        def append(kind, value, children):
            if kind == "Unknown" or kind == "UnresolvedName":
                raise ValueError("unrecognized V9 node")
            i = len(labels)
            if any(c < 0 or c >= i for _, _, c in children):
                raise ValueError("invalid child or structural cycle")
            if kind == "Sequence" and [(k, j) for k, j, _ in children] != [("Item", j) for j in range(len(children))]:
                raise ValueError("sequence ordinals do not roundtrip")
            if len(set((k, j) for k, j, _ in children)) != len(children):
                raise ValueError("duplicate field binding")
            if kind == "CardRef":
                ref = int(value)
                if ref >= 0 and ref not in refs:
                    raise ValueError("dangling card reference")
                if ref >= 0:
                    link.append((i, refs[ref]))
                value = "linked" if ref >= 0 else "none"
            labels.append(token("node:" + kind + "=" + value))
            adjacency.append([(token("role:" + k + ":" + str(j)), c) for k, j, c in children])
            heights.append(max((heights[c] for _, _, c in children), default=-1) + 1)
            return i

        roles = ("Abilities", "Filter", "Condition", "Variants", "Names", "Traits",
                 "Clan", "Kind", "BaseStats", "EvoStats", "Keywords", "Counters",
                 "Crest", "Faith", "AlternateForms", "IsToken")
        for node in raw["Nodes"]:
            edges = [(e["Role"], e["Ordinal"], e["Child"]) for e in node["Children"]]
            if node["Type"] == "EmbeddedCard" and sorted((k, j) for k, j, _ in edges) != sorted((k, 0) for k in roles):
                raise ValueError("incomplete embedded face")
            append(node["Type"], node["Scalar"], edges)
        definition_nodes = {}
        for r, v in defs.items():
            if set(v) != {"Ref", *roles}:
                raise ValueError("incomplete or unversioned canonical card face")
            definition_nodes[r] = append("Definition", "", [(k, 0, v[k]) for k in roles])
        roots, src, pages = [], [], []
        for op in ops:
            children = [(k, 0, op[k]) for k in ("Expanded", "Filter", "Dependencies", "Trigger", "Quota")]
            for key in ("DefinitionRef", "VariantRef"):
                ref = op[key]
                if ref >= 0:
                    if ref not in refs:
                        raise ValueError("missing operator definition")
                    children.append((key, 0, definition_nodes[ref]))
                    if key == "DefinitionRef":
                        src.append((refs[ref], op["Rule"]))
            idx = append("Operator", "", children)
            roots.append(idx)
            seen, todo = set(), [idx]
            while todo:
                n = todo.pop()
                if n not in seen:
                    seen.add(n)
                    todo.extend(child for _, child in adjacency[n])
            pages.append(sorted(seen))

        def ids(v):
            return torch.tensor(v, device=device, dtype=torch.long)

        # Positions within the folded bank, not trainable node numbers.
        order = sorted(range(len(labels)), key=heights.__getitem__)
        bank = {node: i for i, node in enumerate(order)}
        levels = []
        for depth in range(max(heights) + 1):
            group = [n for n in order if heights[n] == depth]
            edges = [(j, bank[c], role) for j, n in enumerate(group) for role, c in adjacency[n]]
            levels.append((ids(group), ids(edges).reshape(-1, 3)))
        cap = max(map(len, pages))
        pg = ids([[bank[n] for n in nodes] + [-1] * (cap - len(nodes)) for nodes in pages])
        # No fixed vocabulary cap, hashing, clipped constants or index embedding. Text here is
        # limited to types, roles and semantic atom names, never card names or source text.
        seq = [list(s.encode("utf-8")) for s in vocabulary]
        max_len = max(map(len, seq))
        alphabet = ids([[b + 1 for b in row] + [0] * (max_len - len(row)) for row in seq])
        return cls(alphabet, ids([len(x) for x in seq]), ids(labels), levels, ids([bank[n] for n in roots]),
                   pg, ids(link).reshape(-1, 2), ids(src).reshape(-1, 2), digest)


class RuleInterpreter(nn.Module):
    """Compose expression DAGs to their actual depth and expose every retained node to actions."""
    def __init__(self, rule_dim: int, state_dim: int):
        super().__init__()
        width = min(48, rule_dim)
        self.width = width
        self.byte = nn.Embedding(257, 16, padding_idx=0)
        self.word = nn.GRU(16, width, batch_first=True)
        self.identity = nn.Linear(rule_dim, width, bias=False)
        self.edge = nn.Sequential(nn.Linear(width * 2, width * 2), nn.SiLU(), nn.Linear(width * 2, width))
        self.fold = nn.GRUCell(width, width)
        self.norm = nn.LayerNorm(width)
        self.to_rule = nn.Linear(width, rule_dim, bias=False)
        self.question = nn.Linear(state_dim * 2, width)
        self.key = nn.Linear(width, width, bias=False)
        self.value = nn.Linear(width, width, bias=False)
        self.readout = nn.Linear(width * 2, state_dim, bias=False)
        self.entity_readout = nn.Linear(width, state_dim, bias=False)

    def compile(self, graph: RuleProgram, base: torch.Tensor):
        if graph is None:
            raise ValueError("rule_tree_v1 checkpoint requires its verified rule program")
        if graph.root.numel() != base.size(0):
            raise ValueError("rule program does not match active rule graph")
        output, _ = self.word(self.byte(graph.alphabet))
        codebook = output[torch.arange(output.shape[0], device=output.device), graph.lengths-1]
        tokens = codebook[graph.labels]
        # Resolve references against unexpanded semantics first. This breaks cycles without
        # treating local card slots as numerical features. Reordering a table is immaterial.
        if graph.links.numel() and graph.card_sources.numel():
            cards, rules = graph.card_sources.unbind(1)
            aliases, targets = graph.links.unbind(1)
            src = self.identity(base[rules]).to(tokens.dtype)
            # References are compact and bounded by the number of definition nodes.
            sums = tokens.new_zeros(tokens.shape).index_add(0, cards, src)
            sizes = tokens.new_zeros((len(tokens), 1)).index_add(0, cards, tokens.new_ones((len(cards), 1)))
            tokens = tokens.index_add(0, aliases, sums[targets] / sizes[targets].clamp_min(1))
        blocks = []
        for group, edges in graph.levels:
            parent = tokens[group]
            if edges.numel():
                owner, child, relation = edges.unbind(1)
                bank = torch.cat(blocks, dim=0)
                # Nonlinear binding BEFORE aggregation distinguishes lhs/rhs, then/else, sequence order.
                msg = self.edge(torch.cat((bank[child], codebook[relation]), dim=-1)).to(parent.dtype)
                agg = torch.zeros_like(parent).index_add(0, owner, msg)
                sizes = parent.new_zeros((len(group), 1)).index_add(0, owner, parent.new_ones((len(owner), 1)))
                parent = self.fold((agg / sizes.clamp_min(1).sqrt()).to(parent.dtype), parent)
            blocks.append(self.norm(parent))
        bank = torch.cat(blocks, dim=0)
        return base + self.to_rule(bank[graph.root]), (self.key(bank), self.value(bank), graph.pages)

    @staticmethod
    def _retrieve(q, idx, key, val, pages):
        refs = pages[idx.clamp(0, len(pages)-1)]
        mask = refs >= 0
        refs = refs.clamp_min(0)
        k_ref = key[refs]
        logits = torch.einsum("bd,bnd->bn", q.to(k_ref.dtype), k_ref) / math.sqrt(key.shape[-1])
        weights = F.softmax(logits.float().masked_fill(~mask, -torch.inf), dim=-1).to(val.dtype)
        answer = torch.einsum("bn,bnd->bd", weights, val[refs])
        return answer * ((idx >= 0) & (idx < len(pages))).unsqueeze(-1).to(answer.dtype)

    def ask(self, features, state, fields, memory):
        """Examine actual expression nodes for each question; skip padding, never children."""
        keys, values, pages = memory
        query = self.question(torch.cat((features,state[:,None].expand_as(features)),-1))
        q = query.flatten(0,1)
        rows = max(1, 65536 // max(1,pages.shape[1]))
        def answer(ids):
            ids=ids.flatten()
            which=torch.nonzero((ids>=0) & (ids<len(pages)),as_tuple=False).flatten()
            parts=[]
            for first in range(0,len(which),rows):
                ix=which[first:first+rows]
                args=(q[ix],ids[ix],keys,values,pages)
                if self.training and torch.is_grad_enabled():
                    parts.append(checkpoint(self._retrieve,*args,use_reentrant=False))
                else:
                    parts.append(self._retrieve(*args))
            result = values.new_zeros(q.shape)
            if parts:
                result = result.index_copy(0,which,torch.cat(parts,dim=0).to(values.dtype))
            return result.view_as(query)
        return torch.cat([answer(ids) for ids in fields],-1)

    def read_entities(self, entities, state, ids, memory):
        # A targeted/consumed card can have different conditions than the acting card.
        # Read each visible entity once *before* subject/target/material gathering.
        return entities + self.entity_readout(self.ask(entities,state,(ids,),memory)).to(entities.dtype)

    def read(self, action, state, source, product, memory):
        return action + self.readout(self.ask(action,state,(source,product),memory)).to(action.dtype)
