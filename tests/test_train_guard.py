import unittest
from ml.guard_data import build
from ml.train_guard import encode_example


class TestTokenizer:
    eos_token_id = 0

    def apply_chat_template(self, messages, **kwargs):
        assert [m["role"] for m in messages] == ["system", "user"]
        assert kwargs == dict(tokenize=False, add_generation_prompt=True, enable_thinking=False)
        return messages[0]["content"] + messages[1]["content"]

    def encode(self, text, add_special_tokens):
        assert not add_special_tokens
        return list(map(ord, text))


class MaskTests(unittest.TestCase):
    def test_response_only_loss(self):
        for row in build("train"):
            ids, labels = encode_example(TestTokenizer(), row)
            target = list(map(ord, row["messages"][2]["content"])) + [0]
            self.assertGreater(len(ids), len(target))
            self.assertEqual(ids[-len(target):], target)
            self.assertEqual(labels, [-100] * (len(ids) - len(target)) + target)
