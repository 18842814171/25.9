"""仓库根路径与相对路径解析。"""

from __future__ import annotations

from pathlib import Path


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def code_root() -> Path:
    """仓库根目录（``7.14`` 的上一级，含 ``test_input``、``XJH`` 等）。"""
    return project_root().parent


def resolve_config_path(path_str: str | Path) -> Path:
    """解析导出配置等用户路径：绝对路径 → cwd → 代码根 → 7.14。"""
    path = Path(path_str)
    if path.is_file():
        return path.resolve()
    if path.is_absolute():
        raise FileNotFoundError(f"文件不存在: {path}")
    for base in (Path.cwd(), code_root(), project_root()):
        candidate = (base / path).resolve()
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"文件不存在: {path}（已尝试 cwd、{code_root()}、{project_root()}）"
    )


def resolve_under_root(path_str: str | Path) -> Path:
    path = Path(path_str)
    if not path.is_absolute():
        path = project_root() / path
    return path
