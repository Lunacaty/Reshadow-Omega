"""Export SymbolicAstEncoder + OrderedRuleEncoder + base belief metadata to a compact ASTENC01 sidecar.

This enables pure-C# zero-Python zero-shot AST adaptation for live DIY card pools in the standalone game client.
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import numpy as np
import torch
import torch.nn.functional as F


def compute_default_bel_bias(sd: dict) -> float:
    default_bias = -2.30
    required = ("clan_emb.weight", "bel_obs.bias", "bel_hid.weight", "bel_hid.bias", "bel_deck.weight", "bel_deck.bias")
    if all(k in sd for k in required) and sd["clan_emb.weight"].shape[0] >= 8:
        with torch.no_grad():
            c_emb = sd["clan_emb.weight"][1:8].float()
            h_in = torch.cat([sd["bel_obs.bias"].float().unsqueeze(0).expand(7, -1), c_emb], dim=-1)
            h = F.silu(F.linear(h_in, sd["bel_hid.weight"].float(), sd["bel_hid.bias"].float()))
            base_logits = F.linear(h, sd["bel_deck.weight"].float(), sd["bel_deck.bias"].float())
            default_bias = float(base_logits.mean().item())
    return default_bias


def export_astenc(ckpt_path: str, vocab_path: str, out_path: str) -> None:
    sd = torch.load(ckpt_path, map_location="cpu", weights_only=True)
    with open(vocab_path, "r", encoding="utf-8") as f:
        vocab_meta = json.load(f)

    token_vocab: dict[str, int] = {str(k): int(v) for k, v in vocab_meta["tokenVocab"].items()}
    base_card_ids: list[int] = [int(x) for x in vocab_meta["baseCardIds"]]

    tok_emb = sd["ast_enc.tok_emb.weight"]
    vocab_size, d_model = int(tok_emb.shape[0]), int(tok_emb.shape[1])
    base_num_cards = int(sd["ast_enc.id_residual"].shape[0])
    if len(base_card_ids) != base_num_cards:
        raise ValueError(f"baseCardIds length {len(base_card_ids)} != id_residual rows {base_num_cards}")

    ast_nhead = int(sd["ast_enc.tree_edge_bias.weight"].shape[1])
    ffn_dim = int(sd["ast_enc.ast_transformer.layers.0.linear1.weight"].shape[0])
    num_layers = 2
    explicit_parents = bool(sd["ast_enc.ast_parent_mode"].item()) if "ast_enc.ast_parent_mode" in sd else True
    has_rel_pos = "ast_enc.tree_rel_position_bias.weight" in sd
    meta_root_output = bool(sd["ast_enc.meta_root_output_mode"].item()) if "ast_enc.meta_root_output_mode" in sd else False
    has_ordered = "ast_enc.ordered.embedding.weight" in sd
    use_deep_tree_bias = True
    use_meta_root = True
    flags = (
        (1 if use_deep_tree_bias else 0)
        | (2 if use_meta_root else 0)
        | (4 if meta_root_output else 0)
        | (8 if has_rel_pos else 0)
        | (16 if has_ordered else 0)
        | (32 if explicit_parents else 0)
    )
    default_bel_bias = compute_default_bel_bias(sd)

    def write_t(f, key: str):
        arr = sd[key].detach().cpu().contiguous().numpy().astype(np.float32)
        f.write(arr.tobytes())

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(b"ASTENC01")
        f.write(struct.pack(
            "<iiiiiiif",
            d_model, ast_nhead, num_layers, ffn_dim, vocab_size, base_num_cards, flags, default_bel_bias,
        ))
        # Token vocab table
        f.write(struct.pack("<i", len(token_vocab)))
        for name, tid in sorted(token_vocab.items(), key=lambda kv: kv[1]):
            raw = name.encode("utf-8")
            f.write(struct.pack("<ii", len(raw), tid))
            f.write(raw)
        # Base card IDs
        f.write(np.asarray(base_card_ids, dtype=np.int32).tobytes())

        # SymbolicAstEncoder weights
        write_t(f, "ast_enc.tok_emb.weight")
        write_t(f, "ast_enc.depth_emb.weight")
        write_t(f, "ast_enc.val_proj.weight")
        write_t(f, "ast_enc.val_proj.bias")
        write_t(f, "ast_enc.meta_proj.weight")
        write_t(f, "ast_enc.meta_proj.bias")
        f.write(struct.pack("<f", float(sd["ast_enc.tree_gate"].item())))
        write_t(f, "ast_enc.tree_rel_depth_bias.weight")
        write_t(f, "ast_enc.tree_edge_bias.weight")
        if has_rel_pos:
            write_t(f, "ast_enc.tree_rel_position_bias.weight")
        write_t(f, "ast_enc.tree_norm.weight")
        write_t(f, "ast_enc.tree_norm.bias")
        write_t(f, "ast_enc.tree_qkv.weight")
        write_t(f, "ast_enc.tree_qkv.bias")
        write_t(f, "ast_enc.tree_out.weight")
        write_t(f, "ast_enc.tree_out.bias")

        for layer_idx in range(num_layers):
            p = f"ast_enc.ast_transformer.layers.{layer_idx}."
            write_t(f, p + "norm1.weight")
            write_t(f, p + "norm1.bias")
            write_t(f, p + "self_attn.in_proj_weight")
            write_t(f, p + "self_attn.in_proj_bias")
            write_t(f, p + "self_attn.out_proj.weight")
            write_t(f, p + "self_attn.out_proj.bias")
            write_t(f, p + "norm2.weight")
            write_t(f, p + "norm2.bias")
            write_t(f, p + "linear1.weight")
            write_t(f, p + "linear1.bias")
            write_t(f, p + "linear2.weight")
            write_t(f, p + "linear2.bias")

        write_t(f, "ast_enc.ast_pool_queries")
        write_t(f, "ast_enc.ast_pool_proj.weight")
        write_t(f, "ast_enc.ast_pool_proj.bias")
        write_t(f, "ast_enc.ast_norm.weight")
        write_t(f, "ast_enc.ast_norm.bias")
        write_t(f, "ast_enc.full_norm.weight")
        write_t(f, "ast_enc.full_norm.bias")
        write_t(f, "ast_enc.id_residual")

        if has_ordered:
            write_t(f, "ast_enc.ordered.embedding.weight")
            write_t(f, "ast_enc.ordered.local.weight")
            write_t(f, "ast_enc.ordered.local.bias")
            write_t(f, "ast_enc.ordered.project.weight")

    sz = os.path.getsize(out_path)
    print(f"EXPORT_ASTENC_OK path={out_path} bytes={sz} d_model={d_model} vocab={vocab_size} base_cards={base_num_cards} default_bel_bias={default_bel_bias:.6f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ckpt", required=True)
    parser.add_argument("--vocab", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    export_astenc(args.ckpt, args.vocab, args.out)
