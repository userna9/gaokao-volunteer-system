"""测试公共工具。"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from src.legacy.data_generator import generate_dataset  # noqa: E402
from src.legacy.data_loader import Dataset  # noqa: E402


def make_dataset(seed: int = 42) -> Dataset:
    # 沙箱限制系统临时目录写入，改用项目内固定目录（unittest 单进程顺序执行）
    d = os.path.join(ROOT, "tests", "_tmp_data")
    os.makedirs(d, exist_ok=True)
    generate_dataset(d, seed=seed)
    return Dataset(d)
