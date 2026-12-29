"""Convert the goonj-1-82M voice to ONNX for Speech/goonj_tts.py.

Download from https://huggingface.co/BH-Builds/goonj-1-82M into one folder:
kokoro_hindi_final.pth, config.json, voices/en_priya.pt. Then, on any PC:

    pip install torch onnx
    pip install --no-deps --ignore-requires-python kokoro==0.9.4
    pip install transformers loguru huggingface_hub numpy
    python convert_goonj.py <that folder>

It writes goonj.onnx and en_priya.bin next to them.
"""

import importlib.util
import os
import sys
import types

import numpy as np
import torch
import torch.nn.functional as F

# Load kokoro's model code without the package's text front end, which needs
# libraries the conversion does not.
_spec = importlib.util.find_spec("kokoro")
_package = types.ModuleType("kokoro")
_package.__path__ = list(_spec.submodule_search_locations)
sys.modules["kokoro"] = _package
from kokoro.custom_stft import CustomSTFT  # noqa: E402
from kokoro.model import KModel, KModelForONNX  # noqa: E402


class ExactSTFT(CustomSTFT):
    """Same result as torch.stft / torch.istft, without complex numbers.

    kokoro's own export version sounds louder and different from the
    original model, so it is replaced here.
    """

    def transform(self, x):
        p = self.n_fft // 2
        x = torch.cat([x[:, 1:p + 1].flip(1), x, x[:, -p - 1:-1].flip(1)], dim=1).unsqueeze(1)
        re = F.conv1d(x, self.weight_forward_real, stride=self.hop_length)
        im = F.conv1d(x, self.weight_forward_imag, stride=self.hop_length)
        phase = torch.atan2(im, re)
        phase = torch.where((im == 0) & (re < 0), torch.full_like(phase, torch.pi), phase)
        return torch.sqrt(re ** 2 + im ** 2 + 1e-14), phase

    def inverse(self, magnitude, phase, length=None):
        two = torch.full((1, self.freq_bins, 1), 2.0)
        two[:, 0] = 1.0
        two[:, -1] = 1.0
        re = magnitude * torch.cos(phase) * two
        im = magnitude * torch.sin(phase) * two
        y = (F.conv_transpose1d(re, self.weight_backward_real, stride=self.hop_length)
             - F.conv_transpose1d(im, self.weight_backward_imag, stride=self.hop_length))
        window = (self.window ** 2).reshape(1, 1, -1)
        envelope = F.conv_transpose1d(torch.ones_like(magnitude[:, :1, :]), window, stride=self.hop_length)
        p = self.n_fft // 2
        return (y[..., p:-p] / envelope[..., p:-p]).squeeze(1)


def main(folder):
    model = KModel(repo_id="hexgrad/Kokoro-82M", config=os.path.join(folder, "config.json"),
                   model=os.path.join(folder, "kokoro_hindi_final.pth"), disable_complex=True).eval()
    patched = 0
    for module in model.modules():
        if type(module) is CustomSTFT:
            module.__class__ = ExactSTFT
            patched += 1
    assert patched, "no STFT module found: has kokoro changed?"
    voice = torch.load(os.path.join(folder, "voices", "en_priya.pt"), map_location="cpu", weights_only=True)
    ids = torch.LongTensor([[0, *range(43, 63), 0]])
    torch.onnx.export(
        KModelForONNX(model).eval(), (ids, voice[19], torch.ones(ids.shape[1])),
        os.path.join(folder, "goonj.onnx"), input_names=["tokens", "style", "speed"],
        output_names=["audio", "duration"],
        # speed has one value per sound, so a name can be said at its own pace
        dynamic_axes={"tokens": {1: "n"}, "speed": {0: "n"}, "audio": {0: "s"}, "duration": {0: "n"}},
        opset_version=17, do_constant_folding=True, dynamo=False)
    voice.numpy().astype(np.float32).tofile(os.path.join(folder, "en_priya.bin"))
    print("wrote goonj.onnx and en_priya.bin in", folder)


if __name__ == "__main__":
    main(sys.argv[1])
