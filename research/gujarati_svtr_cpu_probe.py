"""Disposable CI probe for PaddlePaddle CPU support; no model files are downloaded."""
import platform
import paddle

print("paddle_version:", paddle.__version__)
print("machine:", platform.machine())
print("device:", paddle.device.get_device())
assert platform.machine() in ("x86_64", "AMD64")
assert paddle.device.get_device().startswith("cpu")

# Verify the documented inference API surface is present without loading any model.
from paddle import inference
assert hasattr(inference, "Config")
assert hasattr(inference, "create_predictor")
assert hasattr(inference.Config, "set_cpu_math_library_num_threads")
print("CPU inference API surface: available")
print("MODEL_WEIGHTS_DOWNLOADED=false")
print("SVTR_MODEL_LOAD_TEST=not_attempted")
