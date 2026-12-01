# SPDX-License-Identifier: AGPL-3.0-only
# Copyright 2026-present the Unsloth AI Inc. team. All rights reserved.

"""PEFT adapter selection must not materialize or lose TP tensors before gathering."""

import pytest

torch = pytest.importorskip("torch")
peft = pytest.importorskip("peft")

from test_tp_native_oracle import tpn


class Shard:
    """Local stand-in: distributed sockets are unnecessary for selection tests."""

    def __init__(self, tensor):
        self.tensor = tensor

    def to_local(self):
        return self.tensor


@pytest.mark.parametrize(
    "bias,selected", [("none", None), ("all", None), ("lora_only", None), ("none", ["other"])]
)
@pytest.mark.parametrize("extra", [{}, {"use_dora": True}, {"modules_to_save": ["1"]}])
@pytest.mark.parametrize("save_embeddings", [False, True])
def test_adapter_selection_survives_peft_materialization(
    monkeypatch, bias, extra, selected, save_embeddings
):
    from peft.utils import save_and_load

    if not hasattr(save_and_load, "_gather_state_dict_for_save"):
        pytest.skip("PEFT predates selection-time DTensor gathering")
    model = peft.get_peft_model(
        torch.nn.Sequential(torch.nn.Linear(4, 4), torch.nn.Linear(4, 2)),
        peft.LoraConfig(r = 2, target_modules = ["0"], bias = bias, **extra),
    )
    if selected:
        model.add_adapter("other", peft.LoraConfig(r = 2, target_modules = ["0"], **extra))
    monkeypatch.setattr(
        model, "get_input_embeddings", lambda: model.base_model.model[0], raising = False
    )
    monkeypatch.setattr(model, "get_output_embeddings", lambda: None, raising = False)
    raw = model.state_dict(keep_vars = True)
    adapters = selected or list(model.peft_config)
    expected = {
        name: peft.get_peft_model_state_dict(
            model, state_dict = raw, adapter_name = name, save_embedding_layers = save_embeddings
        )
        for name in adapters
    }
    shards = {key: Shard(value) for key, value in raw.items()}
    monkeypatch.setattr(model, "state_dict", lambda **kwargs: shards)
    monkeypatch.setattr(tpn, "_is_dtensor", lambda value: isinstance(value, Shard))
    monkeypatch.setattr(tpn, "_param_layouts", lambda model: {})
    gathered = []

    def full(value, *args):
        gathered.append(value)
        return value.tensor.detach().clone()

    monkeypatch.setattr(tpn, "_full", full)
    original_gather = save_and_load._gather_state_dict_for_save

    def peft_gather(state):
        # Like PEFT 0.22, a DTensor in the selection produces new ordinary tensors,
        # so matching the selected values to the original DTensors by id fails.
        if any(isinstance(v, Shard) for v in state.values()):
            return {
                k: (v.tensor if isinstance(v, Shard) else v).detach().clone()
                for k, v in state.items()
            }
        return original_gather(state)

    monkeypatch.setattr(save_and_load, "_gather_state_dict_for_save", peft_gather)
    result = tpn._peft_state_dict(
        model, selected_adapters = selected, save_embedding_layers = save_embeddings
    )
    assert result, "selected LoRA weights must not disappear during materialization"
    for adapter in adapters:
        actual = peft.get_peft_model_state_dict(
            model, state_dict = result, adapter_name = adapter, save_embedding_layers = save_embeddings
        )
        assert actual.keys() == expected[adapter].keys()
        for key in actual:
            torch.testing.assert_close(actual[key], expected[adapter][key])
    wanted_ids = {id(v) for state in expected.values() for v in state.values()}
    assert {id(v.tensor) for v in gathered} == wanted_ids
    assert len(gathered) == len({id(v) for v in gathered})


def test_unknown_transformed_selection_fails_closed(monkeypatch):
    model = peft.get_peft_model(
        torch.nn.Sequential(torch.nn.Linear(4, 4)),
        peft.LoraConfig(r = 2, target_modules = ["0"]),
    )
    monkeypatch.setattr(
        peft, "get_peft_model_state_dict", lambda *a, **k: {"unknown": torch.ones(1)}
    )
    with pytest.raises(RuntimeError, match = "not in the model state dict"):
        tpn._peft_state_dict(model, save_embedding_layers = False)
