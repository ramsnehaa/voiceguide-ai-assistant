"""Match a spoken problem to a recovery card by meaning, on this computer, with no network."""
import json
import re
from pathlib import Path

import numpy as np

MODEL = "sentence-transformers/all-MiniLM-L12-v2"
CARDS = json.loads(Path(__file__).with_name("cards.json").read_text(encoding="utf-8"))
# Chosen by leave-one-out over the example wordings, never on the frozen or sealed test sets.
THRESHOLD = 0.45  # below this, say "I don't know"
MARGIN = 0.08  # closer than this, ask which of the two was meant
ASKS_MEANING = re.compile(r"\b(what is|whats|what's|what are|mean|means|meaning|explain|why does)\b", re.I)


class Matcher:
    def __init__(self, download: bool = False):
        import onnxruntime
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        get = lambda name: hf_hub_download(MODEL, name, local_files_only=not download)
        self._tok = Tokenizer.from_file(get("tokenizer.json"))
        self._tok.enable_padding()
        self._tok.enable_truncation(128)
        self._net = onnxruntime.InferenceSession(get("onnx/model.onnx"), providers=["CPUExecutionProvider"])
        pairs = [(card, text) for card in CARDS for text in [card["title"], *card["examples"]]]
        self._owner = [card for card, _ in pairs]
        self._vectors = self._embed([text for _, text in pairs])

    def _embed(self, texts: list[str]) -> np.ndarray:
        enc = self._tok.encode_batch(texts)
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        out = self._net.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
        mean = (out * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
        return mean / np.linalg.norm(mean, axis=1, keepdims=True)

    def rank(self, text: str) -> list[tuple[dict, float]]:
        """Cards from best to worst. A card's score is the mean of its two closest examples."""
        near = self._vectors @ self._embed([text])[0]
        scores = {}
        for card, score in zip(self._owner, near):
            scores.setdefault(card["id"], (card, []))[1].append(float(score))
        # Cards without a source only explain a word, so they need a question about meaning.
        meaning = bool(ASKS_MEANING.search(text))
        ranked = [(card, sum(sorted(s)[-2:]) / 2) for card, s in scores.values() if card["source"] or meaning]
        return sorted(ranked, key=lambda pair: -pair[1])

    def find(self, text: str) -> list[dict]:
        """[] when nothing is close, two cards when it is too close to call, otherwise the one card.
        A wrong gesture is worse than an extra question."""
        (first, a), (second, b) = self.rank(text)[:2]
        if a < THRESHOLD:
            return []
        same_step = first["steps"][0] == second["steps"][0]
        return [first] if a - b >= MARGIN or same_step else [first, second]
